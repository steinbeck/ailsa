"""Tests for scripts/merge_hose_stats.py on synthetic data (no real compounds)."""
from __future__ import annotations

import gzip
import importlib.util
import json
import math
import random
import sqlite3
import statistics
from pathlib import Path

import pytest

from ailsa.database import DatabaseManager
from ailsa.prediction.stats_generator import WelfordAccumulator

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_hose_stats.py"
KEYS = [(f"C-{i % 7};X{i}", 1 + i % 6) for i in range(40)]


def _load():
    spec = importlib.util.spec_from_file_location("merge_hose_stats", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _observations(seed: int = 7, n_chunks: int = 8) -> list[list[tuple]]:
    """Per chunk: list of (key, shift, hybridisation, neighbours, ring flags)."""
    rnd = random.Random(seed)
    chunks = []
    for _ in range(n_chunks):
        obs = []
        for _ in range(rnd.randint(30, 80)):
            key = rnd.choice(KEYS)
            # some keys always see the same value (m2 must stay exactly 0)
            shift = 42.5 if key[0].endswith("X3") else rnd.uniform(5.0, 210.0)
            obs.append(
                (
                    key,
                    shift,
                    rnd.choice(["sp3", "sp2", "sp1"]),
                    {"C": rnd.randint(0, 3), "O": rnd.randint(0, 1), "Cl": rnd.randint(0, 1)},
                    (rnd.random() < 0.1, rnd.random() < 0.1, rnd.random() < 0.3),
                )
            )
        chunks.append(obs)
    return chunks


def _chunk_tuples(obs: list[tuple]) -> list[tuple]:
    """What the generator upserts for one chunk (16-element tuples)."""
    acc: dict[tuple, WelfordAccumulator] = {}
    for key, shift, hyb, neigh, (r3, r4, aro) in obs:
        a = acc.setdefault(key, WelfordAccumulator())
        a.update_with_neighbors(shift, hyb, neigh)
        a.in_3ring += r3
        a.in_4ring += r4
        a.in_aromatic += aro
    return [k + a.to_tuple() for k, a in acc.items() if a.count > 0]


def _build_db(path: Path, chunks: list[list[tuple]], variant: str = "all") -> Path:
    with DatabaseManager(path) as db:
        db.create_tables()
        for obs in chunks:
            db.upsert_hose_stats_incremental(_chunk_tuples(obs))
        for key, value in (
            ("hose_stats_source", "shiftpred"),
            ("hose_stats_variant", variant),
            ("hose_stats_built_utc", "2026-01-01T00:00:00Z"),
        ):
            db.connection.execute(
                "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)", (key, value)
            )
        db.connection.commit()
    return path


def _rows(path: Path) -> dict:
    con = sqlite3.connect(path)
    try:
        cur = con.execute("SELECT * FROM hose_stats")
        names = [d[0] for d in cur.description]
        return {(r[0], r[1]): dict(zip(names, r, strict=True)) for r in cur}
    finally:
        con.close()


def test_merge_of_one_chunk_per_part_is_bit_identical(tmp_path: Path) -> None:
    mod = _load()
    chunks = _observations()
    serial = _build_db(tmp_path / "serial.db", chunks)
    parts = [_build_db(tmp_path / f"p{i}.db", [c]) for i, c in enumerate(chunks)]
    merged = tmp_path / "merged.db"
    rep = mod.merge_parts(parts, merged)
    assert rep["rows"] == len(_rows(serial))
    cmp = mod.compare_dbs(serial, merged)
    assert cmp["equal_within_tol"] and cmp["bit_identical"], cmp
    # the std column is derived exactly as the generator derives it
    for row in _rows(merged).values():
        expect = math.sqrt(row["m2"] / row["count"]) if row["count"] > 1 else 0.0
        assert row["std"] == expect


def test_merge_with_other_boundaries_matches_within_tolerance(tmp_path: Path) -> None:
    mod = _load()
    chunks = _observations(seed=11, n_chunks=9)
    serial = _build_db(tmp_path / "serial.db", chunks)
    # re-cut the same observation stream into 4 parts with different boundaries;
    # each part is again processed in "chunks" of its own
    flat = [o for c in chunks for o in c]
    cut = [0, 37, 150, 333, len(flat)]
    parts = []
    for i in range(4):
        seg = flat[cut[i] : cut[i + 1]]
        sub = [seg[j : j + 50] for j in range(0, len(seg), 50)]
        parts.append(_build_db(tmp_path / f"p{i}.db", sub))
    merged = tmp_path / "merged.db"
    mod.merge_parts(parts, merged)
    cmp = mod.compare_dbs(serial, merged, rel_tol=1e-9)
    assert cmp["equal_within_tol"], cmp
    # and both equal the direct population statistics of all values
    by_key: dict = {}
    for key, shift, hyb, neigh, rings in flat:
        by_key.setdefault(key, []).append((shift, hyb, neigh, rings))
    rows = _rows(merged)
    assert set(rows) == set(by_key)
    for key, vals in by_key.items():
        shifts = [v[0] for v in vals]
        row = rows[key]
        assert row["count"] == len(shifts)
        assert math.isclose(row["mean"], statistics.fmean(shifts), rel_tol=1e-12)
        assert math.isclose(row["std"], statistics.pstdev(shifts), rel_tol=1e-9, abs_tol=1e-12)
        assert row["sp3_count"] == sum(v[1] == "sp3" for v in vals)
        assert row["has_halogen_neighbor"] == sum(v[2]["Cl"] > 0 for v in vals)
        assert row["in_aromatic"] == sum(v[3][2] for v in vals)
    constant = [r for k, r in rows.items() if k[0].endswith("X3")]
    assert constant and all(r["m2"] == 0.0 and r["std"] == 0.0 for r in constant)


def test_compare_reports_differences(tmp_path: Path) -> None:
    mod = _load()
    chunks = _observations()
    a = _build_db(tmp_path / "a.db", chunks)
    b = _build_db(tmp_path / "b.db", chunks)
    con = sqlite3.connect(b)
    key = con.execute("SELECT hose_code, radius FROM hose_stats LIMIT 1").fetchone()
    con.execute(
        "UPDATE hose_stats SET mean = mean * (1 + 1e-6), sp2_count = sp2_count + 1 "
        "WHERE hose_code = ? AND radius = ?",
        key,
    )
    con.execute(
        "INSERT INTO hose_stats (hose_code, radius, mean, std, count) VALUES ('Z', 1, 1, 0, 1)"
    )
    con.commit()
    con.close()
    cmp = mod.compare_dbs(a, b)
    assert not cmp["equal_within_tol"]
    assert cmp["only_in_b"] == 1 and cmp["only_in_a"] == 0
    assert cmp["int_mismatch_rows"] == 1 and cmp["float_beyond_tol_rows"] == 1
    assert mod.main(["compare", str(a), str(b)]) == 1
    assert mod.main(["compare", str(a), str(a)]) == 0


def test_merge_refuses_mixed_or_unfinished_parts(tmp_path: Path) -> None:
    mod = _load()
    chunks = _observations()
    p_all = _build_db(tmp_path / "all.db", chunks[:2], "all")
    p_ok = _build_db(tmp_path / "ok.db", chunks[2:4], "supported")
    with pytest.raises(mod.MergeError, match="differs"):
        mod.merge_parts([p_all, p_ok], tmp_path / "m1.db")
    p_unfinished = _build_db(tmp_path / "all2.db", chunks[4:6], "all")
    with DatabaseManager(p_unfinished) as db:
        db.set_checkpoint("sdf_hose_stats_mol_index", "5")
    with pytest.raises(mod.MergeError, match="checkpoint"):
        mod.merge_parts([p_all, p_unfinished], tmp_path / "m2.db")
    out = tmp_path / "m3.db"
    out.write_text("")
    with pytest.raises(mod.MergeError, match="overwrite"):
        mod.merge_parts([p_all], out)


def test_install_replaces_only_hose_stats(tmp_path: Path) -> None:
    mod = _load()
    chunks = _observations()
    merged_src = [_build_db(tmp_path / f"p{i}.db", [c], "supported") for i, c in enumerate(chunks)]
    merged = tmp_path / "merged.db"
    mod.merge_parts(merged_src, merged)

    target = tmp_path / "copy.db"
    _build_db(target, _observations(seed=99, n_chunks=2), "all")
    with DatabaseManager(target) as db:
        db.connection.execute("UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'")
        db.connection.execute(
            "INSERT INTO compounds (smiles, formula, formula_normalized, source) "
            "VALUES ('C', 'CH4', 'CH4', 'test')"
        )
        db.connection.commit()
    rep = mod.install_hose_stats(merged, target)
    assert rep["schema_version"] == "7"
    assert mod.compare_dbs(merged, target)["bit_identical"]
    con = sqlite3.connect(target)
    meta = dict(con.execute("SELECT key, value FROM schema_meta"))
    assert meta["schema_version"] == "7"
    assert meta["hose_stats_variant"] == "supported"
    assert con.execute("SELECT COUNT(*) FROM compounds").fetchone()[0] == 1
    idx = {
        r[0]
        for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='hose_stats'"
        )
    }
    assert {"idx_hose_stats_code", "idx_hose_stats_mean_radius"} <= idx
    con.close()


def test_install_clears_its_part_of_the_rebuild_marker(tmp_path: Path) -> None:
    mod = _load()
    src = _build_db(tmp_path / "src.db", [_observations(n_chunks=1)[0]], "all")
    target = tmp_path / "copy.db"
    _build_db(target, _observations(seed=5, n_chunks=1), "all")
    con = sqlite3.connect(target)
    con.execute("INSERT INTO schema_meta VALUES ('coconut_rebuild_pending', "
                "'hose_stats bond_pair_stats')")
    con.commit()
    con.close()
    mod.install_hose_stats(src, target)
    con = sqlite3.connect(target)
    meta = dict(con.execute("SELECT key, value FROM schema_meta"))
    con.close()
    assert meta["coconut_rebuild_pending"] == "bond_pair_stats"


def _fake_sdf(n: int) -> str:
    recs = []
    for i in range(n):
        title = "" if i % 3 == 0 else f"rec{i}"  # blank title lines must not confuse the split
        counts = "  0  0  0  0  0  0  0  0  0  0999 V2000"
        recs.append(f"{title}\n  fake\n\n{counts}\nM  END\n> <ID>\n{i}\n\n$$$$\n")
    return "".join(recs)


@pytest.mark.parametrize("gz", [False, True])
def test_split_copies_records_verbatim(tmp_path: Path, gz: bool) -> None:
    mod = _load()
    text = _fake_sdf(23)
    src = tmp_path / ("in.sdf.gz" if gz else "in.sdf")
    if gz:
        with gzip.open(src, "wt", newline="") as fh:
            fh.write(text)
    else:
        src.write_text(text)
    man = mod.split_sdf(src, tmp_path / "parts", 5)
    assert man["records"] == 23
    assert [p["records"] for p in man["parts"]] == [5, 5, 5, 5, 3]
    assert [p["first_record"] for p in man["parts"]] == [0, 5, 10, 15, 20]
    joined = "".join((tmp_path / "parts" / p["file"]).read_text() for p in man["parts"])
    assert joined == text
    assert json.loads((tmp_path / "parts" / "manifest.json").read_text())["records"] == 23

    head = mod.split_sdf(src, tmp_path / "head", 4, limit=10)
    assert [p["records"] for p in head["parts"]] == [4, 4, 2]
    assert "".join((tmp_path / "head" / p["file"]).read_text() for p in head["parts"]) == "".join(
        text.split("$$$$\n")[i] + "$$$$\n" for i in range(10)
    )


def test_split_rejects_truncated_input(tmp_path: Path) -> None:
    mod = _load()
    src = tmp_path / "in.sdf"
    src.write_text(_fake_sdf(3) + "partial\n  fake\n")
    with pytest.raises(mod.MergeError, match="inside a record"):
        mod.split_sdf(src, tmp_path / "parts", 2)


# --------------------------------------------------------------------------- check-runs


def _part(tmp_path: Path, name: str, records: int, *, seed: int, compounds=None, failed=0,
          exit_code=0, shifts_delta=0, rows_delta=0, write_exit=True) -> tuple[Path, Path]:
    sdf = tmp_path / f"{name}.sdf"
    sdf.write_text("".join(f"rec{i}\n\n\n$$$$\n" for i in range(records)))
    db = _build_db(tmp_path / f"{name}.db", _observations(seed=seed, n_chunks=1))
    con = sqlite3.connect(db)
    rows, total = con.execute("SELECT COUNT(*), SUM(count) FROM hose_stats").fetchone()
    con.close()
    comp = records - failed if compounds is None else compounds
    (tmp_path / f"{name}.log").write_text(
        "noise\n"
        f"Generation complete: compounds={comp}, failed={failed}, "
        f"shifts={total + shifts_delta}, total_stats={rows + rows_delta}\n"
    )
    if write_exit:
        (tmp_path / f"{name}.exit").write_text(f"{exit_code}\n")
    return sdf, db


def _tasks(tmp_path: Path, parts: list[tuple[Path, Path]]) -> Path:
    tf = tmp_path / "tasks.txt"
    tf.write_text("".join(f"{s} {d} all\n" for s, d in parts))
    return tf


def _run_check(mod, tmp_path: Path, parts, expect: int):
    rep = tmp_path / "rep.json"
    rc = mod.main(
        ["check-runs", "--tasks", str(_tasks(tmp_path, parts)), "--expect-records", str(expect),
         "--report", str(rep)]
    )
    return rc, json.loads(rep.read_text())


def test_check_runs_ok(tmp_path: Path) -> None:
    mod = _load()
    parts = [_part(tmp_path, "a", 2, seed=1), _part(tmp_path, "b", 3, seed=2)]
    rc, rep = _run_check(mod, tmp_path, parts, 5)
    assert rc == 0 and rep["ok"] and rep["covered"] == 5
    assert all(p["ok"] for p in rep["parts"])


def test_check_runs_skips_comment_lines(tmp_path: Path) -> None:
    mod = _load()
    parts = [_part(tmp_path, "a", 2, seed=1), _part(tmp_path, "b", 3, seed=2)]
    tf = tmp_path / "commented.txt"
    tf.write_text("# part list three\n" + _tasks(tmp_path, parts).read_text() + "  # end\n")
    rep = mod.check_runs(tf, 5)
    assert rep["ok"] and len(rep["parts"]) == 2


def test_check_runs_missing_exit_or_nonzero(tmp_path: Path) -> None:
    mod = _load()
    parts = [
        _part(tmp_path, "a", 2, seed=1, write_exit=False),
        _part(tmp_path, "b", 3, seed=2, exit_code=1),
    ]
    rc, rep = _run_check(mod, tmp_path, parts, 5)
    assert rc == 1 and not rep["ok"]
    assert [p["ok"] for p in rep["parts"]] == [False, False]
    assert all(p["problem"] for p in rep["parts"])


def test_check_runs_read_shortfall(tmp_path: Path) -> None:
    mod = _load()
    parts = [_part(tmp_path, "a", 4, seed=1, compounds=3)]
    rc, rep = _run_check(mod, tmp_path, parts, 4)
    assert rc == 1 and "records" in rep["parts"][0]["problem"]


def test_check_runs_failed_records(tmp_path: Path) -> None:
    mod = _load()
    parts = [_part(tmp_path, "a", 4, seed=1, failed=1)]
    rc, rep = _run_check(mod, tmp_path, parts, 4)
    assert rc == 1 and "failed" in rep["parts"][0]["problem"]


def test_check_runs_db_mismatch(tmp_path: Path) -> None:
    mod = _load()
    rc, _ = _run_check(mod, tmp_path, [_part(tmp_path, "a", 2, seed=1, rows_delta=1)], 2)
    assert rc == 1
    rc, _ = _run_check(mod, tmp_path, [_part(tmp_path, "b", 2, seed=1, shifts_delta=1)], 2)
    assert rc == 1


def test_check_runs_coverage(tmp_path: Path) -> None:
    mod = _load()
    parts = [_part(tmp_path, "a", 2, seed=1), _part(tmp_path, "b", 3, seed=2)]
    rc, rep = _run_check(mod, tmp_path, parts, 6)
    assert rc == 1 and rep["covered"] == 5 and rep["expected"] == 6
