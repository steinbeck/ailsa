"""Dereplication measurement on benchmark runs: `run` on the compute host, `grade` locally.

`run` is identity-free and may run on the compute host. It has no truth option and opens no truth
file: for each run folder it takes the last iteration's first LSD input (observed 13C shifts and
H counts), dereplicates against the reference database for several tolerance scales, and writes
the top candidates (constitution and full InChIKey, score, mean deviation, tie group) plus the
InChIKey-first-block list of all formula candidates.

`grade` reads the truth table and runs only on the local machine (the truth table never goes to
the compute host). It compares at constitution level (first InChIKey block), counts the cases
whose top tie group holds several stereoisomers of the answer, splits the counts by the source of
the answer in the database, and compares two labels with an exact McNemar test.

Paths (run roots, database, truth table) are arguments; nothing is hard-coded.
"""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SCALES = (1.0, 1.5, 2.0)


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _benchmark_sets():
    return _load_by_path("benchmark_sets", HERE / "benchmark_sets.py")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# run (compute host, no truth)
# ---------------------------------------------------------------------------


def _ik_from_smiles(smiles: str) -> str:
    if not smiles:
        return ""
    try:
        from rdkit import Chem, RDLogger

        RDLogger.DisableLog("rdApp.*")
        mol = Chem.MolFromSmiles(smiles)
        return Chem.MolToInchiKey(mol) if mol else ""
    except Exception:
        return ""


def _compound_info(conn: sqlite3.Connection, formula: str, cache: dict) -> dict[int, dict]:
    """id -> {ik, source} for every compound with this formula (full InChIKey)."""
    from ailsa.database.models import CompoundRecord

    norm = CompoundRecord._normalize_formula(formula)
    out: dict[int, dict] = {}
    rows = conn.execute(
        "SELECT id, smiles, inchi_key, source FROM compounds WHERE formula_normalized = ?",
        (norm,),
    ).fetchall()
    for cid, smiles, stored_ik, source in rows:
        if cid not in cache:
            cache[cid] = _ik_from_smiles(smiles) or (stored_ik or "")
        out[cid] = {"ik": cache[cid], "source": source or ""}
    return out


def _observed_from_run(inv: dict, run_dir: Path):
    """ObservedPeak list from the last iteration's first LSD input, or (None, reason)."""
    from ailsa.dereplication.matcher import ObservedPeak
    from ailsa.dereplication.nmrshiftdb import HydrogenCount
    from ailsa.ranking.assigned import _mult_atoms, observed_shifts

    bs = _benchmark_sets()
    last = bs.last_iteration(inv)
    if last is None:
        return None, "no LSD input with a non-empty solution file"
    text = (run_dir / last["lsd_files"][0]).read_text(errors="replace")
    shifts = observed_shifts(text)
    mult = _mult_atoms(text)
    peaks = []
    for atom, shift in sorted(shifts.items()):
        element, hcount = mult.get(atom, ("C", None))
        if element.upper() != "C":
            continue
        h = None
        if hcount is not None and 0 <= hcount <= 3:
            h = HydrogenCount(hcount)
        peaks.append(ObservedPeak(shift=shift, hydrogen_count=h))
    if not peaks:
        return None, "no observed shifts in the LSD input"
    return peaks, last["lsd_files"][0]


def cmd_run(args: argparse.Namespace) -> int:
    from ailsa.database import DatabaseQueryService
    from ailsa.dereplication.matcher import MatchingConfig, SpectrumMatcher
    from ailsa.dereplication.service import DereplicationService

    bs = _benchmark_sets()
    scales = args.tolerance_scale or list(DEFAULT_SCALES)
    wanted = {c.strip() for c in args.runs.split(",") if c.strip()} if args.runs else None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    started = _utc_now()
    skipped: list[dict] = []
    cache: dict = {}
    n_lines = 0

    db_path = Path(args.db)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        schema_meta = dict(conn.execute("SELECT key, value FROM schema_meta").fetchall())
    except sqlite3.Error:
        schema_meta = {}

    try:  # records are keyed by run folder name: refuse two runs of one name
        runs = bs.unique_runs([Path(r) for r in args.runs_root])
    except ValueError as exc:
        conn.close()
        print(str(exc), file=sys.stderr)
        return 2

    jsonl_path = out / f"derep-{args.label}.jsonl.gz"
    with DatabaseQueryService(db_path) as loader, gzip.open(jsonl_path, "wt") as fh:
        for run_dir in runs:
            if wanted is not None and run_dir.name not in wanted:
                continue
            inv = bs.inventory(run_dir)
            peaks, info = _observed_from_run(inv, run_dir)
            formula = inv["formula"]
            if peaks is None:
                skipped.append({"run": run_dir.name, "reason": info})
                continue
            if not formula:
                skipped.append({"run": run_dir.name, "reason": "no formula in meta.json"})
                continue
            infos = _compound_info(conn, formula, cache)
            for scale in scales:
                cfg = MatchingConfig(
                    tolerance_ppm=1.0 * scale,
                    aliphatic_tolerance=0.8 * scale,
                    aromatic_tolerance=1.2 * scale,
                    carbonyl_tolerance=1.5 * scale,
                )
                service = DereplicationService(loader, SpectrumMatcher(cfg))
                res = service.dereplicate_from_peaks(
                    peaks, formula, top_n=args.top, match_threshold=0.7
                )
                top = []
                for m in res.top_matches:
                    ci = infos.get(m.entry.nmrshiftdb_id, {"ik": "", "source": ""})
                    top.append(
                        {
                            "name": m.entry.name,
                            "source": ci["source"],
                            "ik1": ci["ik"].split("-")[0],
                            "inchikey": ci["ik"],
                            "score": m.score,
                            "mean_deviation": SpectrumMatcher._avg_deviation(m),
                            "tie_group": m.tie_group,
                        }
                    )
                rec = {
                    "run": run_dir.name,
                    "label": args.label,
                    "scale": scale,
                    "formula": formula,
                    "lsd_input": info,
                    "observed_peaks": res.observed_peaks,
                    "candidates_found": res.candidates_found,
                    "candidates_without_shifts": res.candidates_without_shifts,
                    "top_tie_group_size": res.top_tie_group_size,
                    "best_score": res.best_score,
                    "top_matches": top,
                    "formula_candidates": sorted(
                        [[v["ik"].split("-")[0], v["source"]] for v in infos.values()]
                    ),
                }
                fh.write(json.dumps(rec) + "\n")
                n_lines += 1
    conn.close()

    meta = {
        "label": args.label,
        "db": str(db_path),
        "db_size_bytes": db_path.stat().st_size,
        "schema_meta": schema_meta,
        "scales": scales,
        "top": args.top,
        "records": n_lines,
        "skipped": skipped,
        "started_utc": started,
        "finished_utc": _utc_now(),
    }
    (out / f"derep-{args.label}.meta.json").write_text(json.dumps(meta, indent=2))
    print(f"{n_lines} records, {len(skipped)} runs skipped -> {jsonl_path}")
    return 0


# ---------------------------------------------------------------------------
# grade (local, truth)
# ---------------------------------------------------------------------------


def _wilson(k: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    from scipy.stats import binomtest

    ci = binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
    return [round(ci.low, 4), round(ci.high, 4)]


def _mcnemar(old: dict[str, bool], new: dict[str, bool]) -> dict:
    from scipy.stats import binomtest

    common = sorted(set(old) & set(new))
    b = sum(1 for r in common if old[r] and not new[r])
    c = sum(1 for r in common if not old[r] and new[r])
    p = 1.0 if b + c == 0 else float(binomtest(min(b, c), b + c, 0.5).pvalue)
    return {"pairs": len(common), "old_only": b, "new_only": c, "p_exact": p}


def _classify_source(sources: set[str]) -> str:
    low = {s.lower() for s in sources}
    if any("nmrshiftdb" in s for s in low):
        return "nmrshiftdb"
    if any("coconut" in s for s in low):
        return "coconut"
    return "other"


def _read_results(results: Path, label: str) -> list[dict]:
    path = results / f"derep-{label}.jsonl.gz"
    with gzip.open(path, "rt") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _grade_record(rec: dict, truth_ik1: str) -> dict:
    top = rec["top_matches"]
    # Rank at constitution level (D-13): the stereoisomers of a wrong constitution share one
    # slot instead of each pushing the answer down; entries without an InChIKey are skipped,
    # as in grade_blind.answer_rank.
    ik1_order: list[str] = []
    for m in top:
        if m["ik1"] and m["ik1"] not in ik1_order:
            ik1_order.append(m["ik1"])
    rank = ik1_order.index(truth_ik1) + 1 if truth_ik1 in ik1_order else None
    cand = [c for c in rec["formula_candidates"] if c[0] == truth_ik1]
    in_db = bool(cand)
    group1 = [m for m in top if m["tie_group"] == 1]
    in_group1 = any(m["ik1"] == truth_ik1 for m in group1)
    same_ik1_full = {m["inchikey"] for m in group1 if m["ik1"] == truth_ik1}
    return {
        "run": rec["run"],
        "scale": rec["scale"],
        "answer_in_db": in_db,
        "answer_source": _classify_source({c[1] for c in cand}) if in_db else "",
        "rank": rank,
        "top1": rank == 1,
        "top5": rank is not None and rank <= 5,
        "in_top_tie_group": in_group1,
        "stereo_unresolved": in_group1 and len(same_ik1_full) > 1,
        "top_tie_group_size": rec["top_tie_group_size"],
        "candidates_found": rec["candidates_found"],
        "candidates_without_shifts": rec["candidates_without_shifts"],
    }


def _aggregate(rows: list[dict]) -> dict:
    def block(sel: list[dict]) -> dict:
        n = len(sel)
        k1 = sum(r["top1"] for r in sel)
        k5 = sum(r["top5"] for r in sel)
        return {
            "n": n,
            "answer_in_db": sum(r["answer_in_db"] for r in sel),
            "top1": k1,
            "top1_ci95": _wilson(k1, n),
            "top5": k5,
            "top5_ci95": _wilson(k5, n),
            "in_top_tie_group": sum(r["in_top_tie_group"] for r in sel),
            "stereo_unresolved": sum(r["stereo_unresolved"] for r in sel),
        }

    agg = {"all": block(rows)}
    for src in ("coconut", "nmrshiftdb"):
        agg[f"{src}_only"] = block([r for r in rows if r["answer_source"] == src])
    return agg


def cmd_grade(args: argparse.Namespace) -> int:
    gb = _load_by_path(
        "grade_blind", HERE.parent / "tests" / "case-benchmark" / "grade_blind.py"
    )
    truth = gb.load_truth(args.truth)
    excluded: set[str] = set()
    if args.exclude_cases_file:
        excluded = {
            ln.strip()
            for ln in Path(args.exclude_cases_file).read_text().splitlines()
            if ln.strip()
        }
    results = Path(args.results)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    labels = [x.strip() for x in args.labels.split(",") if x.strip()]

    summary: dict = {"labels": {}, "mcnemar": {}, "excluded_cases": len(excluded)}
    per_label: dict[str, dict[float, list[dict]]] = {}
    all_rows: list[tuple[str, dict]] = []
    for label in labels:
        recs = _read_results(results, label)
        by_scale: dict[float, list[dict]] = {}
        without_truth: set[str] = set()
        for rec in recs:
            run = rec["run"]
            if run in excluded:
                continue
            t = truth.get(run)
            ik1 = gb.ik_first(t.get("inchikey")) if t else ""
            if not ik1 and t and t.get("smiles"):
                ik1 = gb.ik_first(gb.inchikey_from_smiles(t["smiles"]))
            if not ik1:
                without_truth.add(run)
                continue
            row = _grade_record(rec, ik1)
            by_scale.setdefault(rec["scale"], []).append(row)
            all_rows.append((label, row))
        per_label[label] = by_scale
        summary["labels"][label] = {
            "runs_without_truth": len(without_truth),
            "scales": {str(s): _aggregate(rows) for s, rows in sorted(by_scale.items())},
        }

    if len(labels) == 2:
        old, new = labels
        for scale in sorted(set(per_label[old]) & set(per_label[new])):
            o, n = per_label[old][scale], per_label[new][scale]
            summary["mcnemar"][str(scale)] = {
                key: _mcnemar(
                    {r["run"]: r[key] for r in o}, {r["run"]: r[key] for r in n}
                )
                for key in ("top1", "top5")
            }

    (out / "derep-summary.json").write_text(json.dumps(summary, indent=2))
    cols = [
        "label", "run", "scale", "answer_in_db", "answer_source", "rank", "top1", "top5",
        "in_top_tie_group", "stereo_unresolved", "top_tie_group_size", "candidates_found",
        "candidates_without_shifts",
    ]
    with open(out / "derep-percase.tsv", "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for label, row in all_rows:
            vals = {"label": label, **row}
            fh.write("\t".join("" if vals[c] is None else str(vals[c]) for c in cols) + "\n")
    print(json.dumps(summary["mcnemar"] or {"labels": list(summary["labels"])}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="measure on a run set (compute host, identity-free)")
    r.add_argument("--runs-root", action="append", required=True, help="repeatable")
    r.add_argument("--db", required=True)
    r.add_argument("--label", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--tolerance-scale", type=float, action="append")
    r.add_argument("--top", type=int, default=50)
    r.add_argument("--runs", default="", help="comma-separated run folder names")
    r.set_defaults(func=cmd_run)

    g = sub.add_parser("grade", help="grade results against the truth table (local only)")
    g.add_argument("--results", required=True)
    g.add_argument("--truth", required=True)
    g.add_argument("--exclude-cases-file")
    g.add_argument("--labels", required=True, help="OLD,NEW (one or two labels)")
    g.add_argument("--out", required=True)
    g.set_defaults(func=cmd_grade)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
