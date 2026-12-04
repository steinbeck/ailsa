"""Tests for the DB measurement script on tiny synthetic databases and SDFs."""

from __future__ import annotations

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.database.manager import DatabaseManager
from tests.conftest import requires_hosegen

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sm = _load("shift_db_measure")

# (smiles, {atom index: shift}); ethanol, propene, acetone (synthetic shift values)
MOLS = [
    ("CCO", {0: 17.6, 1: 58.0}),
    ("C=CC", {0: 115.0, 1: 133.0, 2: 19.0}),
    ("CC(C)=O", {0: 30.6, 1: 206.7, 2: 30.6}),
]


def _sdf(path: Path) -> Path:
    w = Chem.SDWriter(str(path))
    for smi, shifts in MOLS:
        mol = Chem.MolFromSmiles(smi)
        field = "|".join(f"{s};0.0Q;{i}" for i, s in shifts.items()) + "|"
        mol.SetProp("Spectrum 13C 0", field)
        w.write(mol)
    w.close()
    return path


def _hose_db(path: Path, rows: list[tuple]) -> Path:
    """rows: (code, radius, mean, count, sp3, sp2, sp1, c, o, n, s, hal)."""
    with DatabaseManager(path) as db:
        db.create_tables()
        db.connection.executemany(
            "INSERT INTO hose_stats (hose_code, radius, mean, std, count, sp3_count, sp2_count, "
            "sp1_count, has_carbon_neighbor, has_oxygen_neighbor, has_nitrogen_neighbor, "
            "has_sulfur_neighbor, has_halogen_neighbor) VALUES (?,?,?,1.0,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        db.connection.commit()
    return path


def _detection_dbs(tmp_path: Path) -> tuple[Path, Path]:
    # A: sp2 and sp3 environments are separated; B: coarser, misses the carbonyl region.
    a_rows = [
        ("a1", 3, 17.6, 100, 100, 0, 0, 100, 0, 0, 0, 0),
        ("a2", 3, 58.0, 100, 100, 0, 0, 100, 100, 0, 0, 0),
        ("a3", 3, 115.0, 100, 0, 100, 0, 100, 0, 0, 0, 0),
        ("a4", 3, 133.0, 100, 0, 100, 0, 100, 0, 0, 0, 0),
        ("a5", 3, 19.0, 100, 100, 0, 0, 100, 0, 0, 0, 0),
        ("a6", 3, 30.6, 100, 100, 0, 0, 100, 0, 0, 0, 0),
        ("a7", 3, 206.7, 100, 0, 100, 0, 100, 100, 0, 0, 0),
    ]
    b_rows = [r for r in a_rows if r[0] != "a7"]
    b_rows[2] = ("a3", 3, 115.0, 100, 50, 50, 0, 100, 0, 0, 0, 0)
    return _hose_db(tmp_path / "a.db", a_rows), _hose_db(tmp_path / "b.db", b_rows)


def test_detection_statistics_and_pairing(tmp_path: Path) -> None:
    a, b = _detection_dbs(tmp_path)
    sdf = _sdf(tmp_path / "m.sdf")
    out = tmp_path / "out"
    code = sm.main(["detection", "--db", f"A={a}", "--db", f"B={b}", "--nmrshiftdb-sdf", str(sdf),
                    "--sample", "0", "--compare", "A,B", "--out", str(out)])
    assert code == 0
    s = json.loads((out / "detection-summary.json").read_text())
    assert s["compounds"] == 3
    la, lb = s["labels"]["A"], s["labels"]["B"]
    assert la["carbons"] == lb["carbons"] == 8
    assert la["coverage"] == 1.0 and lb["coverage"] == pytest.approx(7 / 8)
    assert la["hybridisation_top1"] == 1.0
    assert la["hybridisation_logloss"] == pytest.approx(0.0, abs=1e-9)
    assert lb["hybridisation_logloss"] > la["hybridisation_logloss"]
    assert 0.0 <= la["neighbour_brier"] <= 1.0
    cmp_ = s["compare"]
    assert cmp_["coverage_diff_b_minus_a"] == pytest.approx(-1 / 8)
    assert cmp_["logloss_diff_b_minus_a"] > 0
    assert len(cmp_["logloss_diff_ci95"]) == 2 and len(cmp_["coverage_diff_ci95"]) == 2
    rows = gzip.open(out / "detection-detail.tsv.gz", "rt").read().splitlines()
    assert len(rows) == 1 + 8


def test_detection_matches_statistical_detector(tmp_path: Path) -> None:
    from ailsa.detection import StatisticalDetector

    a, _ = _detection_dbs(tmp_path)
    conn = sm.open_ro(a)
    rec = sm.detection_at(conn, 115.0, 3, 2.0, {})
    with StatisticalDetector(a) as det:
        res = det.detect_hybridisation(115.0, radius=3, window_ppm=2.0, threshold=0.0)
    total = rec["sp3"] + rec["sp2"] + rec["sp1"]
    assert rec["sp2"] / total == pytest.approx(res.distribution.sp2)
    assert rec["total"] == res.total_observations


def test_databases_are_opened_read_only(tmp_path: Path) -> None:
    import sqlite3

    a, _ = _detection_dbs(tmp_path)
    conn = sm.open_ro(a)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM hose_stats")


def test_environments_moved(tmp_path: Path) -> None:
    old = _hose_db(tmp_path / "old.db", [
        ("e1", 3, 50.0, 10, 0, 0, 0, 0, 0, 0, 0, 0),
        ("e2", 3, 60.0, 20, 0, 0, 0, 0, 0, 0, 0, 0),
        ("e3", 4, 70.0, 30, 0, 0, 0, 0, 0, 0, 0, 0),
        ("e4", 4, 80.0, 3, 0, 0, 0, 0, 0, 0, 0, 0),
    ])
    new = _hose_db(tmp_path / "new.db", [
        ("e1", 3, 52.0, 12, 0, 0, 0, 0, 0, 0, 0, 0),   # moved 2
        ("e2", 3, 67.0, 25, 0, 0, 0, 0, 0, 0, 0, 0),   # moved 7
        ("e3", 4, 85.0, 40, 0, 0, 0, 0, 0, 0, 0, 0),   # moved 15
        ("e4", 4, 99.0, 50, 0, 0, 0, 0, 0, 0, 0, 0),   # old count 3: not shared
    ])
    out = tmp_path / "out"
    assert sm.main(["environments", "--old", str(old), "--new", f"new={new}", "--top", "2",
                    "--out", str(out)]) == 0
    s = json.loads((out / "environments-summary.json").read_text())["labels"]["new"]
    r3, r4 = s["radii"]["3"], s["radii"]["4"]
    assert r3["shared_environments"] == 2 and r4["shared_environments"] == 1
    assert r3["above_5_ppm"]["n"] == 1 and r3["above_10_ppm"]["n"] == 0
    assert r4["above_10_ppm"]["n"] == 1 and r4["above_10_ppm"]["median_count_old"] == 30
    assert r3["abs_diff_count_weighted_mean"] == pytest.approx((2 * 10 + 7 * 20) / 30, abs=1e-3)
    assert s["rows_count_ge_5"]["old"]["3"] == 2 and s["rows_count_ge_5"]["new"]["4"] == 2
    top = (out / "environments-top2-new.tsv").read_text().splitlines()
    assert len(top) == 3 and top[1].split("\t")[1] == "e3"


@requires_hosegen
def test_hose_predict_by_radius(tmp_path: Path) -> None:
    from ailsa.prediction.hose import HOSECodeGenerator

    gen = HOSECodeGenerator()
    rows = []
    for smi, shifts in MOLS:
        mol = Chem.MolFromSmiles(smi)
        for idx, shift in shifts.items():
            for r in range(1, 7):
                rows.append((gen.generate_for_atom(mol, idx, radius=r), r, shift + 1.0, 10,
                             0, 0, 0, 0, 0, 0, 0, 0))
    rows = list({(r[0], r[1]): r for r in rows}.values())
    db = _hose_db(tmp_path / "h.db", rows)
    sdf = _sdf(tmp_path / "m.sdf")
    out = tmp_path / "out"
    assert sm.main(["hose-predict", "--db", f"h={db}", "--nmrshiftdb-sdf", str(sdf),
                    "--sample", "0", "--out", str(out)]) == 0
    s = json.loads((out / "hose-predict-summary.json").read_text())
    lab = s["labels"]["h"]
    assert lab["predicted"] == 8 and lab["mae"] == pytest.approx(1.0, abs=1e-6)
    assert "6" in lab["by_radius_used"]
    assert "shiftpred" in s["caveat"]


def _stereo_db(path: Path, shifts: dict[str, list[float]]) -> Path:
    with DatabaseManager(path) as db:
        db.create_tables()
        for name, lst in shifts.items():
            cur = db.connection.execute(
                "INSERT INTO compounds (name, smiles, formula, formula_normalized, source) "
                "VALUES (?, '', 'C4H8', 'C4H8', 'coconut')",
                (name,),
            )
            db.connection.executemany(
                "INSERT INTO shifts (compound_id, shift_ppm) VALUES (?, ?)",
                [(cur.lastrowid, v) for v in lst],
            )
        db.connection.commit()
    return path


def _derived(path: Path, recs: list[tuple[str, str]]) -> Path:
    lines = []
    for name, smi in recs:
        ik = Chem.MolToInchiKey(Chem.MolFromSmiles(smi))
        lines += [" ", "  synthetic", "", "  0  0  0  0  0  0  0  0  0  0999 V2000", "M  END",
                  "> <COCONUT_ID>", name, "", "> <INCHIKEY>", ik, "", "> <SMILES>", smi, "",
                  "$$$$"]
    path.write_text("\n".join(lines) + "\n")
    return path


def test_stereo_families(tmp_path: Path) -> None:
    recs = [
        ("TEST0001", "C/C=C/CC"), ("TEST0002", "C/C=C\\CC"),            # E/Z only
        ("TEST0003", "C[C@H](O)CC"), ("TEST0004", "C[C@@H](O)CC"),      # tetrahedral only
        ("TEST0005", "C[C@H](O)/C=C/C"), ("TEST0006", "C[C@@H](O)/C=C\\C"),  # both
        ("TEST0007", "CCCC"),                                           # single member
    ]
    derived = _derived(tmp_path / "d.sdf", recs)
    old = _stereo_db(tmp_path / "old.db", {
        "TEST0001": [13.0, 25.0], "TEST0002": [13.0, 25.0],          # old identical
        "TEST0003": [10.0, 22.0], "TEST0004": [10.5, 22.0],          # old differ
        "TEST0005": [10.0, 22.0], "TEST0006": [11.0, 22.0],          # old differ
        "TEST0007": [13.0],
    })
    new = _stereo_db(tmp_path / "new.db", {
        "TEST0001": [13.0, 25.0], "TEST0002": [13.5, 25.0],          # new differ
        "TEST0003": [10.0, 22.0], "TEST0004": [10.0, 22.0],          # new identical
        "TEST0005": [10.0, 22.0], "TEST0006": [10.0, 22.0],          # new identical
        "TEST0007": [13.0],
    })
    out = tmp_path / "out"
    assert sm.main(["stereo", "--old", str(old), "--new", str(new), "--derived-sdf", str(derived),
                    "--out", str(out)]) == 0
    s = json.loads((out / "stereo-summary.json").read_text())
    assert s["records"] == 7 and s["families"] == 4 and s["families_with_several_members"] == 3
    k = s["kinds"]
    assert k["ez_only"]["families"] == 1 and k["ez_only"]["old_differ"] == 0
    assert k["ez_only"]["new_identical"] == 0
    assert k["tetrahedral_only"]["families"] == 1 and k["tetrahedral_only"]["old_differ"] == 1
    assert k["tetrahedral_only"]["new_identical"] == 1
    assert k["both"]["families"] == 1 and k["both"]["share_new_identical"] == 1.0


def test_gzip_sdf_reads_the_same_molecules(tmp_path: Path) -> None:
    plain = _sdf(tmp_path / "m.sdf")
    gz = tmp_path / "m.sdf.gz"
    gz.write_bytes(gzip.compress(plain.read_bytes()))
    a = sm.sample_measured(str(plain), 0, 0)
    b = sm.sample_measured(str(gz), 0, 0)
    assert len(a) == len(b) == 3
    assert [s for _, s in a] == [s for _, s in b]
    assert [Chem.MolToSmiles(m) for m, _ in a] == [Chem.MolToSmiles(m) for m, _ in b]


def test_no_measured_molecule_is_an_error(tmp_path: Path) -> None:
    a, _ = _detection_dbs(tmp_path)
    empty = tmp_path / "no-spectra.sdf"  # molecules, but none with a measured 13C spectrum
    w = Chem.SDWriter(str(empty))
    w.write(Chem.MolFromSmiles("CCO"))
    w.close()
    with pytest.raises(SystemExit) as exc:
        sm.main(["detection", "--db", f"A={a}", "--nmrshiftdb-sdf", str(empty),
                 "--out", str(tmp_path / "out")])
    assert exc.value.code not in (0, None)


def test_no_truth_option() -> None:
    assert "truth" not in sm.build_parser().format_help().lower()
    parser = sm.build_parser()
    action = next(a for a in parser._actions if a.dest == "cmd")
    for sub in action.choices.values():
        assert "truth" not in sub.format_help().lower()
