"""CLI tests for ``ailsa database import-coconut`` and the provenance display."""

from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
from pathlib import Path

from click.testing import CliRunner

from ailsa.cli import cli
from ailsa.cli.database import PROVENANCE_KEYS
from ailsa.database.coconut_replace import CLEAN_COLUMNS, REMOVED_COLUMNS
from tests.test_database_coconut_replace import (
    clean_row,
    make_db,
    removed_row,
    write_tsv,
)

NEW_KEYS = (
    "coconut_release",
    "coconut_dump_url",
    "coconut_dump_sha256",
    "coconut_dump_bytes",
    "coconut_entries_approved",
    "coconut_entries_removed",
    "coconut_entries_removed_flagged",
    "coconut_entries_removed_damaged",
    "coconut_entries_in_db",
    "coconut_removal_list_sha256",
    "coconut_removal_snapshot_utc",
    "coconut_rdkit_version",
    "coconut_structure_source",
)


def _inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    clean = write_tsv(
        tmp_path / "clean.tsv.gz",
        CLEAN_COLUMNS,
        [clean_row("CNP9999001.1"), clean_row("CNP9999002", mol_id=2)],
    )
    removed = write_tsv(
        tmp_path / "removed.tsv.gz",
        REMOVED_COLUMNS,
        [
            removed_row("CNP9999010", "removed", "878", 10),
            removed_row("CNP9999011", "removed", "878", 11),
            removed_row("CNP9999012", "removed", "structure-check", 12),
            removed_row("CNP9999013", "checked and kept", "880", 13),
        ],
    )
    prov = tmp_path / "prov.json"
    prov.write_text(json.dumps(_prov_values(removed)))
    return clean, removed, prov


def _prov_values(removed: Path) -> dict[str, str]:
    """Provenance of the same run: removal checksum and clean size match the tables."""
    values = {k: f"value-{k}" for k in NEW_KEYS}
    values["coconut_removal_list_sha256"] = hashlib.sha256(removed.read_bytes()).hexdigest()
    values["coconut_entries_in_db"] = "2"
    return values


def _args(db: Path, clean: Path, removed: Path, prov: Path) -> list[str]:
    return [
        "database", "import-coconut", "--db", str(db), "--clean", str(clean),
        "--removed", str(removed), "--provenance", str(prov),
    ]


def test_cli_import_coconut_json(tmp_path: Path) -> None:
    db = make_db(tmp_path)
    clean, removed, prov = _inputs(tmp_path)
    result = CliRunner().invoke(cli, [*_args(db, clean, removed, prov), "--format", "json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["compounds_inserted"] == 2
    assert data["removed_rows_inserted"] == 3
    assert data["nmrshiftdb_shift_rows_before"] == data["nmrshiftdb_shift_rows_after"] == 4


def test_cli_import_coconut_text(tmp_path: Path) -> None:
    db = make_db(tmp_path)
    clean, removed, prov = _inputs(tmp_path)
    result = CliRunner().invoke(cli, _args(db, clean, removed, prov))
    assert result.exit_code == 0, result.output
    assert "Compounds inserted" in result.output
    assert "Removal rows inserted" in result.output


def test_cli_import_coconut_errors(tmp_path: Path) -> None:
    db = make_db(tmp_path)
    clean, removed, prov = _inputs(tmp_path)

    def count() -> int:
        conn = sqlite3.connect(db)
        try:
            return int(conn.execute("SELECT COUNT(*) FROM compounds").fetchone()[0])
        finally:
            conn.close()

    before = count()
    broken = tmp_path / "broken.tsv.gz"
    with gzip.open(broken, "wt", encoding="utf-8") as fh:
        fh.write("wrong\n")
    result = CliRunner().invoke(cli, _args(db, broken, removed, prov))
    assert result.exit_code != 0
    assert "header" in result.output

    listed = tmp_path / "list.json"
    listed.write_text("[1, 2]")
    result = CliRunner().invoke(cli, _args(db, clean, removed, listed))
    assert result.exit_code != 0
    assert "JSON object" in result.output

    other_run = tmp_path / "other.json"
    other_run.write_text(json.dumps({**_prov_values(removed), "coconut_entries_in_db": "3"}))
    result = CliRunner().invoke(cli, _args(db, clean, removed, other_run))
    assert result.exit_code != 0
    assert "different runs" in result.output
    assert count() == before


def test_info_shows_coconut_provenance(tmp_path: Path) -> None:
    db = make_db(tmp_path)
    clean, removed, prov = _inputs(tmp_path)
    assert CliRunner().invoke(cli, _args(db, clean, removed, prov)).exit_code == 0
    result = CliRunner().invoke(cli, ["database", "info", str(db)])
    assert result.exit_code == 0, result.output
    out = result.output
    values = _prov_values(removed)
    positions = [out.index(f"    {k}: {values[k]}") for k in PROVENANCE_KEYS if k in NEW_KEYS]
    assert positions == sorted(positions)
    assert len(positions) == len(NEW_KEYS)
    assert "COCONUT entries removed before import: 3" in out
    assert "issue 878: 2" in out
    assert "issue structure-check: 1" in out
