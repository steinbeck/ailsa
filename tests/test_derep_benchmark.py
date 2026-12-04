"""Tests for the benchmark-run inventory and the dereplication measurement scripts.

Only synthetic run folders, a synthetic database and synthetic case ids are used.
"""

from __future__ import annotations

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.database.manager import DatabaseManager
from ailsa.database.models import CompoundRecord, ShiftRecord

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bs = _load("benchmark_sets")
db_mod = _load("derep_benchmark")

SOL = "header\nOUTLSD\n5 1\n1 C 4 0 3 3 0 2 1\n5 2\n1 C 4 0 3 3 0 2 1\n0\n"
LSD = (
    "MULT 1 C 3 3 ; 22.7\nMULT 2 C 3 1 ; 69.3\nMULT 3 C 3 2 ; 32.0\n"
    "MULT 4 C 3 3 ; 10.0\nMULT 5 O 3 1\n"
)
R_BUTANOL = "C[C@H](O)CC"
S_BUTANOL = "C[C@@H](O)CC"
N_BUTANOL = "CCCCO"


def _ik(smiles: str) -> str:
    return Chem.MolToInchiKey(Chem.MolFromSmiles(smiles))


def _make_run(root: Path, name: str, formula: str, iterations: dict[str, bool]) -> Path:
    run = root / name
    (run / "analysis").mkdir(parents=True)
    (run / "meta.json").write_text(json.dumps({"case": name, "mf": formula}))
    for it, with_sol in iterations.items():
        d = run / "analysis" / it
        d.mkdir()
        (d / "compound.lsd").write_text(LSD)
        (d / "compound.sol").write_text(SOL if with_sol else "")
    (run / "analysis" / "diagnostic").mkdir()
    (run / "analysis" / "diagnostic" / "compound.lsd").write_text(LSD)
    return run


@pytest.fixture
def runs_root(tmp_path: Path) -> Path:
    root = tmp_path / "runs"
    _make_run(root, "CASE0001", "C4H10O", {"iteration_01": True})
    _make_run(root, "CASE0002", "C4H10O", {"iteration_01": True})
    _make_run(root, "CASE0003", "C4H10O", {"iteration_01": False})
    return root


@pytest.fixture
def synth_db(tmp_path: Path) -> Path:
    path = tmp_path / "synth.db"
    with DatabaseManager(path) as db:
        db.create_tables()

        def add(name, smiles, source, shifts):
            rec = CompoundRecord(
                name=name, smiles=smiles, formula="C4H10O", carbon_count=4, source=source
            )
            db.insert_compound(
                rec,
                [ShiftRecord(shift_ppm=s, hydrogen_count=h) for s, h in shifts],
            )

        sec = [(22.7, 3), (69.3, 1), (32.0, 2), (10.0, 3)]
        add("r-2-butanol", R_BUTANOL, "coconut", sec)
        add("s-2-butanol", S_BUTANOL, "coconut", sec)
        add("n-butanol", N_BUTANOL, "nmrshiftdb", [(62.0, 2), (35.0, 2), (19.0, 2), (13.9, 3)])
        add("diethyl-ether", "CCOCC", "coconut", [])
    return path


@pytest.fixture
def truth_tsv(tmp_path: Path) -> Path:
    path = tmp_path / "truth.tsv"
    path.write_text(
        "case\tinchikey\tsmiles\n"
        f"CASE0001\t{_ik(R_BUTANOL)}\t{R_BUTANOL}\n"
        f"CASE0002\t{_ik(N_BUTANOL)}\t{N_BUTANOL}\n"
    )
    return path


def test_inventory_and_last_iteration(tmp_path: Path):
    root = tmp_path / "r"
    run = _make_run(root, "CASE0001", "C4H10O", {"iteration_01": True})
    d = run / "analysis" / "iteration_02_famA"
    d.mkdir()
    (d / "compound.lsd").write_text(LSD)
    (d / "compound.sol").write_text(SOL)
    d = run / "analysis" / "iteration_02_famB"
    d.mkdir()
    (d / "compound.lsd").write_text(LSD)
    (d / "compound.sol").write_text(SOL)

    inv = bs.inventory(run)
    assert inv["formula"] == "C4H10O"
    assert [it["name"] for it in inv["iterations"]] == ["01", "02"]
    assert len(inv["iterations"][1]["lsd_files"]) == 2
    assert inv["iterations"][0]["solutions"] == {
        "analysis/iteration_01/compound.lsd": 2
    }
    assert "diagnostic" in inv["other_dirs"]
    assert inv["has_solution_set"] is True
    last = bs.last_iteration(inv)
    assert last["name"] == "02" and len(last["lsd_files"]) == 2
    assert [p.name for p in bs.iter_runs([root])] == ["CASE0001"]


def test_unique_runs_refuses_one_name_under_two_roots(tmp_path: Path):
    _make_run(tmp_path / "a", "CASE0001", "C4H10O", {"iteration_01": True})
    _make_run(tmp_path / "b", "CASE0002", "C4H10O", {"iteration_01": True})
    assert [p.name for p in bs.unique_runs([tmp_path / "a", tmp_path / "b"])] == [
        "CASE0001", "CASE0002"
    ]
    _make_run(tmp_path / "c", "CASE0001", "C4H10O", {"iteration_01": True})
    with pytest.raises(ValueError, match="CASE0001"):
        bs.unique_runs([tmp_path / "a", tmp_path / "c"])


def test_inventory_without_solutions(runs_root: Path):
    inv = bs.inventory(runs_root / "CASE0003")
    assert inv["has_solution_set"] is False
    assert bs.last_iteration(inv) is None


def test_run_help_has_no_truth_option(capsys):
    with pytest.raises(SystemExit):
        db_mod.build_parser().parse_args(["run", "--help"])
    assert "truth" not in capsys.readouterr().out.lower()
    with pytest.raises(SystemExit):
        db_mod.build_parser().parse_args(["grade", "--results", "x", "--labels", "a", "--out", "o"])


def _run(runs_root, synth_db, out, label):
    argv = [
        "run", "--runs-root", str(runs_root), "--db", str(synth_db),
        "--label", label, "--out", str(out),
        "--tolerance-scale", "1.0", "--tolerance-scale", "2.0",
    ]
    assert db_mod.main(argv) == 0


def test_run_writes_ties_and_counts(runs_root, synth_db, tmp_path):
    out = tmp_path / "out"
    _run(runs_root, synth_db, out, "new")
    with gzip.open(out / "derep-new.jsonl.gz", "rt") as fh:
        recs = [json.loads(line) for line in fh]
    assert len(recs) == 4  # two runs x two scales; the run without .sol is skipped
    rec = next(r for r in recs if r["run"] == "CASE0001" and r["scale"] == 1.0)
    assert rec["candidates_found"] == 4
    assert rec["candidates_without_shifts"] == 1
    assert rec["top_tie_group_size"] == 2
    top = rec["top_matches"]
    assert [m["name"] for m in top[:2]] == ["r-2-butanol", "s-2-butanol"]
    assert top[0]["tie_group"] == top[1]["tie_group"] == 1
    assert top[0]["ik1"] == top[1]["ik1"] == _ik(R_BUTANOL).split("-")[0]
    assert top[0]["inchikey"] != top[1]["inchikey"]
    assert {c[1] for c in rec["formula_candidates"]} == {"coconut", "nmrshiftdb"}
    meta = json.loads((out / "derep-new.meta.json").read_text())
    assert meta["skipped"][0]["run"] == "CASE0003"
    assert meta["scales"] == [1.0, 2.0]


def test_grade_constitution_level(runs_root, synth_db, truth_tsv, tmp_path):
    out = tmp_path / "out"
    _run(runs_root, synth_db, out, "old")
    _run(runs_root, synth_db, out, "new")
    gdir = tmp_path / "grade"
    rc = db_mod.main(
        ["grade", "--results", str(out), "--truth", str(truth_tsv),
         "--labels", "old,new", "--out", str(gdir)]
    )
    assert rc == 0
    summary = json.loads((gdir / "derep-summary.json").read_text())
    s = summary["labels"]["new"]["scales"]["1.0"]
    assert s["all"]["n"] == 2
    assert s["all"]["answer_in_db"] == 2
    assert s["all"]["top1"] == 1  # CASE0001 answer is first of a stereo tie; CASE0002 misses
    assert s["all"]["stereo_unresolved"] == 1
    assert s["coconut_only"]["n"] == 1 and s["coconut_only"]["top1"] == 1
    assert s["nmrshiftdb_only"]["n"] == 1 and s["nmrshiftdb_only"]["top1"] == 0
    assert s["all"]["top1_ci95"][0] < 0.5 < s["all"]["top1_ci95"][1]
    mc = summary["mcnemar"]["1.0"]["top1"]
    assert mc == {"pairs": 2, "old_only": 0, "new_only": 0, "p_exact": 1.0}
    tsv = (gdir / "derep-percase.tsv").read_text().splitlines()
    assert tsv[0].startswith("label\trun\tscale")
    assert len(tsv) == 1 + 2 * 2 * 2  # labels x scales x graded runs


def test_grade_rank_counts_constitutions_not_list_slots():
    def m(ik1: str, stereo: str, group: int) -> dict:
        return {"ik1": ik1, "inchikey": f"{ik1}-{stereo}-N", "tie_group": group}

    wrong, answer = "A" * 14, "B" * 14
    rec = {
        "run": "CASE0001", "scale": 1.0,
        # three stereoisomers of one wrong constitution, an entry without key, then the answer
        "top_matches": [m(wrong, "S1", 1), m(wrong, "S2", 1), m(wrong, "S3", 1),
                        {"ik1": "", "inchikey": "", "tie_group": 2}, m(answer, "S1", 3)],
        "formula_candidates": [[answer, "coconut"]],
        "top_tie_group_size": 3, "candidates_found": 5, "candidates_without_shifts": 0,
    }
    row = db_mod._grade_record(rec, answer)
    assert row["rank"] == 2 and not row["top1"] and row["top5"]


def test_mcnemar_exact():
    old = {f"r{i}": True for i in range(6)}
    new = {f"r{i}": False for i in range(6)}
    res = db_mod._mcnemar(old, new)
    assert res["old_only"] == 6 and res["new_only"] == 0
    assert res["p_exact"] == pytest.approx(2 * 0.5**6)


def test_scripts_hold_no_private_paths():
    for name in ("benchmark_sets.py", "derep_benchmark.py"):
        text = (ROOT / "scripts" / name).read_text()
        assert "/mnt/raid_drive" not in text and "Dropbox" not in text
