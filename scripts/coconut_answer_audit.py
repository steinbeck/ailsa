#!/usr/bin/env python3
"""Lost-answer audit for the structure-source switch: `compound-list` on the host, `audit` locally.

`compound-list` is identity-free and may run on the compute host. It has no truth option: it
writes name, source, full InChIKey and first block of every compound of a database file (the
key is computed from the SMILES where the stored key is empty, as in the v5 COCONUT rows).

`audit` reads the benchmark truth table and runs only on the local machine; the truth table
never goes to the compute host and nothing from the audit flows back into the database build
(D-13). For every graded answer it states presence in v5 and v6 at constitution level (first
InChIKey block, never the compound name), overall and in the COCONUT partition. For every answer
present in v5 COCONUT and absent from v6 COCONUT it gives exactly one reason, by this precedence:
removed by an issue list (the list is named), damaged (reason of the structure check), revoked
in the dump, draft in the dump, structure changed under the same COCONUT identifier, absent
from the December dump. Answers hit by a removal row are reported, never put back.

The per-case file holds benchmark identities and is written only under ``--out`` (a private
folder). ``--out`` inside the repository and an existing audit there are refused. The summary
JSON and the terminal output hold counts only. Paths are arguments.
"""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import multiprocessing
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST_COLUMNS = ("name", "source", "inchi_key", "inchi_key_block1")
# issue value of damaged entries; removal tables built before the rename used "D-08"
DAMAGE_ISSUES = ("structure-check", "D-08")
DISP_REMOVED = "removed"
# rows that remove an entry (the second: constitution sibling not itself on the list)
REMOVAL_DISPOSITIONS = (DISP_REMOVED, "removed by constitution, conflicts with list criterion")
REASONS = (
    "revoked in dump",
    "draft in dump",
    "structure changed",
    "absent from December dump",
)
OTHER_REASON = "in dump, not in v6 for another reason"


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


def _full_key(item: tuple[str, str]) -> str:
    smiles, stored = item
    if stored and len(stored) == 27:
        return stored
    return _ik_from_smiles(smiles) or (stored or "")


def cmd_compound_list(args: argparse.Namespace) -> int:
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT name, source, smiles, inchi_key FROM compounds").fetchall()
    finally:
        conn.close()
    items = [(r[2] or "", r[3] or "") for r in rows]
    if args.workers <= 1:
        keys = [_full_key(i) for i in items]
    else:
        with multiprocessing.get_context("fork").Pool(args.workers) as pool:
            keys = list(pool.imap(_full_key, items, chunksize=2000))
    out = Path(args.out)
    with open(out, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        gz.write(("\t".join(LIST_COLUMNS) + "\n").encode())
        for (name, source, _s, _k), key in zip(rows, keys, strict=True):
            line = "\t".join([name or "", source or "", key, key.split("-")[0]]) + "\n"
            gz.write(line.encode())
    print(f"compound-list: {len(rows)} compounds", flush=True)
    return 0


# ---------------------------------------------------------------------------
# audit (local)


def _read_table(path: str) -> list[dict[str, str]]:
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        hdr = fh.readline().rstrip("\n").split("\t")
        return [dict(zip(hdr, ln.rstrip("\n").split("\t"), strict=False)) for ln in fh]


def _is_coconut(source: str) -> bool:
    return "coconut" in (source or "").lower()


def _dump_ids(name: str) -> list[str]:
    """Dump identifiers a v5 name can map to: equal, or with the `.0` parent suffix (Pitfall 1)."""
    return [name, f"{name}.0"]


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _blocks(rows: list[dict[str, str]]) -> tuple[set[str], set[str]]:
    allb: set[str] = set()
    coco: set[str] = set()
    for r in rows:
        b = r.get("inchi_key_block1", "")
        if not b:
            continue
        allb.add(b)
        if _is_coconut(r.get("source", "")):
            coco.add(b)
    return allb, coco


AUDIT_OUTPUTS = ("audit-per-case.tsv", "audit-summary.json")


def _out_refusal(out: Path) -> str | None:
    """Why ``--out`` must not be used: inside the public repository, or an existing audit."""
    repo = HERE.parent.resolve()
    target = out.resolve()
    if target == repo or repo in target.parents:
        return (f"refusing --out {out}: it lies inside the repository {repo}, and the per-case "
                "file holds benchmark answer identities; use a private folder outside it")
    existing = [n for n in AUDIT_OUTPUTS if (out / n).exists()]
    if existing:
        return f"refusing to overwrite {', '.join(existing)} in {out}; use a new folder"
    return None


def cmd_audit(args: argparse.Namespace) -> int:
    refusal = _out_refusal(Path(args.out))
    if refusal:
        print(f"error: {refusal}", file=sys.stderr)
        return 2
    gb = _load_by_path("grade_blind", HERE.parent / "tests" / "case-benchmark" / "grade_blind.py")
    truth = gb.load_truth(args.truth)
    excluded: set[str] = set()
    if args.exclude_cases_file:
        excluded = {
            ln.strip()
            for ln in Path(args.exclude_cases_file).read_text().splitlines()
            if ln.strip()
        }
    v5_rows = _read_table(args.v5_list)
    v6_rows = _read_table(args.v6_list)
    status_rows = _read_table(args.status_lookup)
    removed_rows = _read_table(args.removed)

    v5_all, v5_coco = _blocks(v5_rows)
    v6_all, v6_coco = _blocks(v6_rows)

    removed_by_block: dict[str, list[dict[str, str]]] = {}
    for r in removed_rows:
        if r.get("disposition") in REMOVAL_DISPOSITIONS and r.get("inchi_key_block1"):
            removed_by_block.setdefault(r["inchi_key_block1"], []).append(r)
    status_by_block: dict[str, set[str]] = {}
    block_of_ident: dict[str, str] = {}
    for r in status_rows:
        b = r.get("inchi_key_block1", "")
        if b:
            status_by_block.setdefault(b, set()).add(r.get("status", ""))
        if r.get("identifier"):
            block_of_ident[r["identifier"]] = b
    v5_names_by_block: dict[str, list[str]] = {}
    for r in v5_rows:
        if _is_coconut(r.get("source", "")) and r.get("inchi_key_block1"):
            v5_names_by_block.setdefault(r["inchi_key_block1"], []).append(r["name"])

    def reason_for(block: str) -> str:
        rem = removed_by_block.get(block, [])
        lists = sorted({r["issue"] for r in rem if r["issue"] not in DAMAGE_ISSUES})
        if lists:
            return f"removed by {lists[0]}"
        dam = sorted({r["reason"] for r in rem if r["issue"] in DAMAGE_ISSUES})
        if dam:
            return f"damaged: {dam[0]}"
        statuses = {s.upper() for s in status_by_block.get(block, set())}
        if "APPROVED" not in statuses:
            if "REVOKED" in statuses:
                return "revoked in dump"
            if "DRAFT" in statuses:
                return "draft in dump"
        for name in v5_names_by_block.get(block, []):
            for ident in _dump_ids(name):
                cur = block_of_ident.get(ident)
                if cur is not None and cur != block:
                    return "structure changed"
        if not statuses:
            return "absent from December dump"
        return OTHER_REASON

    presence = {"v5": 0, "v6": 0, "v5_coconut": 0, "v6_coconut": 0}
    classes: dict[str, int] = {}
    lost_by_reason: dict[str, int] = {}
    hits_by_issue: dict[str, int] = {}
    graded = lost = gained = hits_total = 0
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cols = ["case", "answer_block", "v5", "v6", "v5_coconut", "v6_coconut", "reason", "hit_issues"]
    lines = ["\t".join(cols)]
    for case in sorted(truth):
        if case in excluded:
            continue
        t = truth[case]
        block = gb.ik_first(t.get("inchikey"))
        if not block and t.get("smiles"):
            block = gb.ik_first(gb.inchikey_from_smiles(t["smiles"]))
        if not block:
            continue
        graded += 1
        flags = {
            "v5": block in v5_all,
            "v6": block in v6_all,
            "v5_coconut": block in v5_coco,
            "v6_coconut": block in v6_coco,
        }
        for k, v in flags.items():
            presence[k] += int(v)
        cls = "+".join(k for k in ("v5", "v6") if flags[k]) or "neither"
        classes[cls] = classes.get(cls, 0) + 1
        reason = ""
        if flags["v5_coconut"] and not flags["v6_coconut"]:
            reason = reason_for(block)
            lost += 1
            lost_by_reason[reason] = lost_by_reason.get(reason, 0) + 1
        if not flags["v5"] and flags["v6"]:
            gained += 1
        issues = sorted({r["issue"] for r in removed_by_block.get(block, [])})
        if issues:
            hits_total += 1
            for i in issues:
                hits_by_issue[i] = hits_by_issue.get(i, 0) + 1
        lines.append(
            "\t".join(
                [case, block, *("1" if flags[k] else "0" for k in
                                ("v5", "v6", "v5_coconut", "v6_coconut")),
                 reason, ",".join(issues)]
            )
        )
    (out / "audit-per-case.tsv").write_text("\n".join(lines) + "\n")
    summary = {
        "total_graded": graded,
        "excluded_cases": len(excluded),
        "presence": presence,
        "presence_class": classes,
        "lost": lost,
        "lost_by_reason": lost_by_reason,
        "gained": gained,
        "removal_hits_total": hits_total,
        "removal_hits_by_issue": hits_by_issue,
    }
    (out / "audit-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    cl = sub.add_parser("compound-list", help="identity-free name/source/key list of a database")
    cl.add_argument("--db", required=True)
    cl.add_argument("--out", required=True)
    cl.add_argument("--workers", type=int, default=1)
    cl.set_defaults(func=cmd_compound_list)
    au = sub.add_parser("audit", help="lost-answer audit (local only; reads the truth table)")
    au.add_argument("--truth", required=True)
    au.add_argument("--v5-list", required=True)
    au.add_argument("--v6-list", required=True)
    au.add_argument("--status-lookup", required=True)
    au.add_argument("--removed", required=True)
    au.add_argument("--out", required=True)
    au.add_argument("--exclude-cases-file")
    au.set_defaults(func=cmd_audit)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
