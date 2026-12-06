"""Identity lookup path 1 with filled COCONUT InChIKeys (synthetic DBs only)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from rdkit import Chem

from ailsa.database import DatabaseManager
from ailsa.identity import derive_identity

L_ALANINE = "C[C@H](N)C(=O)O"
D_ALANINE = "C[C@@H](N)C(=O)O"
ETHANOL = "CCO"


def _key(smiles: str) -> str:
    return str(Chem.MolToInchiKey(Chem.MolFromSmiles(smiles)))  # type: ignore[no-untyped-call]


def _canon(smiles: str) -> str:
    return str(Chem.MolToSmiles(Chem.MolFromSmiles(smiles)))


def _db(tmp_path: Path, rows: list[tuple[str, str, str, str]]) -> Path:
    """rows: (name, smiles, inchi_key, source), inserted in this order."""
    path = tmp_path / "id.db"
    with DatabaseManager(path) as db:
        db.create_tables()
        conn = db.connection
        for name, smiles, key, source in rows:
            conn.execute(
                "INSERT INTO compounds (name, smiles, formula, formula_normalized, inchi_key,"
                " carbon_count, source) VALUES (?, ?, 'C3H7NO2', 'C3H7NO2', ?, 3, ?)",
                (name, smiles, key, source),
            )
        conn.commit()
    return path


def test_inchikey_reaches_coconut(tmp_path: Path) -> None:
    db = _db(tmp_path, [("CNP9999001.1", _canon(L_ALANINE), _key(L_ALANINE), "coconut")])
    result = derive_identity(L_ALANINE, db)
    assert result["matched"] is True
    assert result["source"] == "coconut"
    assert result["name"] == "CNP9999001.1"
    assert result["confidence"] == "confirmed-structure"


def test_matches_even_when_stored_smiles_differs(tmp_path: Path) -> None:
    """Proves path 1 (the key), not path 2: the stored SMILES is deliberately another string."""
    db = _db(tmp_path, [("CNP9999002", "not-the-canonical-form", _key(ETHANOL), "coconut")])
    result = derive_identity(ETHANOL, db)
    assert result["matched"] is True
    assert result["name"] == "CNP9999002"


def test_nmrshiftdb_preferred_on_shared_key(tmp_path: Path) -> None:
    db = _db(
        tmp_path,
        [
            ("CNP9999003", _canon(L_ALANINE), _key(L_ALANINE), "coconut"),
            ("L-alanine", "", _key(L_ALANINE), "nmrshiftdb"),
        ],
    )
    result = derive_identity(L_ALANINE, db)
    assert result["source"] == "nmrshiftdb"
    assert result["name"] == "L-alanine"
    assert result["confidence"] == "confirmed"


def test_named_row_preferred_over_unnamed_rows(tmp_path: Path) -> None:
    """An unnamed NMRShiftDB row with a lower id does not hide a named one (IN-03)."""
    db = _db(
        tmp_path,
        [
            ("", _canon(L_ALANINE), _key(L_ALANINE), "nmrshiftdb"),
            ("CNP9999004.1", _canon(L_ALANINE), _key(L_ALANINE), "coconut"),
            ("L-alanine", "", _key(L_ALANINE), "nmrshiftdb"),
        ],
    )
    result = derive_identity(L_ALANINE, db)
    assert (result["name"], result["confidence"]) == ("L-alanine", "confirmed")
    # without a named row, the unnamed non-COCONUT row still comes before the accession
    (tmp_path / "b").mkdir()
    db2 = _db(
        tmp_path / "b",
        [
            ("CNP9999004.1", _canon(L_ALANINE), _key(L_ALANINE), "coconut"),
            ("", _canon(L_ALANINE), _key(L_ALANINE), "nmrshiftdb"),
        ],
    )
    result = derive_identity(L_ALANINE, db2)
    assert (result["source"], result["confidence"]) == ("nmrshiftdb", "confirmed-structure")


def test_other_stereoisomer_not_matched_by_key(tmp_path: Path) -> None:
    db = _db(tmp_path, [("CNP9999004", _canon(D_ALANINE), _key(D_ALANINE), "coconut")])
    result = derive_identity(L_ALANINE, db)
    assert result["matched"] is False
    assert result["confidence"] == "novel"


def test_empty_key_rows_unchanged(tmp_path: Path) -> None:
    db = _db(tmp_path, [("CNP9999005", _canon(ETHANOL), "", "coconut")])
    result = derive_identity(ETHANOL, db)
    assert result["matched"] is True
    assert result["name"] == "CNP9999005"
    con = sqlite3.connect(db)
    try:
        assert con.execute("SELECT inchi_key FROM compounds").fetchone() == ("",)
    finally:
        con.close()
