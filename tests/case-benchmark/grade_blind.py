"""Grade blind CASE UAT results against a ground-truth table.

Run AFTER a blind batch. For each results/<CASE>/analysis/final_results.md, the
reported structures are extracted in order, their InChIKeys computed with RDKit,
and the first block compared to the ground-truth InChIKey.

Rank rule (since 2026-12-02): only reported structures with the molecular
formula of the answer count. Reports also name structures with another formula
(the free cation next to a salt, alternative scaffolds the analyst discussed);
counting those pushed the answer down. The answer's formula comes from the truth
table (`mf`, else computed from `smiles`), else from the run's meta.json `mf`.
Without any formula every reported structure counts, as before. A structure is
the answer when its first InChIKey block matches or, given the answer's SMILES,
when RDKit's canonical tautomer matches (a keto/enol drawing is the same compound).

Ground truth is supplied EXTERNALLY (never committed): a TSV given by
$CASE_GROUNDTRUTH with a header containing at least a case column
(`case` or `case_folder`) and an `inchikey` column; optional `mf`, `smiles` and
`name` columns. This keeps compound identities out of the repo. Answer keys
found wrong after a benchmark go into a corrections TSV with the same columns
(plus `reason`): $CASE_GROUNDTRUTH_CORRECTIONS, or truth_corrections.tsv next to
the truth table.

Usage:
  CASE_GROUNDTRUTH=/path/truth.tsv python grade_blind.py [--results DIR] [--out FILE]
Deps: rdkit (pip install rdkit)  ->  used for canonicalisation + InChIKey.
Output: scorecard on stdout + <results>/scorecard.tsv (or --out)
"""
import argparse
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def ik_first(ik):
    return (ik or "").split("-")[0]


def inchikey_from_smiles(smi):
    try:
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        m = Chem.MolFromSmiles(smi)
        return Chem.MolToInchiKey(m) if m else None
    except Exception:
        return None


def formula_from_smiles(smi):
    """Molecular formula (RDKit Hill notation, all fragments), or None."""
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem import rdMolDescriptors
        RDLogger.DisableLog("rdApp.*")
        m = Chem.MolFromSmiles(smi)
        return rdMolDescriptors.CalcMolFormula(m) if m else None
    except Exception:
        return None


_TAUTOMER_ENUMERATOR = None


def tautomer_key(smi):
    """First InChIKey block of RDKit's canonical tautomer of the largest fragment,
    or None. Two structures with the same key are the same compound drawn as
    different tautomers (e.g. keto and enol)."""
    global _TAUTOMER_ENUMERATOR
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem.MolStandardize import rdMolStandardize
        RDLogger.DisableLog("rdApp.*")
        if _TAUTOMER_ENUMERATOR is None:
            _TAUTOMER_ENUMERATOR = rdMolStandardize.TautomerEnumerator()
            _TAUTOMER_ENUMERATOR.SetMaxTautomers(200)
            _TAUTOMER_ENUMERATOR.SetMaxTransforms(200)
        m = Chem.MolFromSmiles(smi)
        if m is None:
            return None
        m = rdMolStandardize.LargestFragmentChooser().choose(m)
        return Chem.MolToInchiKey(_TAUTOMER_ENUMERATOR.Canonicalize(m)).split("-")[0]
    except Exception:
        return None


def answer_rank(cands, true_ik1, formula=None, limit=25, true_smiles=None):
    """Position of the answer among the first `limit` reported structures that have
    the answer's molecular formula (all of them when `formula` is falsy). A structure
    is the answer when its first InChIKey block matches, or — given `true_smiles` —
    when its canonical tautomer matches the answer's.
    Returns (rank or None, first-block InChIKey of the first counted structure)."""
    want = (formula or "").replace(" ", "")
    true_taut = None  # computed on first need
    rank, first = 0, ""
    for smi in cands[:limit]:
        ik = inchikey_from_smiles(smi)
        if not ik:
            continue
        if want and formula_from_smiles(smi) != want:
            continue
        rank += 1
        if not first:
            first = ik.split("-")[0]
        if true_ik1 and ik.split("-")[0] == true_ik1:
            return rank, first
        if true_smiles:
            if true_taut is None:
                true_taut = tautomer_key(true_smiles) or ""
            if true_taut and tautomer_key(smi) == true_taut:
                return rank, first
    return None, first


def _valid_smiles(tok):
    tok = tok.strip().strip("`*").strip().rstrip(".,;")
    if not tok or " " in tok or len(tok) < 4:
        return None
    try:
        from rdkit import Chem, RDLogger
        RDLogger.DisableLog("rdApp.*")
        m = Chem.MolFromSmiles(tok)
        if m is None or m.GetNumHeavyAtoms() < 3:
            return None
        return Chem.MolToSmiles(m)
    except Exception:
        return None


def extract_top_smiles(final_results_md):
    """Ordered RDKit-validated candidate SMILES (top first). Robust to markdown
    tables, backtick-quoted SMILES and 'Canonical SMILES:' lines; prose dropped."""
    text = Path(final_results_md).read_text(errors="replace")
    ranked, other = [], []
    for line in text.splitlines():
        low = line.lower()
        near_top = ("smiles" in low or "rank 1" in low or "top" in low
                    or re.match(r"\s*\|?\s*1\s*\|", line))
        toks = re.findall(r"`([^`]+)`", line)
        toks += [c.strip() for c in line.split("|")]
        toks += line.split()
        for t in toks:
            s = _valid_smiles(t)
            if s:
                (ranked if near_top else other).append(s)
    seen, out = set(), []
    for c in ranked + other:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def load_truth(path=None):
    path = path or os.environ.get("CASE_GROUNDTRUTH", "")
    truth = {}
    if not path or not Path(path).exists():
        return truth
    lines = Path(path).read_text().splitlines()
    if not lines:
        return truth
    hdr = [h.strip().lower() for h in lines[0].split("\t")]

    def col(*names):
        for n in names:
            if n in hdr:
                return hdr.index(n)
        return None
    ci, ii, ni = col("case", "case_folder"), col("inchikey", "inchi_key"), col("name")
    fi, si = col("mf", "formula", "molecular_formula"), col("smiles")
    if ci is None or ii is None:
        return truth

    def cell(p, i):
        return p[i].strip() if i is not None and len(p) > i else ""
    for ln in lines[1:]:
        p = ln.split("\t")
        if len(p) > max(ci, ii) and p[ci].startswith("CASE"):
            mf = cell(p, fi)
            if not mf and cell(p, si):
                mf = formula_from_smiles(cell(p, si)) or ""
            truth[p[ci]] = {"inchikey": p[ii], "name": cell(p, ni), "mf": mf,
                            "smiles": cell(p, si)}
    _apply_corrections(truth, path)
    return truth


def _apply_corrections(truth, truth_path):
    """Answer keys found wrong after a benchmark: a TSV with the truth table's columns
    (case, smiles, mf, inchikey, name, reason), given by $CASE_GROUNDTRUTH_CORRECTIONS
    or found as truth_corrections.tsv next to the truth table. Rows replace the
    corresponding fields; the run's report is never changed."""
    corr = os.environ.get("CASE_GROUNDTRUTH_CORRECTIONS", "")
    if not corr:
        sibling = Path(truth_path).with_name("truth_corrections.tsv")
        corr = str(sibling) if sibling.exists() else ""
    if not corr or not Path(corr).exists():
        return
    lines = Path(corr).read_text().splitlines()
    if not lines:
        return
    hdr = [h.strip().lower() for h in lines[0].split("\t")]
    n = 0
    for ln in lines[1:]:
        vals = [x.strip() for x in ln.split("\t")]
        row = {h: (vals[i] if i < len(vals) else "") for i, h in enumerate(hdr)}
        c = row.get("case", "")
        if c.startswith("CASE"):
            rec = truth.setdefault(c, {"inchikey": "", "name": "", "mf": "", "smiles": ""})
            for k in ("inchikey", "mf", "smiles", "name"):
                if row.get(k):
                    rec[k] = row[k]
            n += 1
    import sys
    print(f"applied {n} answer-key correction(s) from {corr}", file=sys.stderr)


def run_formula(case_dir):
    """The molecular formula the run was given (meta.json `mf`), or ''."""
    try:
        import json
        return (json.loads((case_dir / "meta.json").read_text()).get("mf") or "").strip()
    except Exception:
        return ""


def grade_one(case_dir, truth):
    name = case_dir.name
    t = truth.get(name, {})
    true_ik = ik_first(t.get("inchikey"))
    rec = {"case": name, "true_name": t.get("name", ""), "true_ik": true_ik,
           "verdict": "NO_RESULT", "matched_rank": "", "top_ik": ""}
    fr = case_dir / "analysis" / "final_results.md"
    if not fr.exists():
        return rec
    cands = extract_top_smiles(fr)
    formula = t.get("mf") or run_formula(case_dir)
    rank, top_ik = answer_rank(cands, true_ik, formula, true_smiles=t.get("smiles"))
    rec["top_ik"] = top_ik
    if not true_ik:
        rec["verdict"] = "UNGRADED(no-truth)"
    elif rank == 1:
        rec["verdict"] = "SOLVED_TOP1"
    elif rank:
        rec["verdict"] = f"CORRECT_RANK_{rank}"
    else:
        rec["verdict"] = "WRONG"
    rec["matched_rank"] = rank or ""
    return rec


def main():
    ap = argparse.ArgumentParser()
    default = os.environ.get("CASE_RESULTS_DIR") or str(
        Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
        / "ailsa-bench")
    ap.add_argument("--results", default=default)
    ap.add_argument("--out", default=None,
                    help="scorecard path (default: <results>/scorecard.tsv)")
    args = ap.parse_args()
    results = Path(args.results)
    truth = load_truth()
    if not truth:
        print("WARNING: no ground truth (set CASE_GROUNDTRUTH to a TSV) — verdicts will be UNGRADED")
    recs = [grade_one(d, truth) for d in sorted(results.glob("CASE*"))
            if (d / "meta.json").exists()]
    from collections import Counter
    tally = Counter(r["verdict"].split("_RANK")[0] for r in recs)
    print(f"Graded {len(recs)} runs: {dict(tally)}\n")
    print(f"{'CASE':10} {'verdict':18} {'true_name':28} true_ik / top_ik")
    for r in sorted(recs, key=lambda x: x["case"]):
        print(f"{r['case']:10} {r['verdict']:18} {r['true_name'][:28]:28} "
              f"{r['true_ik']} / {r['top_ik']}")
    hdr = "case\tverdict\tmatched_rank\ttrue_name\ttrue_ik\ttop_ik"
    out = [hdr] + ["\t".join(str(r[k]) for k in
                   ["case", "verdict", "matched_rank", "true_name", "true_ik", "top_ik"])
                   for r in recs]
    target = Path(args.out) if args.out else results / "scorecard.tsv"
    target.write_text("\n".join(out) + "\n")
    print(f"\nWrote {target}")


if __name__ == "__main__":
    main()
