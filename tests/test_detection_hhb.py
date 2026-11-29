"""FOUND-02: detect_hhb must say "no data" when bond_pair_stats is missing or empty."""

from pathlib import Path

from ailsa.database import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord
from ailsa.detection import StatisticalDetector


def _make_db(tmp_path: Path, populate: bool = True) -> Path:
    db_path = tmp_path / "hhb.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        for name, smiles, formula, nc in [
            ("synth-a", "NN", "H4N2", 0),
            ("synth-b", "CCO", "C2H6O", 2),
        ]:
            rec = CompoundRecord(name=name, smiles=smiles, formula=formula, carbon_count=nc)
            rec.shifts = [ShiftRecord(shift_ppm=10.0)]
            db.insert_compound(rec)
        if populate:
            cur = db.connection.cursor()
            cur.execute(
                "INSERT INTO bond_pair_stats (formula_normalized, element1, element2,"
                " compound_count, total_compounds, frequency) VALUES ('H4N2','N','N',1,1,1.0)"
            )
            db.connection.commit()
    return db_path


def test_table_dropped(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path)
    with DatabaseManager(db_path) as db:
        db.connection.execute("DROP TABLE bond_pair_stats")
        db.connection.commit()
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("H4N2")
    assert res.has_data is False
    assert res.warning and "generate-bond-pairs" in res.warning


def test_table_empty(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path, populate=False)
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("H4N2")
    assert res.has_data is False
    assert res.warning and "generate-bond-pairs" in res.warning


def test_populated_with_hhb(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path)
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("H4N2")
    assert res.has_data is True
    assert any({p.element1, p.element2} == {"N"} for p in res.allowed_pairs)


def test_populated_hhb_free_formula(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path)
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("C2H6O")
    assert res.has_data is True
    assert res.allowed_pairs == []
    assert res.forbidden_pairs == []


def test_formula_absent(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path)
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("C9H9N9")
    assert res.has_data is False
    assert res.warning and "not found" in res.warning


def test_no_heteroatoms(tmp_path: Path) -> None:
    db_path = _make_db(tmp_path, populate=False)
    with StatisticalDetector(db_path) as det:
        res = det.detect_hhb("C10H16")
    assert res.has_heteroatoms is False
