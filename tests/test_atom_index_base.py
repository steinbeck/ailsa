"""The DB iterators hand RDKit (0-based) atom indices to their consumers.

COCONUT rows store ``shifts.atom_index`` as 1-based molblock numbers (schema.py); the
fragment extractor and the DB-path HOSE statistics index RDKit atoms with the value they get.
Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord
from ailsa.fragments.extractor import extract_fragments_for_compound

SMILES = "CC(=O)OC"  # atoms: 0 CH3, 1 C(=O), 2 O, 3 O, 4 OCH3
# (1-based atom number, shift, hydrogen count) as COCONUT rows store them
COCONUT_ROWS = [(1, 20.9, 3), (2, 171.0, 0), (5, 51.5, 3)]
EXPECTED = [(0, 20.9), (1, 171.0), (4, 51.5)]


def _record(source: str, rows: list[tuple[int | None, float, int]]) -> CompoundRecord:
    return CompoundRecord(
        name="t",
        smiles=SMILES,
        formula="C3H6O2",
        inchi="",
        inchi_key="",
        carbon_count=3,
        source=source,
        shifts=[ShiftRecord(atom_index=a, shift_ppm=s, hydrogen_count=h) for a, s, h in rows],
    )


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "tiny.db"
    with DatabaseManager(path) as db:
        db.create_tables()
        db.insert_compound(_record("coconut", COCONUT_ROWS))
        # NMRShiftDB rows carry no SMILES in the reference DB, so the iterators never
        # yield them; a row with one is passed through unchanged
        db.insert_compound(_record("nmrshiftdb", [(0, 20.9, 3), (1, 171.0, 0), (None, 99.0, 0)]))
    return path


def _both(db: DatabaseManager) -> list[list[tuple[int, str, list[tuple[int | None, float]]]]]:
    return [list(db.iter_compounds_with_shifts()), list(db.iter_compounds_with_shifts_from(0))]


def test_coconut_indices_are_zero_based_in_both_iterators(db_path: Path) -> None:
    with DatabaseManager(db_path) as db:
        for rows in _both(db):
            coco = [r for r in rows if r[0] == 1][0]
            assert sorted(coco[2]) == EXPECTED


def test_coconut_invariant_carbon_with_stored_h_count(db_path: Path) -> None:
    with DatabaseManager(db_path) as db:
        hc = {
            r["shift_ppm"]: r["hydrogen_count"]
            for r in db.connection.execute(
                "SELECT shift_ppm, hydrogen_count FROM shifts WHERE compound_id = 1"
            )
        }
        for rows in _both(db):
            _, smiles, shifts = [r for r in rows if r[0] == 1][0]
            mol = Chem.MolFromSmiles(smiles)
            for idx, ppm in shifts:
                assert idx is not None
                atom = mol.GetAtomWithIdx(idx)
                assert atom.GetSymbol() == "C"
                assert atom.GetTotalNumHs() == hc[ppm]


def test_other_source_and_none_pass_through(db_path: Path) -> None:
    with DatabaseManager(db_path) as db:
        for rows in _both(db):
            other = [r for r in rows if r[0] == 2][0]
            assert sorted(other[2], key=lambda t: t[1]) == [(0, 20.9), (None, 99.0), (1, 171.0)]


def test_fragment_extraction_attaches_carbonyl_shift_to_carbonyl(db_path: Path) -> None:
    with DatabaseManager(db_path) as db:
        _, smiles, shifts = [r for r in list(db.iter_compounds_with_shifts()) if r[0] == 1][0]
    got = extract_fragments_for_compound(smiles, shifts)
    want = extract_fragments_for_compound(SMILES, EXPECTED)
    assert {(r.smiles, tuple(r.shift_list)) for r in got} == {
        (r.smiles, tuple(r.shift_list)) for r in want
    }
    assert any(171.0 in r.shift_list and "=O" in r.smiles for r in got)


def test_coconut_index_below_one_maps_to_none() -> None:
    from ailsa.database.manager import _rdkit_index

    assert _rdkit_index("coconut", 0) is None
    assert _rdkit_index("coconut", 1) == 0
    assert _rdkit_index("coconut", None) is None
    assert _rdkit_index("nmrshiftdb", 0) == 0
