"""Tests for the shiftpred shift import into a DB copy (synthetic data only)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from click.testing import CliRunner

from ailsa.cli import cli
from ailsa.database import DatabaseManager
from ailsa.database.finder import DatabaseFinder
from ailsa.database.importer import DatabaseImporter
from ailsa.database.models import CompoundRecord, ShiftRecord
from ailsa.database.schema import migrate_shifts_add_shiftpred_columns
from ailsa.database.shiftpred_import import (
    ShiftImportError,
    read_derived_sdf,
    replace_coconut_shifts,
)

PROV = {
    "shifts_source": "shiftpred",
    "shiftpred_version": "1.2.0",
    "shiftpred_tier": "accurate",
    "shiftpred_solvent": "unknown",
    "coconut_shiftpred_skipped": "1",
}


def _molblock(title: str, elements: list[str]) -> str:
    n = len(elements)
    lines = [title, "  test", "", f"{n:3d}{n - 1:3d}  0  0  0  0  0  0  0  0999 V2000"]
    for k, el in enumerate(elements):
        lines.append(f"    {k:.4f}    0.0000    0.0000 {el:<3} 0  0  0  0  0  0  0  0  0  0  0  0")
    for k in range(n - 1):
        lines.append(f"{k + 1:3d}{k + 2:3d}  1  0")
    lines.append("M  END")
    return "\n".join(lines) + "\n"


def _sdf_record(
    name: str,
    elements: list[str],
    atoms: list[int],
    shifts: list[str],
    status: list[str],
    support: list[str],
    hc: list[str],
    sigma: list[str] | None = None,
) -> str:
    sigma = sigma or ["1.00"] * len(atoms)
    props = {
        "COCONUT_ID": name,
        "NMREDATA_VERSION": "1.1\\",
        "SHIFTPRED_ATOMS": ";".join(str(a) for a in atoms),
        "SHIFTPRED_SHIFTS": ";".join(shifts),
        "SHIFTPRED_SIGMA": ";".join(sigma),
        "SHIFTPRED_STATUS": ";".join(status),
        "SHIFTPRED_SUPPORT": ";".join(support),
        "CARBON_H_COUNT": ";".join(hc),
    }
    out = _molblock(name, elements)
    for k, v in props.items():
        out += f"> <{k}>\n{v}\n\n"
    return out + "$$$$\n"


@pytest.fixture
def derived(tmp_path: Path) -> Path:
    path = tmp_path / "derived.sdf"
    path.write_text(
        _sdf_record("TEST0001", ["C", "C", "O"], [1, 2], ["18.40", "58.00"],
                    ["ok", "low support"], ["3", "1"], ["3", "2"])
        + _sdf_record("TEST0001.1", ["C", "C", "O"], [1, 2], ["18.50", "58.10"],
                      ["ok", "ok"], ["3", "4"], ["3", "2"])
        + _sdf_record("TEST9999", ["C", "O"], [1], ["70.00"], ["ok"], ["2"], ["0"])
    )
    return path


def _make_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "copy.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        for name, source in [
            ("TEST0001", "coconut"),
            ("TEST0001.1", "coconut"),
            ("TEST0002", "coconut"),
            ("NMR0001", "nmrshiftdb"),
        ]:
            rec = CompoundRecord(name=name, smiles="CCO", formula="C2H6O",
                                 carbon_count=2, source=source)
            rec.shifts = [ShiftRecord(shift_ppm=99.0, atom_index=0, hydrogen_count=1),
                          ShiftRecord(shift_ppm=11.0, atom_index=1, hydrogen_count=2)]
            db.insert_compound(rec)
        conn = db.connection
        conn.execute("UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'")
        conn.executemany(
            "INSERT INTO bond_pair_stats VALUES (?, ?, ?, ?, ?, ?)",
            [("C2H6O", "C", "O", 1, 2, 0.5), ("C2H6O", "C", "N", 1, 2, 0.5)],
        )
        conn.commit()
    return db_path


def _q(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(db)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


NMR_SQL = (
    "SELECT s.atom_index, s.shift_ppm, s.hydrogen_count FROM shifts s JOIN compounds c "
    "ON c.id = s.compound_id WHERE c.name = 'NMR0001' ORDER BY s.id"
)


def test_import_replaces_coconut_shifts_only(tmp_path: Path, derived: Path) -> None:
    db = _make_db(tmp_path)
    nmr_before = _q(db, NMR_SQL)
    report = replace_coconut_shifts(db, derived, PROV, max_unmatched=1)

    assert report.records_read == 3
    assert report.records_unmatched == 1
    assert report.compounds_without_shifts == 1
    assert report.rows_inserted == 4
    assert report.rows_by_status == {"ok": 3, "low support": 1}

    rows = _q(
        db,
        "SELECT c.name, s.atom_index, s.shift_ppm, s.hydrogen_count, s.sigma, s.status,"
        " s.support FROM shifts s JOIN compounds c ON c.id = s.compound_id"
        " WHERE c.source = 'coconut' ORDER BY c.name, s.atom_index",
    )
    assert rows == [
        ("TEST0001", 1, 18.40, 3, 1.0, "ok", 3),
        ("TEST0001", 2, 58.00, 2, 1.0, "low support", 1),
        ("TEST0001.1", 1, 18.50, 3, 1.0, "ok", 3),
        ("TEST0001.1", 2, 58.10, 2, 1.0, "ok", 4),
    ]
    assert not [r for r in rows if r[0] == "TEST0002"]
    assert _q(db, NMR_SQL) == nmr_before
    assert _q(db, "SELECT COUNT(*) FROM bond_pair_stats") == [(2,)]
    assert _q(db, "SELECT value FROM schema_meta WHERE key='schema_version'") == [("7",)]


def test_provenance_written_verbatim(tmp_path: Path, derived: Path) -> None:
    db = _make_db(tmp_path)
    replace_coconut_shifts(db, derived, PROV, max_unmatched=1)
    meta = dict(_q(db, "SELECT key, value FROM schema_meta"))
    for key, value in PROV.items():
        assert meta[key] == value


def test_migration_idempotent_and_new_tables_have_columns(tmp_path: Path) -> None:
    db = _make_db(tmp_path)  # created from CREATE_SHIFTS_TABLE
    cols = {r[1] for r in _q(db, "PRAGMA table_info(shifts)")}
    assert {"sigma", "status", "support"} <= cols

    old = tmp_path / "old.db"
    conn = sqlite3.connect(old)
    conn.execute(
        "CREATE TABLE shifts (id INTEGER PRIMARY KEY, compound_id INTEGER NOT NULL,"
        " atom_index INTEGER, shift_ppm REAL NOT NULL, hydrogen_count INTEGER)"
    )
    assert migrate_shifts_add_shiftpred_columns(conn) == ["sigma", "status", "support"]
    assert migrate_shifts_add_shiftpred_columns(conn) == []
    conn.close()


def test_non_carbon_atom_rolls_back(tmp_path: Path) -> None:
    db = _make_db(tmp_path)
    bad = tmp_path / "bad.sdf"
    bad.write_text(
        _sdf_record("TEST0001", ["C", "C", "O"], [1], ["18.40"], ["ok"], ["3"], ["3"])
        + _sdf_record("TEST0001.1", ["C", "C", "O"], [3], ["18.50"], ["ok"], ["3"], ["0"])
    )
    before = _q(db, "SELECT compound_id, atom_index, shift_ppm FROM shifts ORDER BY id")
    with pytest.raises(ShiftImportError, match="not carbon"):
        replace_coconut_shifts(db, bad, PROV)
    after = _q(db, "SELECT compound_id, atom_index, shift_ppm FROM shifts ORDER BY id")
    assert after == before
    assert not dict(_q(db, "SELECT key, value FROM schema_meta")).get("shifts_source")


def test_misaligned_lists_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.sdf"
    bad.write_text(
        _sdf_record("TEST0001", ["C", "C", "O"], [1, 2], ["18.40"], ["ok", "ok"],
                    ["3", "1"], ["3", "2"])
    )
    with pytest.raises(ShiftImportError, match="TEST0001"):
        list(read_derived_sdf(bad))


def test_refuses_live_database(tmp_path: Path, derived: Path, monkeypatch) -> None:
    db = _make_db(tmp_path)
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: db))
    with pytest.raises(ShiftImportError, match="copy"):
        replace_coconut_shifts(db, derived, PROV)
    res = CliRunner().invoke(
        cli,
        ["database", "import-shiftpred", "--db", str(db), "--sdf", str(derived),
         "--provenance", str(db)],
    )
    assert res.exit_code != 0


def test_wrapped_cnmr_field_not_lost() -> None:
    importer = DatabaseImporter.__new__(DatabaseImporter)
    field = "17:3\n2|171.75;33:62\n|40.00;49:83|\n63.02;65:101|127.8\n0"
    got = importer._parse_coconut_spectrum(field, {})
    assert [(s.atom_index, s.shift_ppm) for s in got] == [
        (32, 171.75),
        (62, 40.00),
        (83, 63.02),
        (101, 127.80),
    ]


def test_cli_import_and_info(tmp_path: Path, derived: Path, monkeypatch) -> None:
    db = _make_db(tmp_path)
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: None))
    prov = tmp_path / "provenance.json"
    prov.write_text(json.dumps(PROV))
    res = CliRunner().invoke(
        cli,
        ["database", "import-shiftpred", "--db", str(db), "--sdf", str(derived),
         "--provenance", str(prov), "--max-unmatched", "1", "--format", "json"],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["rows_inserted"] == 4

    info = CliRunner().invoke(cli, ["database", "info", str(db)])
    assert info.exit_code == 0, info.output
    assert "shifts_source: shiftpred" in info.output
    assert "shiftpred_tier: accurate" in info.output


# ---------------------------------------------------------------- coverage guards (review WR-06)

COCONUT_SQL = (
    "SELECT c.name, s.atom_index, s.shift_ppm FROM shifts s JOIN compounds c "
    "ON c.id = s.compound_id WHERE c.source = 'coconut' ORDER BY s.id"
)


def _full(tmp_path: Path, extra: str = "") -> Path:
    """Derived SDF covering TEST0001 and TEST0001.1 (TEST0002 counted as skipped)."""
    path = tmp_path / "full.sdf"
    path.write_text(
        _sdf_record("TEST0001", ["C", "C", "O"], [1, 2], ["18.40", "58.00"],
                    ["ok", "ok"], ["3", "1"], ["3", "2"])
        + _sdf_record("TEST0001.1", ["C", "C", "O"], [1, 2], ["18.50", "58.10"],
                      ["ok", "ok"], ["3", "4"], ["3", "2"])
        + extra
    )
    return path


def test_covering_sdf_imports_without_options(tmp_path: Path) -> None:
    db = _make_db(tmp_path)
    report = replace_coconut_shifts(db, _full(tmp_path), PROV)
    assert report.records_unmatched == 0 and report.compounds_without_shifts == 1


def test_duplicate_record_rolls_back(tmp_path: Path) -> None:
    db = _make_db(tmp_path)
    dup = _sdf_record("TEST0001", ["C", "C", "O"], [1], ["18.40"], ["ok"], ["3"], ["3"])
    before = _q(db, COCONUT_SQL)
    with pytest.raises(ShiftImportError, match="more than once"):
        replace_coconut_shifts(db, _full(tmp_path, dup), PROV)
    assert _q(db, COCONUT_SQL) == before
    assert not dict(_q(db, "SELECT key, value FROM schema_meta")).get("shifts_source")


def test_unmatched_records_need_explicit_allowance(tmp_path: Path, derived: Path) -> None:
    db = _make_db(tmp_path)
    before = _q(db, COCONUT_SQL)
    with pytest.raises(ShiftImportError, match="--max-unmatched"):
        replace_coconut_shifts(db, derived, PROV)  # TEST9999 has no compound
    assert _q(db, COCONUT_SQL) == before


def test_sdf_not_covering_the_database_rolls_back(tmp_path: Path) -> None:
    db = _make_db(tmp_path)
    before = _q(db, COCONUT_SQL)
    with pytest.raises(ShiftImportError, match="does not cover"):
        replace_coconut_shifts(db, _full(tmp_path), {**PROV, "coconut_shiftpred_skipped": "0"})
    assert _q(db, COCONUT_SQL) == before


def test_partial_provenance_refused_unless_allowed(tmp_path: Path, monkeypatch) -> None:
    db = _make_db(tmp_path)
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: None))
    partial = {**PROV, "partial": "true", "coconut_shiftpred_skipped": "0"}
    before = _q(db, COCONUT_SQL)
    with pytest.raises(ShiftImportError, match="partial"):
        replace_coconut_shifts(db, _full(tmp_path), partial)
    assert _q(db, COCONUT_SQL) == before
    prov = tmp_path / "partial.json"
    prov.write_text(json.dumps(partial))
    args = ["database", "import-shiftpred", "--db", str(db), "--sdf", str(_full(tmp_path)),
            "--provenance", str(prov)]
    assert CliRunner().invoke(cli, args).exit_code != 0
    res = CliRunner().invoke(cli, args + ["--allow-partial"])
    assert res.exit_code == 0, res.output
    assert dict(_q(db, "SELECT key, value FROM schema_meta"))["partial"] == "true"


# ---------------------------------------------------------------- live-DB guards (review WR-07)


def test_live_database_refused_through_another_name(tmp_path: Path, monkeypatch) -> None:
    import os

    live = _make_db(tmp_path)
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: live))
    alias = tmp_path / "alias.db"
    os.symlink(live, alias)
    with pytest.raises(ShiftImportError, match="live reference database"):
        replace_coconut_shifts(alias, _full(tmp_path), PROV)


def test_hard_linked_copy_refused(tmp_path: Path, monkeypatch) -> None:
    import os

    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: None))
    baseline = _make_db(tmp_path)
    linked = tmp_path / "linked.db"
    os.link(baseline, linked)
    before = _q(baseline, COCONUT_SQL)
    with pytest.raises(ShiftImportError, match="hard links"):
        replace_coconut_shifts(linked, _full(tmp_path), PROV)
    assert _q(baseline, COCONUT_SQL) == before
