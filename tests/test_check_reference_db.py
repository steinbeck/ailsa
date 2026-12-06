"""Tests for scripts/check_reference_db.py on a synthetic database (no real compounds)."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord
from ailsa.database.schema import ensure_coconut_removed_table

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_reference_db.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_reference_db", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "ref.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        for name, source in [("T1", "coconut"), ("T2", "coconut"), ("N1", "nmrshiftdb")]:
            rec = CompoundRecord(name=name, smiles="CCO", formula="C2H6O", carbon_count=2,
                                 source=source)
            rec.shifts = [ShiftRecord(shift_ppm=60.0, atom_index=0, hydrogen_count=2)]
            db.insert_compound(rec)
        db.connection.execute(
            "INSERT INTO schema_meta (key, value) VALUES ('prov_a', '5'), ('prov_b', 'x')"
        )
        db.connection.commit()
    return db_path


def _run(mod, tmp_path: Path, expect: dict, *extra: str) -> tuple[int, dict]:
    db = _make_db(tmp_path) if not (tmp_path / "ref.db").exists() else tmp_path / "ref.db"
    ex = tmp_path / "expect.json"
    ex.write_text(json.dumps(expect))
    out = tmp_path / "verdict.json"
    rc = mod.main(["--db", str(db), "--expect", str(ex), "--out", str(out), *extra])
    return rc, json.loads(out.read_text())


def test_check_pass(tmp_path: Path) -> None:
    mod = _load()
    rc, v = _run(mod, tmp_path, {"compounds": 3, "compounds_by_source":
                                 {"coconut": 2, "nmrshiftdb": 1},
                                 "coconut_shift_rows": 2, "nmrshiftdb_shift_rows": 1,
                                 "coconut_null_atom_index": 0,
                                 "coconut_compounds_without_shifts": 0})
    assert rc == 0 and v["result"] == "PASS" and v["metrics"]["compounds"] == 3
    assert v["mismatches"] == {}


def test_check_mismatch(tmp_path: Path) -> None:
    mod = _load()
    rc, v = _run(mod, tmp_path, {"compounds": 3, "coconut_shift_rows": 99})
    assert rc == 1 and v["result"] == "FAIL"
    assert v["mismatches"] == {"coconut_shift_rows": [2, 99]}


def test_check_provenance_equal(tmp_path: Path) -> None:
    mod = _load()
    prov = tmp_path / "prov.json"
    prov.write_text(json.dumps({"prov_a": 5, "prov_b": "y"}))
    rc, v = _run(mod, tmp_path, {"provenance_keys_equal": 2}, "--provenance", str(prov))
    assert v["metrics"]["provenance_keys_equal"] == 1
    assert v["metrics"]["provenance_keys_given"] == 2
    assert rc == 1


def test_check_read_only(tmp_path: Path) -> None:
    mod = _load()
    db = _make_db(tmp_path)
    before = (db.stat().st_size, db.stat().st_mtime_ns)
    rc, _ = _run(mod, tmp_path, {"compounds": 3}, "--quick-check")
    assert rc == 0
    assert (db.stat().st_size, db.stat().st_mtime_ns) == before
    assert not any(p.name.startswith("ref.db-") for p in tmp_path.iterdir()), os.listdir(tmp_path)


def test_check_quick_check_flag(tmp_path: Path) -> None:
    mod = _load()
    rc, v = _run(mod, tmp_path, {"quick_check": "ok"}, "--quick-check")
    assert rc == 0 and v["metrics"]["quick_check"] == "ok"


def test_check_removed_by_issue(tmp_path: Path) -> None:
    mod = _load()
    _, v = _run(mod, tmp_path, {})
    assert v["metrics"]["coconut_removed_by_issue"] == {}
    db = tmp_path / "ref.db"
    with DatabaseManager(db) as m:
        ensure_coconut_removed_table(m.connection)
        m.connection.execute(
            "INSERT INTO coconut_removed (coconut_id, issue, reason) VALUES "
            "('a', 'ISSUE1', 'r'), ('b', 'ISSUE1', 'r'), ('b', 'ISSUE2', 'r')"
        )
        m.connection.commit()
    _, v = _run(mod, tmp_path, {})
    assert v["metrics"]["coconut_removed_by_issue"] == {"ISSUE1": 2, "ISSUE2": 1}
    assert v["metrics"]["coconut_removed_distinct_ids"] == 2
