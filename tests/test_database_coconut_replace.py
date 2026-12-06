"""Tests for the COCONUT compound replacement of a DB copy (synthetic data only)."""

from __future__ import annotations

import gzip
import sqlite3
from pathlib import Path

import pytest

from ailsa.database import DatabaseManager
from ailsa.database.coconut_replace import (
    CLEAN_COLUMNS,
    REMOVED_COLUMNS,
    CoconutReplaceError,
    read_removed_table,
    replace_coconut_compounds,
)
from ailsa.database.finder import DatabaseFinder
from ailsa.database.models import CompoundRecord, ShiftRecord

PROV = {
    "coconut_release": "synthetic-test",
    "coconut_entries_approved": "4",
    "coconut_entries_removed": "2",
    "coconut_structure_source": "synthetic",
}


def clean_row(
    ident: str,
    smiles: str = "CCO",
    key: str = "LFQSCWFLJHTTHZ-UHFFFAOYSA-N",
    formula: str = "C2H6O",
    carbons: int = 2,
    mol_id: int = 1,
) -> dict[str, str]:
    return {
        "identifier": ident,
        "molecule_id": str(mol_id),
        "dump_smiles": smiles,
        "canonical_smiles": smiles,
        "inchi_key": key,
        "inchi_key_block1": key[:14],
        "formula": formula,
        "carbon_count": str(carbons),
        "heavy_atoms": "3",
        "over_120_heavy_atoms": "0",
    }


def removed_row(
    cid: str, disposition: str = "removed", issue: str = "878", mol_id: int = 50
) -> dict[str, str]:
    return {
        "coconut_id": cid,
        "molecule_id": str(mol_id),
        "inchi_key": "XXXXXXXXXXXXXX-UHFFFAOYSA-N",
        "inchi_key_block1": "XXXXXXXXXXXXXX",
        "issue": issue,
        "reason": f"reason for {cid}",
        "source_list": "list-a",
        "via_constitution": "0",
        "disposition": disposition,
    }


def write_tsv(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> Path:
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        fh.write("\t".join(columns) + "\n")
        for r in rows:
            fh.write("\t".join(r[c] for c in columns) + "\n")
    return path


def make_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "copy.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        for name, source in [
            ("OLD0001", "coconut"),
            ("OLD0002", "coconut"),
            ("OLD0003", "coconut"),
            ("NMR0001", "nmrshiftdb"),
            ("NMR0002", "nmrshiftdb"),
        ]:
            rec = CompoundRecord(
                name=name, smiles="CCO", formula="C2H6O", carbon_count=2, source=source
            )
            rec.shifts = [
                ShiftRecord(shift_ppm=99.0, atom_index=0, hydrogen_count=1),
                ShiftRecord(shift_ppm=11.0, atom_index=1, hydrogen_count=2),
            ]
            db.insert_compound(rec)
        conn = db.connection
        conn.execute("UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'")
        conn.execute("PRAGMA user_version = 7")
        conn.executemany(
            "INSERT INTO bond_pair_stats VALUES (?, ?, ?, ?, ?, ?)",
            [("C2H6O", "C", "O", 1, 2, 0.5), ("C2H6O", "C", "N", 1, 2, 0.5)],
        )
        conn.execute(
            "INSERT INTO hose_stats (hose_code, radius, mean, std, count) "
            "VALUES ('C-4;C(//)', 1, 10.0, 1.0, 3)"
        )
        conn.commit()
    return db_path


def q(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(db)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


NMR_COMPOUNDS = (
    "SELECT id, name, smiles, formula, source FROM compounds "
    "WHERE source != 'coconut' ORDER BY id"
)
NMR_SHIFTS = (
    "SELECT s.id, s.compound_id, s.atom_index, s.shift_ppm FROM shifts s JOIN compounds c "
    "ON c.id = s.compound_id WHERE c.source != 'coconut' ORDER BY s.id"
)


@pytest.fixture
def tables(tmp_path: Path) -> tuple[Path, Path]:
    clean = write_tsv(
        tmp_path / "clean.tsv.gz",
        CLEAN_COLUMNS,
        [
            clean_row("CNP9999001.1", "CCO", mol_id=1),
            clean_row("CNP9999002", "CC(N)C(=O)O", "QNAYBMKLOCPYGJ-REOHCLBHSA-N", "C3H7NO2", 3, 2),
            clean_row("CNP9999003.2", "CCN", "QUSNBJAOOMFDIB-UHFFFAOYSA-N", "C2H7N", 2, 3),
            clean_row("CNP9999004", "C[NH3+]", "BAVYZALUXZFZLV-UHFFFAOYSA-O", "CH6N+", 1, 4),
        ],
    )
    removed = write_tsv(
        tmp_path / "removed.tsv.gz",
        REMOVED_COLUMNS,
        [
            removed_row("CNP9999010", "removed", "878", 10),
            removed_row("CNP9999011.1", "removed", "880", 11),
            removed_row("CNP9999012", "checked and kept", "881-tier1", 12),
            removed_row("CNP9999013", "not in dump", "428", 13),
        ],
    )
    return clean, removed


def test_replace_swaps_coconut_only(tmp_path: Path, tables: tuple[Path, Path]) -> None:
    db = make_db(tmp_path)
    nmr_c, nmr_s = q(db, NMR_COMPOUNDS), q(db, NMR_SHIFTS)
    report = replace_coconut_compounds(db, tables[0], tables[1], PROV)

    assert report.coconut_compounds_deleted == 3
    assert report.coconut_shift_rows_deleted == 6
    assert report.hose_rows_deleted == 1
    assert report.bond_pair_rows_deleted == 2
    assert report.compounds_inserted == 4
    rows = q(
        db,
        "SELECT name, smiles, formula, formula_normalized, inchi, inchi_key, carbon_count, "
        "source FROM compounds WHERE source = 'coconut' ORDER BY name",
    )
    assert [r[0] for r in rows] == [
        "CNP9999001.1",
        "CNP9999002",
        "CNP9999003.2",
        "CNP9999004",
    ]
    first = rows[0]
    assert first == (
        "CNP9999001.1", "CCO", "C2H6O", "C2H6O", "", "LFQSCWFLJHTTHZ-UHFFFAOYSA-N", 2, "coconut"
    )
    assert q(db, "SELECT COUNT(*) FROM shifts s JOIN compounds c ON c.id = s.compound_id "
                 "WHERE c.source = 'coconut'") == [(0,)]
    assert q(db, "SELECT COUNT(*) FROM hose_stats") == [(0,)]
    assert q(db, "SELECT COUNT(*) FROM bond_pair_stats") == [(0,)]
    assert q(db, NMR_COMPOUNDS) == nmr_c
    assert q(db, NMR_SHIFTS) == nmr_s
    assert q(db, "SELECT value FROM schema_meta WHERE key='schema_version'") == [("7",)]
    assert q(db, "PRAGMA user_version") == [(7,)]


def test_replace_fills_removed_table(tmp_path: Path, tables: tuple[Path, Path]) -> None:
    db = make_db(tmp_path)
    report = replace_coconut_compounds(db, tables[0], tables[1], PROV)
    assert report.removed_rows_inserted == 2
    rows = q(
        db,
        "SELECT coconut_id, issue, via_constitution FROM coconut_removed ORDER BY coconut_id",
    )
    assert rows == [("CNP9999010", "878", 0), ("CNP9999011.1", "880", 0)]


def test_replace_refuses_inputs_of_different_runs(
    tmp_path: Path, tables: tuple[Path, Path]
) -> None:
    import hashlib

    db = make_db(tmp_path)
    clean, removed = tables
    before = q(db, "SELECT COUNT(*) FROM compounds")
    real = hashlib.sha256(removed.read_bytes()).hexdigest()
    with pytest.raises(CoconutReplaceError, match="coconut_removal_list_sha256"):
        replace_coconut_compounds(db, clean, removed,
                                  {**PROV, "coconut_removal_list_sha256": "0" * 64})
    with pytest.raises(CoconutReplaceError, match="clean table has 4 entries"):
        replace_coconut_compounds(db, clean, removed, {**PROV, "coconut_entries_in_db": "5"})
    overlap = write_tsv(tmp_path / "o.tsv.gz", REMOVED_COLUMNS,
                        [removed_row("CNP9999003.2", "removed")])
    with pytest.raises(CoconutReplaceError, match="both clean and removed"):
        replace_coconut_compounds(db, clean, overlap, PROV)
    assert q(db, "SELECT COUNT(*) FROM compounds") == before
    # matching provenance passes
    replace_coconut_compounds(
        db, clean, removed,
        {**PROV, "coconut_removal_list_sha256": real, "coconut_entries_in_db": "4"},
    )


def test_read_removed_table_dispositions(tmp_path: Path) -> None:
    sibling = removed_row("CNP9999020.1", "removed by constitution, conflicts with list criterion")
    sibling["reason"] = "constitution sibling of an entry flagged for: x; not itself on the list"
    path = write_tsv(
        tmp_path / "r.tsv.gz",
        REMOVED_COLUMNS,
        [
            removed_row("CNP9999010", "removed"),
            sibling,
            removed_row("CNP9999021.1",
                        "kept: own natural-origin evidence (sibling of a flagged entry)"),
            removed_row("CNP9999022.1", "checked and kept, removed by another list"),
            removed_row("CNP9999023.1", "revoked in dump"),
        ],
    )
    assert [r[0] for r in read_removed_table(path)] == ["CNP9999010", "CNP9999020.1"]
    unknown = write_tsv(tmp_path / "u.tsv.gz", REMOVED_COLUMNS,
                        [removed_row("CNP9999024.1", "maybe removed")])
    with pytest.raises(CoconutReplaceError, match="unknown disposition"):
        read_removed_table(unknown)


def test_replace_writes_provenance(tmp_path: Path, tables: tuple[Path, Path]) -> None:
    db = make_db(tmp_path)
    report = replace_coconut_compounds(db, tables[0], tables[1], PROV)
    meta = dict(q(db, "SELECT key, value FROM schema_meta"))
    for key, value in PROV.items():
        assert meta[key] == value
        assert key in report.provenance_keys_written


def test_replace_rejects_duplicate_name_before_the_transaction(
    tmp_path: Path, tables: tuple[Path, Path]
) -> None:
    """Validation (read_clean_table) refuses the duplicate before BEGIN; the rollback itself is
    covered by test_replace_rolls_back_on_database_error."""
    db = make_db(tmp_path)
    dup = write_tsv(
        tmp_path / "dup.tsv.gz",
        CLEAN_COLUMNS,
        [clean_row("CNP9999001.1"), clean_row("CNP9999001.1", mol_id=2)],
    )
    before = (
        q(db, "SELECT COUNT(*) FROM compounds"),
        q(db, "SELECT COUNT(*) FROM shifts"),
        q(db, "SELECT key, value FROM schema_meta ORDER BY key"),
        q(db, "SELECT COUNT(*) FROM bond_pair_stats"),
    )
    with pytest.raises(CoconutReplaceError):
        replace_coconut_compounds(db, dup, tables[1], PROV)
    after = (
        q(db, "SELECT COUNT(*) FROM compounds"),
        q(db, "SELECT COUNT(*) FROM shifts"),
        q(db, "SELECT key, value FROM schema_meta ORDER BY key"),
        q(db, "SELECT COUNT(*) FROM bond_pair_stats"),
    )
    assert before == after


def test_replace_rolls_back_on_database_error(tmp_path: Path, tables: tuple[Path, Path]) -> None:
    """A failure inside the transaction (a trigger aborts the second insert) rolls back."""
    db = make_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TRIGGER boom BEFORE INSERT ON compounds WHEN NEW.name = 'CNP9999002' "
        "BEGIN SELECT RAISE(ABORT, 'boom'); END"
    )
    conn.execute("INSERT INTO schema_meta VALUES ('shiftpred_version', '1.2.0')")
    conn.commit()
    conn.close()
    before = q(db, "SELECT COUNT(*) FROM compounds")
    meta_before = q(db, "SELECT key, value FROM schema_meta ORDER BY key")
    with pytest.raises(sqlite3.Error):
        replace_coconut_compounds(db, tables[0], tables[1], PROV)
    assert q(db, "SELECT COUNT(*) FROM compounds") == before
    assert q(db, "SELECT COUNT(*) FROM bond_pair_stats") == [(2,)]
    assert q(db, "SELECT COUNT(*) FROM hose_stats") == [(1,)]
    assert q(db, "SELECT key, value FROM schema_meta ORDER BY key") == meta_before
    # the coconut_removed DDL ran inside the transaction: no table is left behind
    assert q(db, "SELECT name FROM sqlite_master WHERE name = 'coconut_removed'") == []


def test_replace_clears_stale_provenance_and_marks_the_rebuild(
    tmp_path: Path, tables: tuple[Path, Path]
) -> None:
    from click.testing import CliRunner

    from ailsa.cli import cli
    from ailsa.database.shiftpred_import import replace_coconut_shifts

    db = make_db(tmp_path)
    conn = sqlite3.connect(db)
    conn.executemany("INSERT INTO schema_meta VALUES (?, ?)", [
        ("shifts_source", "shiftpred"), ("shiftpred_version", "1.2.0"),
        ("shifts_built_utc", "x"), ("coconut_shiftpred_skipped", "3"),
        ("hose_stats_variant", "all"), ("hose_stats_source", "shiftpred"),
        ("shiftpredictor", "unrelated"), ("other_key", "kept"),
    ])
    # one NMRShiftDB compound with an O-N bond, so generate-bond-pairs has something to count
    cur = conn.execute("INSERT INTO compounds (name, smiles, formula, formula_normalized, "
                       "carbon_count, source) VALUES ('NMR0003', 'CON', 'CH5NO', 'CH5NO', 1, "
                       "'nmrshiftdb')")
    conn.execute("INSERT INTO shifts (compound_id, atom_index, shift_ppm) VALUES (?, 0, 62.0)",
                 (cur.lastrowid,))
    conn.commit()
    conn.close()
    report = replace_coconut_compounds(db, tables[0], tables[1], PROV)
    assert report.stale_meta_keys_deleted == [
        "coconut_shiftpred_skipped", "hose_stats_source", "hose_stats_variant",
        "shiftpred_version", "shifts_built_utc", "shifts_source"]
    meta = dict(q(db, "SELECT key, value FROM schema_meta"))
    assert meta["other_key"] == "kept"
    assert "shiftpredictor" in meta  # LIKE 'shiftpred_%' does not match without the underscore
    assert meta["coconut_rebuild_pending"] == "shifts hose_stats bond_pair_stats"
    info = CliRunner().invoke(cli, ["database", "info", str(db)])
    assert "INCOMPLETE BUILD" in info.output

    (tmp_path / "empty.sdf").write_text("")
    replace_coconut_shifts(db, tmp_path / "empty.sdf",
                           {"shifts_source": "shiftpred", "coconut_shiftpred_skipped": "4"})
    pending = q(db, "SELECT value FROM schema_meta WHERE key = 'coconut_rebuild_pending'")
    assert pending == [("hose_stats bond_pair_stats",)]
    result = CliRunner().invoke(cli, ["database", "generate-bond-pairs", "--db", str(db)])
    assert result.exit_code == 0, result.output
    pending = q(db, "SELECT value FROM schema_meta WHERE key = 'coconut_rebuild_pending'")
    assert pending == [("hose_stats",)]


@pytest.mark.parametrize("which", ["clean", "removed"])
def test_replace_rejects_bad_header(
    tmp_path: Path, tables: tuple[Path, Path], which: str
) -> None:
    db = make_db(tmp_path)
    broken = tmp_path / "broken.tsv.gz"
    with gzip.open(broken, "wt", encoding="utf-8") as fh:
        fh.write("wrong\theader\n")
    clean, removed = (broken, tables[1]) if which == "clean" else (tables[0], broken)
    before = q(db, "SELECT COUNT(*) FROM compounds")
    with pytest.raises(CoconutReplaceError):
        replace_coconut_compounds(db, clean, removed, PROV)
    assert q(db, "SELECT COUNT(*) FROM compounds") == before
    assert q(db, "SELECT COUNT(*) FROM bond_pair_stats") == [(2,)]


def test_replace_refuses_live_db(
    tmp_path: Path, tables: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    db = make_db(tmp_path)
    monkeypatch.setattr(DatabaseFinder, "find_derep_database", staticmethod(lambda: db))
    with pytest.raises(CoconutReplaceError, match="live reference database"):
        replace_coconut_compounds(db, tables[0], tables[1], PROV)
    assert q(db, "SELECT COUNT(*) FROM bond_pair_stats") == [(2,)]


def test_replace_rejects_missing_db(tmp_path: Path, tables: tuple[Path, Path]) -> None:
    with pytest.raises(CoconutReplaceError, match="not found"):
        replace_coconut_compounds(tmp_path / "nope.db", tables[0], tables[1], PROV)


def test_stored_smiles_follows_the_shift_atom_order(tmp_path: Path) -> None:
    """compounds.smiles is the dump SMILES, so 1-based atom_index points at its carbons (WR-01)."""
    chem = pytest.importorskip("rdkit.Chem")
    from ailsa.database.shiftpred_import import replace_coconut_shifts

    db = make_db(tmp_path)
    dump = {"CNP9999031.1": "OCC(=O)N", "CNP9999032.1": "c1ccccc1O"}  # not canonical
    rows, sdf = [], ""
    for n, (ident, smi) in enumerate(dump.items(), start=1):
        mol = chem.MolFromSmiles(smi)
        canonical = chem.MolToSmiles(mol)
        assert canonical != smi
        carbons = [a.GetIdx() + 1 for a in mol.GetAtoms() if a.GetSymbol() == "C"]
        row = clean_row(ident, smi, chem.MolToInchiKey(mol), "CxHy", len(carbons), n)
        row["canonical_smiles"] = canonical
        rows.append(row)
        block = chem.MolToMolBlock(mol).split("\n")
        block[0] = ident
        props = {
            "COCONUT_ID": ident,
            "SHIFTPRED_ATOMS": ";".join(str(a) for a in carbons),
            "SHIFTPRED_SHIFTS": ";".join("50.00" for _ in carbons),
            "SHIFTPRED_SIGMA": ";".join("1.00" for _ in carbons),
            "SHIFTPRED_STATUS": ";".join("ok" for _ in carbons),
            "SHIFTPRED_SUPPORT": ";".join("3" for _ in carbons),
            "CARBON_H_COUNT": ";".join("1" for _ in carbons),
        }
        sdf += "\n".join(block) + "".join(f"> <{k}>\n{v}\n\n" for k, v in props.items())
        sdf += "$$$$\n"
    clean = write_tsv(tmp_path / "c.tsv.gz", CLEAN_COLUMNS, rows)
    removed = write_tsv(tmp_path / "r.tsv.gz", REMOVED_COLUMNS, [])
    replace_coconut_compounds(db, clean, removed, PROV)
    (tmp_path / "derived.sdf").write_text(sdf)
    replace_coconut_shifts(db, tmp_path / "derived.sdf",
                           {"shifts_source": "shiftpred", "coconut_shiftpred_skipped": "0"})

    got = q(db, "SELECT c.name, c.smiles, s.atom_index FROM shifts s JOIN compounds c "
                "ON c.id = s.compound_id WHERE c.source = 'coconut' ORDER BY s.id")
    assert {name for name, _s, _a in got} == set(dump)
    for name, smiles, atom in got:
        assert smiles == dump[name]
        assert chem.MolFromSmiles(smiles).GetAtomWithIdx(atom - 1).GetSymbol() == "C"
    # read against the canonical SMILES the same numbers would hit a heteroatom
    canon = chem.MolFromSmiles(chem.MolToSmiles(chem.MolFromSmiles(dump["CNP9999031.1"])))
    hits = {canon.GetAtomWithIdx(a - 1).GetSymbol() for n, _s, a in got if n == "CNP9999031.1"}
    assert hits != {"C"}


def test_charged_formula_kept(tmp_path: Path) -> None:
    db = make_db(tmp_path)
    clean = write_tsv(
        tmp_path / "c.tsv.gz",
        CLEAN_COLUMNS,
        [clean_row("CNP9999099", "C[N+](C)(C)C", "QEVHRUUCFGRFIF-UHFFFAOYSA-N", "C4H12N+", 4)],
    )
    removed = write_tsv(tmp_path / "r.tsv.gz", REMOVED_COLUMNS, [])
    replace_coconut_compounds(db, clean, removed, PROV)
    assert q(db, "SELECT formula, formula_normalized FROM compounds WHERE name = 'CNP9999099'") == [
        ("C4H12N+", "C4H12N+")
    ]
