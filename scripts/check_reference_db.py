#!/usr/bin/env python3
"""Read-only full check of a reference database file against an expectations JSON.

    check_reference_db.py --db PATH --expect EXPECT.json --out VERDICT.json
                          [--provenance P.json ...] [--quick-check]

The database is opened with ``mode=ro``; nothing in it is changed. Metrics (counts only, no
compound identities): compounds, compounds_by_source, coconut_shift_rows, coconut_null_atom_index,
coconut_null_sigma, coconut_status, coconut_compounds_without_shifts, nmrshiftdb_shift_rows,
bond_pair_stats, hose_stats_rows, hose_meta, rebuild_pending (marker of import-coconut, None
once every cleared part is rebuilt), schema_version, user_version, page_size,
operation_checkpoint_rows, coconut_removed_rows, coconut_removed_by_issue,
coconut_removed_distinct_ids, coconut_empty_inchi_key, duplicate_names,
provenance_keys_equal / provenance_keys_given (schema_meta values equal to the values in the
given JSON files) and, with ``--quick-check``, quick_check. Every metric named in the
expectations JSON is compared (nested dicts as wholes). A missing table yields 0 or an empty
value. The verdict JSON holds metrics, expected, mismatches, result (PASS|FAIL), db and
checked_utc; exit 0 on PASS, 1 on FAIL.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

COC = "compound_id IN (SELECT id FROM compounds WHERE source = 'coconut')"
HOSE_META_KEYS = ("hose_stats_source", "hose_stats_variant", "hose_stats_built_utc")


def _scalar(con: sqlite3.Connection, sql: str, default=0):
    try:
        row = con.execute(sql).fetchone()
    except sqlite3.OperationalError:
        return default
    return default if row is None or row[0] is None else row[0]


def _mapping(con: sqlite3.Connection, sql: str) -> dict:
    try:
        return {k: v for k, v in con.execute(sql).fetchall()}
    except sqlite3.OperationalError:
        return {}


def collect_metrics(db: Path, provenance: list[Path], quick_check: bool) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        meta = _mapping(con, "SELECT key, value FROM schema_meta")
        m: dict = {
            "compounds": _scalar(con, "SELECT COUNT(*) FROM compounds"),
            "compounds_by_source": _mapping(
                con, "SELECT source, COUNT(*) FROM compounds GROUP BY source"
            ),
            "coconut_shift_rows": _scalar(con, f"SELECT COUNT(*) FROM shifts WHERE {COC}"),
            "coconut_null_atom_index": _scalar(
                con, f"SELECT COUNT(*) FROM shifts WHERE {COC} AND atom_index IS NULL"
            ),
            "coconut_null_sigma": _scalar(
                con, f"SELECT COUNT(*) FROM shifts WHERE {COC} AND sigma IS NULL"
            ),
            "coconut_status": _mapping(
                con, f"SELECT status, COUNT(*) FROM shifts WHERE {COC} GROUP BY status"
            ),
            "coconut_compounds_without_shifts": _scalar(
                con,
                "SELECT COUNT(*) FROM compounds c WHERE c.source = 'coconut' AND NOT EXISTS "
                "(SELECT 1 FROM shifts s WHERE s.compound_id = c.id)",
            ),
            "nmrshiftdb_shift_rows": _scalar(
                con,
                "SELECT COUNT(*) FROM shifts WHERE compound_id IN "
                "(SELECT id FROM compounds WHERE source != 'coconut')",
            ),
            "bond_pair_stats": _scalar(con, "SELECT COUNT(*) FROM bond_pair_stats"),
            "hose_stats_rows": _scalar(con, "SELECT COUNT(*) FROM hose_stats"),
            "hose_meta": {k: meta.get(k) for k in HOSE_META_KEYS},
            "rebuild_pending": meta.get("coconut_rebuild_pending"),
            "schema_version": meta.get("schema_version"),
            "user_version": _scalar(con, "PRAGMA user_version"),
            "page_size": _scalar(con, "PRAGMA page_size"),
            "operation_checkpoint_rows": _scalar(con, "SELECT COUNT(*) FROM operation_checkpoint"),
            "coconut_removed_rows": _scalar(con, "SELECT COUNT(*) FROM coconut_removed"),
            "coconut_removed_by_issue": _mapping(
                con, "SELECT issue, COUNT(*) FROM coconut_removed GROUP BY issue"
            ),
            "coconut_removed_distinct_ids": _scalar(
                con, "SELECT COUNT(DISTINCT coconut_id) FROM coconut_removed"
            ),
            "coconut_empty_inchi_key": _scalar(
                con,
                "SELECT COUNT(*) FROM compounds WHERE source = 'coconut' "
                "AND (inchi_key IS NULL OR inchi_key = '')",
            ),
            "duplicate_names": _scalar(
                con,
                "SELECT COUNT(*) FROM (SELECT name FROM compounds WHERE source = 'coconut' "
                "GROUP BY name HAVING COUNT(*) > 1)",
            ),
        }
        equal = given = 0
        for path in provenance:
            for key, value in json.loads(path.read_text()).items():
                given += 1
                if meta.get(key) == str(value):
                    equal += 1
        m["provenance_keys_equal"] = equal
        m["provenance_keys_given"] = given
        if quick_check:
            m["quick_check"] = _scalar(con, "PRAGMA quick_check", default="unreadable")
    finally:
        con.close()
    return m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--db", type=Path, required=True)
    ap.add_argument("--expect", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--provenance", type=Path, action="append", default=[])
    ap.add_argument("--quick-check", action="store_true")
    args = ap.parse_args(argv)
    if not args.db.is_file():
        print(f"ERROR: database not found: {args.db}", file=sys.stderr)
        return 1
    expected = json.loads(args.expect.read_text())
    metrics = collect_metrics(args.db, args.provenance, args.quick_check)
    mismatches = {
        k: [metrics.get(k), v] for k, v in expected.items() if metrics.get(k) != v
    }
    verdict = {
        "db": str(args.db),
        "metrics": metrics,
        "expected": expected,
        "mismatches": mismatches,
        "result": "PASS" if not mismatches else "FAIL",
        "checked_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    args.out.write_text(json.dumps(verdict, indent=1) + "\n")
    print(f"{verdict['result']}: {len(expected)} expectations, {len(mismatches)} mismatches")
    for k, (actual, want) in mismatches.items():
        print(f"  {k}: actual={actual!r} expected={want!r}")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
