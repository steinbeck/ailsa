"""Tests for the re-rank driver, the local grader and the anonymiser (synthetic data only)."""

from __future__ import annotations

import gzip
import importlib.util
import json
import math
import os
import sys
from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.lsd.analyzer import LSDSolutionAnalyzer
from tests.conftest import requires_shiftpred
from tests.test_ranking_assigned import RolePredictor
from tests.test_ranking_posterior import (
    BUTANONE_LSD,
    StubGraphPredictor,
    fast_scoring_path,
    graph_from_smiles,
)

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rr = _load("rerank_benchmark")

SMILES_A = ["CC(=O)CC", "CCCC=O"]
SMILES_B = ["CC(=O)CC"]


def _sol_text(n: int) -> str:
    atom = " 1  C 4 0 3 3  0   2 1   0 0   0 0   0 0\n"
    return "OUTLSD\n" + "".join(f"5 {k}\n{atom}" for k in range(1, n + 1)) + "0\n"


def _make_run(root: Path, name: str, iterations: dict[str, int]) -> Path:
    run = root / name
    (run / "analysis").mkdir(parents=True)
    (run / "meta.json").write_text(json.dumps({"case": name, "mf": "C4H8O"}))
    for it, n in iterations.items():
        d = run / "analysis" / it
        d.mkdir()
        (d / "compound.lsd").write_text(BUTANONE_LSD)
        (d / "compound.sol").write_text(_sol_text(n))
    return run


@pytest.fixture
def graphs(monkeypatch: pytest.MonkeyPatch):
    """The .sol files are placeholders; the parser returns graphs by iteration folder."""
    table = {
        "iteration_01": [graph_from_smiles(s, i) for i, s in enumerate(SMILES_B, 1)],
        "iteration_02": [graph_from_smiles(s, i) for i, s in enumerate(SMILES_A, 1)],
    }

    def parse(path):
        return table[Path(path).parent.name]

    monkeypatch.setattr(LSDSolutionAnalyzer, "parse_sol_file", staticmethod(parse))
    return table


@pytest.fixture
def runs_root(tmp_path: Path) -> Path:
    root = tmp_path / "runs"
    _make_run(root, "CASE9001", {"iteration_01": 1, "iteration_02": 2})
    return root


def _read(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _patch_hose(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rr, "_build_predictor", lambda backend, db, solvent=None: RolePredictor())


def _patch_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    def build(backend, db, solvent=None):
        p = StubGraphPredictor(fast_scoring_path())
        p.tier = "fast"
        return p

    monkeypatch.setattr(rr, "_build_predictor", build)


def test_inventory(tmp_path: Path, runs_root: Path) -> None:
    out = tmp_path / "inv.json"
    assert rr.main(["inventory", "--runs-root", str(runs_root), "--out", str(out)]) == 0
    inv = json.loads(out.read_text())
    assert [e["run"] for e in inv] == ["CASE9001"]
    assert len(inv[0]["iterations"]) == 2
    assert rr.main(["inventory", "--runs-root", str(runs_root), "--out", str(out)]) == 1


def test_no_truth_option() -> None:
    for sub in (["rank"], ["inventory"]):
        parser = rr.build_parser()
        action = next(a for a in parser._actions if a.dest == "cmd")
        text = action.choices[sub[0]].format_help().lower()
        assert "truth" not in text
    assert "truth" not in rr.build_parser().format_help().lower()


def test_hose_runs_mode_and_order(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "old", "--out", str(out), "--workers", "1"]
    )
    assert code == 0
    recs = _read(out / "old.jsonl.gz")
    assert len(recs) == 2 and recs[0]["iteration"] != recs[1]["iteration"]
    last = recs[-1]
    assert last["order_by"] == "mae"
    assert last["n_distinct"] == 2 and last["over_cap"] is None
    assert last["formula"] == "C4H8O"
    assert len(last["all_ik1"]) == 2 == len(last["all_mae"])
    assert last["all_mae"] == sorted(last["all_mae"])
    smiles, ik, formula, taut, mae, post = last["top"][0]
    assert smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC(=O)CC")) and post is None
    assert (out / "old.status").read_text().strip().endswith("exit=0")
    # overwrite is refused
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "old", "--out", str(out), "--workers", "1"]
    )
    assert code == 1


@requires_shiftpred
def test_shiftpred_runs_mode_with_exploratory(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_fast(monkeypatch)
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "shiftpred-fast", "--label", "fast",
         "--out", str(out), "--workers", "1", "--exploratory-lsd-loglik"]
    )
    assert code == 0
    last = _read(out / "fast.jsonl.gz")[-1]
    assert last["order_by"] == "posterior"
    assert abs(sum(last["all_posterior"]) - 1.0) < 1e-3
    assert last["top"][0][5] is not None
    assert len(last["explo_ik1"]) == last["n_distinct"] == 2
    assert last["explo_ik1"][0] == last["all_ik1"][0]  # butanone fits best either way


def test_caps(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "c1", "--out", str(out), "--workers", "1", "--max-solutions", "1"]
    )
    recs = _read(out / "c1.jsonl.gz")
    capped = [r for r in recs if r["over_cap"] == "solutions"]
    assert len(capped) == 1 and capped[0]["n_solutions"] == 2 and capped[0]["top"] == []
    rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "c2", "--out", str(out), "--workers", "1", "--max-distinct", "1"]
    )
    recs = _read(out / "c2.jsonl.gz")
    assert [r["over_cap"] for r in recs if r["n_distinct"] == 2] == ["distinct"]


def test_workers_equivalent(tmp_path, runs_root, graphs, monkeypatch) -> None:
    if "fork" not in rr.mp.get_all_start_methods():
        pytest.skip("needs fork")
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    for label, w in (("w1", "1"), ("w2", "2")):
        rr.main(
            ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
             "--label", label, "--out", str(out), "--workers", w]
        )

    def strip(recs):
        return [{k: v for k, v in r.items() if k not in ("wall_s", "label")} for r in recs]

    assert strip(_read(out / "w1.jsonl.gz")) == strip(_read(out / "w2.jsonl.gz"))


def test_solvent_map(tmp_path) -> None:
    tsv = tmp_path / "s.tsv"
    tsv.write_text("case\tsolvent\nCASE9001\tCDCl3\nCASE9002\t\n")
    assert rr.read_solvent_map(str(tsv)) == {"CASE9001": "CDCl3"}
    units = rr.collect_units([], None, {})
    assert units == []


def test_solvent_reaches_units(tmp_path, runs_root) -> None:
    units = rr.collect_units([runs_root], None, {"CASE9001": "CDCl3"})
    assert units and all(u["solvent"] == "CDCl3" for u in units)
    units = rr.collect_units([runs_root], None, {})
    assert all(u["solvent"] is None for u in units)


def test_sets_mode_hose(tmp_path, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    sets = tmp_path / "sets.jsonl"
    sets.write_text(
        json.dumps(
            {"set_id": "aa", "peaks": [[209.3, 0], [29.4, 3], [29.4, 3], [7.9, 3]],
             "smiles": ["CCCC=O", "CC(=O)CC"]}
        )
        + "\n"
    )
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--sets-jsonl", str(sets), "--backend", "hose", "--db", "x", "--label", "old",
         "--out", str(out), "--workers", "1"]
    )
    assert code == 0
    rec = _read(out / "old.sets.jsonl.gz")[0]
    assert rec["set_id"] == "aa" and rec["order_by"] == "mae"
    assert rec["order"][0] == 1  # butanone (input index 1) fits the lines best
    assert (out / "old.sets.status").read_text().strip().endswith("exit=0")


@requires_shiftpred
def test_sets_mode_posterior_aligned(tmp_path, monkeypatch) -> None:
    class FastSets(StubGraphPredictor):
        tier = "fast"

        def predict_from_mol(self, mol, smiles=""):
            from ailsa.prediction.models import PredictedShift, PredictionResult

            table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
            preds = [
                PredictedShift(atom_index=a.GetIdx(), shift=table[a.GetTotalNumHs()],
                               sigma=1.0, status="ok", support=3)
                for a in mol.GetAtoms() if a.GetSymbol() == "C"
            ]
            return PredictionResult(smiles=smiles, predictions=preds,
                                    carbon_count=len(preds), success_count=len(preds))

    monkeypatch.setattr(
        rr, "_build_predictor", lambda b, d, s=None: FastSets(fast_scoring_path())
    )
    sets = tmp_path / "sets.jsonl"
    sets.write_text(
        json.dumps(
            {"set_id": "bb", "peaks": [[209.3, 0], [36.9, 2], [18.0, 3], [18.0, 3]],
             "smiles": ["CCCC=O", "CC(=O)CC"]}
        )
        + "\n"
    )
    out = tmp_path / "out"
    assert rr.main(["rank", "--sets-jsonl", str(sets), "--backend", "shiftpred-fast",
                    "--label", "n", "--out", str(out), "--workers", "1"]) == 0
    rec = _read(out / "n.sets.jsonl.gz")[0]
    assert rec["order_by"] == "posterior" and len(rec["posterior"]) == 2
    assert math.isclose(sum(rec["posterior"]), 1.0, abs_tol=1e-6)
    assert rec["order"][0] == int(rec["posterior"][1] > rec["posterior"][0])
    assert os.path.exists(out / "n.sets.status")
