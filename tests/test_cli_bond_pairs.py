"""CLI tests for `ailsa database generate-bond-pairs` (synthetic data only)."""

import json
import sqlite3
from pathlib import Path

from click.testing import CliRunner

from ailsa.cli import cli
from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord


def _make_db(tmp_path: Path, smiles_formulas: list[tuple[str, str, int]]) -> Path:
    db_path = tmp_path / "bp.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        for i, (smiles, formula, nc) in enumerate(smiles_formulas):
            rec = CompoundRecord(
                name=f"synth-{i}", smiles=smiles, formula=formula, carbon_count=nc
            )
            rec.shifts = [ShiftRecord(shift_ppm=10.0)]
            db.insert_compound(rec)
        db.connection.execute(
            "UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'"
        )
        db.connection.commit()
    return db_path


HHB_SET = [("NO", "H3NO", 0), ("NN", "H4N2", 0), ("CO", "CH4O", 1), ("CCO", "C2H6O", 2)]


def _rows(db_path: Path) -> set[tuple]:
    conn = sqlite3.connect(db_path)
    try:
        return set(
            conn.execute(
                "SELECT formula_normalized, element1, element2, compound_count"
                " FROM bond_pair_stats"
            ).fetchall()
        )
    finally:
        conn.close()


def _scalar(db_path: Path, sql: str):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(sql).fetchone()[0]
    finally:
        conn.close()


def test_generate_fills_table_and_keeps_schema_version(tmp_path: Path) -> None:
    db = _make_db(tmp_path, HHB_SET)
    res = CliRunner().invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)])
    assert res.exit_code == 0, res.output
    rows = _rows(db)
    assert rows
    assert any(r[0] == "H4N2" and r[1] == r[2] == "N" for r in rows)
    assert not any(r[0] == "CH4O" for r in rows)
    version = _scalar(db, "SELECT value FROM schema_meta WHERE key='schema_version'")
    assert version == "7"


def test_second_run_needs_replace(tmp_path: Path) -> None:
    db = _make_db(tmp_path, HHB_SET)
    runner = CliRunner()
    assert runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)]).exit_code == 0
    before = _rows(db)
    res = runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)])
    assert res.exit_code == 1
    assert "--replace" in res.output
    assert _rows(db) == before
    res = runner.invoke(
        cli, ["database", "generate-bond-pairs", "--db", str(db), "--replace"]
    )
    assert res.exit_code == 0, res.output
    assert _rows(db) == before


def test_failed_rebuild_keeps_the_old_rows(tmp_path: Path, monkeypatch) -> None:  # noqa: ANN001
    from ailsa.prediction.bond_pair_generator import BondPairStatsGenerator

    db = _make_db(tmp_path, HHB_SET)
    runner = CliRunner()
    assert runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)]).exit_code == 0
    before = _rows(db)

    def broken_build(self, progress: bool = True):  # noqa: ANN001, ANN202
        raise RuntimeError("build died")

    monkeypatch.setattr(BondPairStatsGenerator, "build_records", broken_build)
    res = runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db), "--replace"])
    assert res.exit_code != 0
    assert _rows(db) == before


def test_insert_failing_part_way_rolls_back(tmp_path: Path, monkeypatch) -> None:  # noqa: ANN001
    db = _make_db(tmp_path, HHB_SET)
    runner = CliRunner()
    assert runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)]).exit_code == 0
    before = _rows(db)
    original = DatabaseManager.insert_bond_pair_stats_batch

    def half_then_fail(self, records, batch_size=10000, commit=True):  # noqa: ANN001, ANN202
        original(self, records[:1], batch_size=1, commit=commit)
        raise OSError("disk full")

    monkeypatch.setattr(DatabaseManager, "insert_bond_pair_stats_batch", half_then_fail)
    res = runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db), "--replace"])
    assert res.exit_code != 0
    assert _rows(db) == before


def test_zero_rows_refused(tmp_path: Path) -> None:
    db = _make_db(tmp_path, [("CC", "C2H6", 2), ("CCO", "C2H6O", 2)])
    res = CliRunner().invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)])
    assert res.exit_code == 1
    assert "no bond pairs" in res.output.lower()


def test_dropped_table_is_recreated(tmp_path: Path) -> None:
    db = _make_db(tmp_path, HHB_SET)
    conn = sqlite3.connect(db)
    conn.execute("DROP TABLE bond_pair_stats")
    conn.commit()
    conn.close()
    res = CliRunner().invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)])
    assert res.exit_code == 0, res.output
    assert _rows(db)
    assert (
        _scalar(
            db,
            "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_bond_pair_formula'",
        )
        == 1
    )


def test_help_lists_command() -> None:
    res = CliRunner().invoke(cli, ["database", "--help"])
    assert res.exit_code == 0
    assert "generate-bond-pairs" in res.output


def test_json_output(tmp_path: Path) -> None:
    db = _make_db(tmp_path, HHB_SET)
    res = CliRunner().invoke(
        cli, ["database", "generate-bond-pairs", "--db", str(db), "--format", "json"]
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["rows"] == 2
    assert data["schema_version"] == 7


def test_detect_hhb_end_to_end(tmp_path: Path) -> None:
    db = _make_db(tmp_path, HHB_SET)
    runner = CliRunner()
    assert runner.invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)]).exit_code == 0
    res = runner.invoke(
        cli, ["detect", "hhb", "H4N2", "--db", str(db), "--format", "json"]
    )
    assert res.exit_code == 0, res.output
    start = res.output.index("{")
    data = json.loads(res.output[start : res.output.rindex("}") + 1])
    assert data["has_data"] is True
    assert any(
        p["element1"] == "N" and p["element2"] == "N" for p in data["allowed_pairs"]
    )
