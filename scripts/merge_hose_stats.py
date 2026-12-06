#!/usr/bin/env python3
"""Parallel ``hose_stats`` build: split the derived SDF, merge per-part tables, compare, install.

The serial build (``ailsa database generate-hose-stats --sdf ... --chunk-size N``) folds the
statistics of each chunk into the ``hose_stats`` table one chunk after the other
(``DatabaseManager.upsert_hose_stats_incremental``). This script lets the same generator run
on record-disjoint parts of the SDF in parallel, one database per part, and folds the
per-part tables afterwards with exactly the arithmetic of that upsert (pairwise combination
of Chan, Golub and LeVeque):

    n    = n_a + n_b
    d    = mean_b - mean_a
    mean = mean_a + d * (n_b / n)
    m2   = m2_a + m2_b + d * d * (n_a * n_b / n)
    std  = sqrt(m2 / n) if n > 1 else 0.0        (population standard deviation)

Every structural count column (sp3/sp2/sp1, neighbour flags, ring flags) is summed. Folding
part after part gives m2 = sum(m2_i) + sum(n_i * (mean_i - mean)^2). When every part is
exactly one serial chunk (parts of chunk-size records and no unreadable record), the fold
repeats the serial operations in the same order and the result is bit-identical; with other
part boundaries it agrees up to floating-point rounding.

Subcommands
  split    SDF (plain or .gz) -> parts of N records each (part00000.sdf, ...) + manifest.json
  merge    finished part databases, in record order -> one database with the merged hose_stats
  check-runs  before a merge: every part run exited 0, read all records of its SDF (log line
           ``Generation complete`` with compounds + failed = records, failed = 0), and its
           database agrees with the log (rows = total_stats, sum(count) = shifts); the parts
           together cover --expect-records; JSON report, exit 1 on any failure
  compare  hose_stats of two databases: same keys, integer columns exactly, mean/std/m2 within
           a relative tolerance; writes a JSON report, exit 1 on any difference
  install  replace hose_stats of a database COPY with a merged table and copy the
           hose_stats_source/variant/built_utc keys; schema_version and other tables stay

Example (one variant):
  merge_hose_stats.py split --sdf derived.sdf --records-per-part 10000 --out-dir parts/
  # run generate-hose-stats --sdf parts/partNNNNN.sdf --db par/partNNNNN.db per part
  merge_hose_stats.py merge --out merged.db par/part*.db
  merge_hose_stats.py install --from merged.db --into copy-of-reference.db
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

#: Accumulator columns in DB order after (hose_code, radius); see WelfordAccumulator.to_tuple.
ACC_COLS = (
    "count",
    "mean",
    "m2",
    "sp3_count",
    "sp2_count",
    "sp1_count",
    "has_carbon_neighbor",
    "has_oxygen_neighbor",
    "has_nitrogen_neighbor",
    "has_sulfur_neighbor",
    "has_halogen_neighbor",
    "in_3ring",
    "in_4ring",
    "in_aromatic",
)
INT_COLS = tuple(c for c in ACC_COLS if c not in ("mean", "m2"))
FLOAT_COLS = ("mean", "std", "m2")
META_KEYS = ("hose_stats_source", "hose_stats_variant", "hose_stats_built_utc")
CHECKPOINT_KEY = "sdf_hose_stats_mol_index"


class MergeError(Exception):
    """Validation failure; exit status 1."""


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _open_text(path: Path):
    return gzip.open(path, "rt", newline="") if path.suffix == ".gz" else open(path, newline="")


def _connect_ro(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise MergeError(f"database not found: {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _meta(con: sqlite3.Connection) -> dict[str, str]:
    try:
        return dict(con.execute("SELECT key, value FROM schema_meta").fetchall())
    except sqlite3.OperationalError:
        return {}


REBUILD_PENDING_KEY = "coconut_rebuild_pending"  # same key as ailsa.database.schema


def _clear_rebuild_pending(con: sqlite3.Connection, part: str) -> None:
    """Remove ``part`` from the marker import-coconut leaves (stdlib copy of the schema helper)."""
    row = con.execute(
        "SELECT value FROM schema_meta WHERE key = ?", (REBUILD_PENDING_KEY,)
    ).fetchone()
    if row is None:
        return
    rest = [p for p in str(row[0]).split() if p != part]
    if rest:
        con.execute("UPDATE schema_meta SET value = ? WHERE key = ?",
                    (" ".join(rest), REBUILD_PENDING_KEY))
    else:
        con.execute("DELETE FROM schema_meta WHERE key = ?", (REBUILD_PENDING_KEY,))


def _std(n: int, m2: float) -> float:
    return math.sqrt(m2 / n) if n > 1 else 0.0


def fold(acc: list, new: tuple | list) -> None:
    """Fold accumulator ``new`` into ``acc`` in place (same arithmetic as the DB upsert)."""
    old_count, old_mean, old_m2 = acc[0], acc[1], acc[2]
    new_count, new_mean, new_m2 = new[0], new[1], new[2]
    combined_count = old_count + new_count
    delta = new_mean - old_mean
    acc[1] = old_mean + delta * (new_count / combined_count)
    acc[2] = old_m2 + new_m2 + delta * delta * (old_count * new_count / combined_count)
    acc[0] = combined_count
    for i in range(3, len(ACC_COLS)):
        acc[i] += new[i]


# --------------------------------------------------------------------------- split


def split_sdf(sdf: Path, out_dir: Path, records_per_part: int, limit: int | None = None) -> dict:
    """Copy the records of ``sdf`` verbatim into parts of ``records_per_part`` records."""
    if records_per_part < 1:
        raise MergeError("--records-per-part must be at least 1")
    out_dir.mkdir(parents=True, exist_ok=True)
    if any(out_dir.glob("part*.sdf")):
        raise MergeError(f"{out_dir} already holds part files; use a fresh directory")
    parts: list[dict] = []
    digest = hashlib.sha256()
    record = 0  # records completed so far
    fh = None
    lines_in_record = 0
    try:
        with _open_text(sdf) as src:
            for line in src:
                digest.update(line.encode())
                if limit is not None and record >= limit:
                    continue  # keep hashing the whole input for the manifest
                if fh is None:
                    idx = len(parts)
                    name = f"part{idx:05d}.sdf"
                    fh = open(out_dir / name, "w", newline="")
                    parts.append({"file": name, "first_record": record, "records": 0})
                fh.write(line)
                lines_in_record += 1
                if line.rstrip("\r\n").rstrip() == "$$$$":
                    record += 1
                    lines_in_record = 0
                    parts[-1]["records"] += 1
                    if parts[-1]["records"] == records_per_part or (
                        limit is not None and record >= limit
                    ):
                        fh.close()
                        fh = None
    finally:
        if fh is not None:
            fh.close()
    if lines_in_record:
        raise MergeError(
            f"input ends inside a record (after record {record}): {parts[-1]['file']} is incomplete"
        )
    manifest = {
        "input": str(sdf),
        "input_text_sha256": digest.hexdigest(),
        "records_per_part": records_per_part,
        "limit": limit,
        "records": record,
        "parts": parts,
        "created_utc": _utc(),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


# --------------------------------------------------------------------------- merge


def merge_parts(part_dbs: list[Path], out_db: Path) -> dict:
    """Fold the hose_stats of finished part databases (in the given order) into ``out_db``."""
    from ailsa.database.schema import (
        CREATE_HOSE_STATS_INDEX,
        CREATE_HOSE_STATS_MEAN_RADIUS_INDEX,
        CREATE_HOSE_STATS_TABLE,
    )

    if not part_dbs:
        raise MergeError("no part databases given")
    if out_db.exists():
        raise MergeError(f"output exists, refusing to overwrite: {out_db}")
    if len(set(p.resolve() for p in part_dbs)) != len(part_dbs):
        raise MergeError("a part database is listed twice")

    acc: dict[tuple[str, int], list] = {}
    source = variant = None
    per_part = []
    cols = ", ".join(ACC_COLS)
    for path in part_dbs:
        con = _connect_ro(path)
        try:
            meta = _meta(con)
            p_source, p_variant = meta.get("hose_stats_source"), meta.get("hose_stats_variant")
            if p_source is None or p_variant is None:
                raise MergeError(f"{path}: no hose_stats_source/variant (build not finished?)")
            if source is None:
                source, variant = p_source, p_variant
            elif (p_source, p_variant) != (source, variant):
                raise MergeError(
                    f"{path}: source/variant {p_source}/{p_variant} differs from {source}/{variant}"
                )
            try:
                left = con.execute(
                    "SELECT value FROM operation_checkpoint WHERE key = ?", (CHECKPOINT_KEY,)
                ).fetchone()
            except sqlite3.OperationalError:
                left = None
            if left is not None:
                raise MergeError(f"{path}: generator checkpoint still present (build not finished)")
            rows = observations = 0
            for row in con.execute(f"SELECT hose_code, radius, {cols} FROM hose_stats"):
                key = (row[0], row[1])
                new = row[2:]
                rows += 1
                observations += new[0]
                old = acc.get(key)
                if old is None:
                    acc[key] = list(new)
                else:
                    fold(old, new)
            per_part.append({"db": str(path), "rows": rows, "observations": observations})
        finally:
            con.close()

    out_db.parent.mkdir(parents=True, exist_ok=True)
    out = sqlite3.connect(out_db)
    try:
        out.execute("PRAGMA journal_mode = OFF")
        out.execute("PRAGMA synchronous = OFF")
        out.execute(CREATE_HOSE_STATS_TABLE)
        out.execute(
            "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        insert = (
            "INSERT INTO hose_stats (hose_code, radius, std, "
            + cols
            + ") VALUES ("
            + ", ".join("?" * (3 + len(ACC_COLS)))
            + ")"
        )

        def rows_out():
            for key in sorted(acc):
                v = acc[key]
                yield (key[0], key[1], _std(v[0], v[2]), *v)

        out.executemany(insert, rows_out())
        out.execute(CREATE_HOSE_STATS_INDEX)
        out.execute(CREATE_HOSE_STATS_MEAN_RADIUS_INDEX)
        built = _utc()
        meta_out = {
            "hose_stats_source": source,
            "hose_stats_variant": variant,
            "hose_stats_built_utc": built,
            "hose_stats_merge_parts": str(len(part_dbs)),
            "hose_stats_merge_method": "merge_hose_stats.py pairwise fold (= upsert arithmetic)",
        }
        out.executemany(
            "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)", meta_out.items()
        )
        out.commit()
    finally:
        out.close()
    return {
        "out": str(out_db),
        "source": source,
        "variant": variant,
        "parts": len(part_dbs),
        "rows": len(acc),
        "observations": sum(v[0] for v in acc.values()),
        "part_rows": sum(p["rows"] for p in per_part),
        "per_part": per_part,
        "built_utc": built,
    }


# --------------------------------------------------------------------------- check-runs

_COMPLETE_RE = re.compile(
    r"Generation complete: compounds=(\d+), failed=(\d+), shifts=(\d+), total_stats=(\d+)"
)


def _count_records(sdf: Path) -> int:
    n = 0
    with _open_text(sdf) as fh:
        for line in fh:
            if line.rstrip("\r\n").rstrip() == "$$$$":
                n += 1
    return n


def _check_one_run(sdf: Path, db: Path) -> dict:
    base = db.with_suffix("") if db.suffix == ".db" else db
    res: dict = {"sdf": str(sdf), "db": str(db), "records": None, "compounds": None,
                 "failed": None, "shifts": None, "rows": None, "sum_count": None,
                 "ok": False, "problem": ""}
    exit_file = Path(f"{base}.exit")
    log_file = Path(f"{base}.log")
    if not exit_file.is_file():
        res["problem"] = "exit file missing"
        return res
    if exit_file.read_text().strip() != "0":
        res["problem"] = f"exit file is {exit_file.read_text().strip()!r}, not 0"
        return res
    if not sdf.is_file():
        res["problem"] = "sdf missing"
        return res
    res["records"] = _count_records(sdf)
    if not log_file.is_file():
        res["problem"] = "log missing"
        return res
    matches = _COMPLETE_RE.findall(log_file.read_text(errors="replace"))
    if not matches:
        res["problem"] = "no 'Generation complete' line in log"
        return res
    compounds, failed, shifts, total_stats = (int(x) for x in matches[-1])
    res.update(compounds=compounds, failed=failed, shifts=shifts)
    if compounds <= 0:
        res["problem"] = "compounds is 0"
        return res
    if failed != 0:
        res["problem"] = f"failed records: {failed}"
        return res
    if compounds + failed != res["records"]:
        res["problem"] = (
            f"read {compounds + failed} of {res['records']} records (compounds + failed != records)"
        )
        return res
    try:
        con = _connect_ro(db)
    except MergeError as exc:
        res["problem"] = str(exc)
        return res
    try:
        rows, sum_count = con.execute("SELECT COUNT(*), SUM(count) FROM hose_stats").fetchone()
    except sqlite3.Error as exc:
        res["problem"] = f"hose_stats unreadable: {exc}"
        return res
    finally:
        con.close()
    res["rows"], res["sum_count"] = rows, sum_count or 0
    if rows != total_stats:
        res["problem"] = f"db rows {rows} != total_stats {total_stats}"
    elif (sum_count or 0) != shifts:
        res["problem"] = f"db sum(count) {sum_count} != shifts {shifts}"
    else:
        res["ok"] = True
    return res


def check_runs(tasks: Path, expect_records: int) -> dict:
    """Prove every part run read its whole input; see the module docstring."""
    parts = []
    for line in tasks.read_text().splitlines():
        fields = line.split()
        if not fields or fields[0].startswith("#"):  # blank and comment lines, as the driver
            continue
        if len(fields) != 3:
            raise MergeError(f"bad task line (need '<sdf> <db> <variant>'): {line!r}")
        parts.append(_check_one_run(Path(fields[0]), Path(fields[1])))
    if not parts:
        raise MergeError("no tasks in task file")
    covered = sum(p["records"] or 0 for p in parts if p["ok"])
    ok = all(p["ok"] for p in parts) and covered == expect_records
    return {"parts": parts, "covered": covered, "expected": expect_records, "ok": ok,
            "checked_utc": _utc()}


# --------------------------------------------------------------------------- compare


def _rel(a: float, b: float) -> float:
    if a == b:
        return 0.0
    return abs(a - b) / max(abs(a), abs(b))


def compare_dbs(db_a: Path, db_b: Path, rel_tol: float = 1e-9, abs_tol: float = 0.0,
                max_examples: int = 10) -> dict:
    """Compare hose_stats row by row (streaming, in primary-key order)."""
    names = ("hose_code", "radius") + INT_COLS + FLOAT_COLS
    sql = (
        "SELECT " + ", ".join(names) + " FROM hose_stats ORDER BY hose_code, radius"
    )
    con_a, con_b = _connect_ro(db_a), _connect_ro(db_b)
    n_int = len(INT_COLS)
    report: dict = {
        "a": str(db_a),
        "b": str(db_b),
        "rel_tol": rel_tol,
        "abs_tol": abs_tol,
        "rows_a": 0,
        "rows_b": 0,
        "only_in_a": 0,
        "only_in_b": 0,
        "int_mismatch_rows": 0,
        "float_beyond_tol_rows": 0,
        "rows_bit_identical": 0,
        "max_rel_diff": {c: 0.0 for c in FLOAT_COLS},
        "examples": [],
    }
    try:
        it_a, it_b = con_a.execute(sql), con_b.execute(sql)
        ra, rb = next(it_a, None), next(it_b, None)
        while ra is not None or rb is not None:
            ka = (ra[0], ra[1]) if ra is not None else None
            kb = (rb[0], rb[1]) if rb is not None else None
            if kb is None or (ka is not None and ka < kb):
                report["rows_a"] += 1
                report["only_in_a"] += 1
                if len(report["examples"]) < max_examples:
                    report["examples"].append({"only_in": "a", "key": list(ka)})
                ra = next(it_a, None)
                continue
            if ka is None or kb < ka:
                report["rows_b"] += 1
                report["only_in_b"] += 1
                if len(report["examples"]) < max_examples:
                    report["examples"].append({"only_in": "b", "key": list(kb)})
                rb = next(it_b, None)
                continue
            report["rows_a"] += 1
            report["rows_b"] += 1
            ints_a, ints_b = ra[2 : 2 + n_int], rb[2 : 2 + n_int]
            fl_a, fl_b = ra[2 + n_int :], rb[2 + n_int :]
            int_bad = ints_a != ints_b
            fl_bad = False
            for col, x, y in zip(FLOAT_COLS, fl_a, fl_b, strict=True):
                r = _rel(x, y)
                if r > report["max_rel_diff"][col]:
                    report["max_rel_diff"][col] = r
                if not math.isclose(x, y, rel_tol=rel_tol, abs_tol=abs_tol):
                    fl_bad = True
            if int_bad:
                report["int_mismatch_rows"] += 1
            if fl_bad:
                report["float_beyond_tol_rows"] += 1
            if not int_bad and fl_a == fl_b:
                report["rows_bit_identical"] += 1
            if (int_bad or fl_bad) and len(report["examples"]) < max_examples:
                report["examples"].append(
                    {"key": list(ka), "a": list(ra[2:]), "b": list(rb[2:])}
                )
            ra, rb = next(it_a, None), next(it_b, None)
    finally:
        con_a.close()
        con_b.close()
    report["equal_within_tol"] = (
        report["only_in_a"] == 0
        and report["only_in_b"] == 0
        and report["int_mismatch_rows"] == 0
        and report["float_beyond_tol_rows"] == 0
    )
    report["bit_identical"] = report["equal_within_tol"] and (
        report["rows_bit_identical"] == report["rows_a"]
    )
    return report


# --------------------------------------------------------------------------- install


def install_hose_stats(src_db: Path, target_db: Path) -> dict:
    """Replace hose_stats of ``target_db`` (a copy) by the table in ``src_db``."""
    if src_db.resolve() == target_db.resolve():
        raise MergeError("source and target are the same file")
    if not target_db.is_file():
        raise MergeError(f"target not found: {target_db}")
    try:
        from ailsa.database.finder import DatabaseFinder

        live = DatabaseFinder.find_derep_database()
    except Exception:  # noqa: BLE001 - finder is optional here
        live = None
    if live is not None and Path(live).resolve() == target_db.resolve():
        raise MergeError(f"refusing to modify the live reference database {live}")

    con_src = _connect_ro(src_db)
    try:
        src_meta = _meta(con_src)
        src_rows = con_src.execute("SELECT COUNT(*) FROM hose_stats").fetchone()[0]
    finally:
        con_src.close()
    missing = [k for k in META_KEYS if k not in src_meta]
    if missing:
        raise MergeError(f"{src_db}: schema_meta lacks {missing}")

    # URI mode on the main connection makes ATTACH honour "?mode=ro" for the source.
    con = sqlite3.connect(f"file:{target_db}", uri=True, isolation_level=None)
    try:
        ddl = con.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'hose_stats'"
        ).fetchone()
        if ddl is None:
            raise MergeError(f"{target_db}: no hose_stats table")
        index_ddl = [
            r[0]
            for r in con.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'index' AND tbl_name = 'hose_stats' "
                "AND sql IS NOT NULL ORDER BY name"
            )
        ]
        version_before = con.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        rows_before = con.execute("SELECT COUNT(*) FROM hose_stats").fetchone()[0]
        names = ("hose_code", "radius", "mean", "std") + ACC_COLS
        cols = ", ".join(dict.fromkeys(names))
        con.execute("ATTACH DATABASE ? AS src", (f"file:{src_db}?mode=ro",))
        con.execute("BEGIN")
        con.execute("DROP TABLE hose_stats")
        con.execute(ddl[0])
        con.execute(
            f"INSERT INTO hose_stats ({cols}) SELECT {cols} FROM src.hose_stats "
            "ORDER BY hose_code, radius"
        )
        for stmt in index_ddl:
            con.execute(stmt)
        for key in META_KEYS:
            con.execute(
                "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
                (key, src_meta[key]),
            )
        _clear_rebuild_pending(con, "hose_stats")
        rows_after = con.execute("SELECT COUNT(*) FROM hose_stats").fetchone()[0]
        version_after = con.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        if rows_after != src_rows or version_after != version_before:
            con.execute("ROLLBACK")
            raise MergeError(
                f"install check failed: rows {rows_after} vs {src_rows}, "
                f"schema_version {version_after} vs {version_before}"
            )
        con.execute("COMMIT")
        con.execute("DETACH DATABASE src")
    finally:
        con.close()
    return {
        "target": str(target_db),
        "source_db": str(src_db),
        "rows_before": rows_before,
        "rows_after": rows_after,
        "schema_version": version_before[0] if version_before else None,
        "meta": {k: src_meta[k] for k in META_KEYS},
        "indexes": len(index_ddl),
    }


# --------------------------------------------------------------------------- cli


def _emit(obj: dict, report: Path | None) -> None:
    text = json.dumps(obj, indent=2)
    if report is not None:
        report.write_text(text + "\n")
    print(text)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("split", help="split an SDF into parts of N records")
    sp.add_argument("--sdf", type=Path, required=True)
    sp.add_argument("--out-dir", type=Path, required=True)
    sp.add_argument("--records-per-part", type=int, required=True)
    sp.add_argument("--limit", type=int, default=None, help="only the first LIMIT records")

    mp = sub.add_parser("merge", help="fold finished part databases (record order)")
    mp.add_argument("--out", type=Path, required=True)
    mp.add_argument("--report", type=Path, default=None)
    mp.add_argument("parts", type=Path, nargs="+")

    kp = sub.add_parser("check-runs", help="verify finished part runs before merging")
    kp.add_argument("--tasks", type=Path, required=True)
    kp.add_argument("--expect-records", type=int, required=True)
    kp.add_argument("--report", type=Path, default=None)

    cp = sub.add_parser("compare", help="compare hose_stats of two databases")
    cp.add_argument("a", type=Path)
    cp.add_argument("b", type=Path)
    cp.add_argument("--rel-tol", type=float, default=1e-9)
    cp.add_argument("--abs-tol", type=float, default=0.0)
    cp.add_argument("--report", type=Path, default=None)

    ip = sub.add_parser("install", help="replace hose_stats of a database copy")
    ip.add_argument("--from", dest="src", type=Path, required=True)
    ip.add_argument("--into", dest="target", type=Path, required=True)
    ip.add_argument("--report", type=Path, default=None)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "split":
            _emit(split_sdf(args.sdf, args.out_dir, args.records_per_part, args.limit), None)
            return 0
        if args.cmd == "merge":
            # keep the given order: it must be record order for the fold to match the serial run
            _emit(merge_parts(list(args.parts), args.out), args.report)
            return 0
        if args.cmd == "check-runs":
            rep = check_runs(args.tasks, args.expect_records)
            _emit(rep, args.report)
            return 0 if rep["ok"] else 1
        if args.cmd == "compare":
            rep = compare_dbs(args.a, args.b, args.rel_tol, args.abs_tol)
            _emit(rep, args.report)
            return 0 if rep["equal_within_tol"] else 1
        if args.cmd == "install":
            _emit(install_hose_stats(args.src, args.target), args.report)
            return 0
    except MergeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
