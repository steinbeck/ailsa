"""Posterior ordering of ranking candidates (shiftpred) and the unchanged HOSE order."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from rdkit import Chem

from ailsa.lsd.analyzer import LSDSolutionAnalyzer, SolutionAtom, SolutionGraph
from ailsa.prediction.models import PredictedShift, PredictionResult
from ailsa.ranking import posterior
from ailsa.ranking.assigned import rank_assigned
from tests.conftest import requires_shiftpred

# Butan-2-one with LSD numbers 1..5 (CH3, C=O, O, CH2, CH3)
BUTANONE_LSD = """\
MULT 1 C 3 3 ; 29.4 CH3
MULT 2 C 2 0 ; 209.3 C=O
MULT 3 O 2 0 ; carbonyl O
MULT 4 C 3 2 ; 36.9 CH2
MULT 5 C 3 3 ; 7.9 CH3
"""


def graph_from_smiles(smiles: str, number: int = 1) -> SolutionGraph:
    """LSD-style solution graph; atoms numbered 1.. in SMILES order."""
    mol = Chem.MolFromSmiles(smiles)
    Chem.Kekulize(mol, clearAromaticFlags=True)
    atoms: dict[int, SolutionAtom] = {}
    for a in mol.GetAtoms():
        nbs = [n.GetIdx() + 1 for n in a.GetNeighbors()]
        orders = [
            int(mol.GetBondBetweenAtoms(a.GetIdx(), n.GetIdx()).GetBondTypeAsDouble())
            for n in a.GetNeighbors()
        ]
        atoms[a.GetIdx() + 1] = SolutionAtom(
            index=a.GetIdx() + 1,
            element=a.GetSymbol(),
            h_count=a.GetTotalNumHs(),
            neighbors=nbs,
            bond_orders=orders,
        )
    return SolutionGraph(solution_number=number, atoms=atoms)


def setup_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, smiles: list[str]) -> Path:
    lsd_file = tmp_path / "compound.lsd"
    lsd_file.write_text(BUTANONE_LSD)
    lsd_file.with_suffix(".sol").write_text("")
    graphs = [graph_from_smiles(s, i) for i, s in enumerate(smiles, start=1)]
    monkeypatch.setattr(
        LSDSolutionAnalyzer, "parse_sol_file", staticmethod(lambda _p: graphs)
    )
    return lsd_file


class StubGraphPredictor:
    """predict_graph stub with shiftpred's scoring file; shifts depend on the H count only."""

    def __init__(self, scoring_path: str, status: str = "ok", drop: bool = False) -> None:
        self.scoring_path = scoring_path
        self.backend = "shiftpred-fast"
        self.status = status
        self.drop = drop
        self.calls = 0

    def predict_graph(self, graph: Any) -> dict[Any, dict[str, Any]]:
        self.calls += 1
        table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
        out: dict[Any, dict[str, Any]] = {}
        carbons = [i for i, e in zip(graph.ids, graph.elements, strict=True) if e == "C"]
        for i, e, h in zip(graph.ids, graph.elements, graph.hcounts, strict=True):
            if e != "C":
                continue
            if self.drop and i == carbons[-1]:
                continue
            out[i] = {"shift": table[h], "sigma": 1.0, "status": self.status, "support": 3}
        return out


def fast_scoring_path() -> str:
    import shiftpred

    return os.path.join(shiftpred.MODEL_DIR, "fast", "scoring.json")


@requires_shiftpred
def test_tier_params() -> None:
    import shiftpred

    fast = posterior.load_params(StubGraphPredictor(fast_scoring_path()))
    acc = posterior.load_params(
        StubGraphPredictor(os.path.join(shiftpred.MODEL_DIR, "accurate", "scoring.json"))
    )
    assert fast["nu"] == 2.0 and fast["norm"] == "sum"
    assert acc["nu"] == 10.0 and acc["norm"] == "sqrt"
    assert fast != acc


def test_load_params_needs_scoring_path() -> None:
    with pytest.raises(ValueError, match="scoring_path"):
        posterior.load_params(object())


def test_order_indices_ties() -> None:
    assert posterior.order_indices([0.5, 0.5, 0.9], [2.0, 1.0, 5.0], ["a", "b", "c"]) == [2, 1, 0]
    assert posterior.order_indices([0.5, 0.5], [1.0, 1.0], ["b", "a"]) == [1, 0]


@requires_shiftpred
def test_posterior_orders_assigned_candidates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lsd_file = setup_run(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])
    ranking = rank_assigned([lsd_file], StubGraphPredictor(fast_scoring_path()))
    assert ranking.order_by == "posterior"
    assert ranking.distinct == 2
    best, other = ranking.candidates
    assert best.smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC(=O)CC"))
    assert best.rank == 1 and other.rank == 2
    assert 0.0 <= other.posterior <= best.posterior <= 1.0
    assert sum(c.posterior for c in ranking.candidates) == pytest.approx(1.0, abs=1e-4)
    assert best.log_evidence is not None
    # old fields keep their meaning
    assert best.compared == 4 and best.carbons == 4
    assert best.mae == round(sum(abs(a.error) for a in best.atoms) / 4, 3)
    assert best.within_tolerance == sum(1 for a in best.atoms if abs(a.error) <= 3.0)
    assert all(a.sigma == 1.0 and a.status == "ok" and a.support == 3 for a in best.atoms)


@requires_shiftpred
def test_flags_never_drop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lsd_file = setup_run(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])
    pred = StubGraphPredictor(fast_scoring_path(), status="unknown environment")
    ranking = rank_assigned([lsd_file], pred)
    assert ranking.distinct == 2
    assert all(a.status == "unknown environment" for c in ranking.candidates for a in c.atoms)


@requires_shiftpred
def test_unpredictable_carbon_stays_after_scored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lsd_file = setup_run(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])

    pred = StubGraphPredictor(fast_scoring_path())
    first = pred.predict_graph
    calls = {"n": 0}

    def predict(graph: Any) -> dict[Any, dict[str, Any]]:
        out = first(graph)
        calls["n"] += 1
        if calls["n"] == 1:  # the butanone: lose its last carbon in the term list only
            return {k: v for k, v in out.items() if k != max(out)}
        return out

    pred.predict_graph = predict  # type: ignore[method-assign]
    ranking = rank_assigned([lsd_file], pred)
    assert ranking.distinct == 2
    unparsable, scored = ranking.candidates[1], ranking.candidates[0]
    assert unparsable.smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC(=O)CC"))
    assert scored.smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CCCC=O"))
    assert unparsable.posterior < 1e-6


def test_hose_style_predictor_keeps_old_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Hose:
        def predict_from_smiles(self, smiles: str) -> PredictionResult:
            mol = Chem.MolFromSmiles(smiles)
            table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
            preds = [
                PredictedShift(
                    atom_index=a.GetIdx(),
                    shift=table[a.GetTotalNumHs()],
                    confidence=1.0,
                    hose_code="",
                    radius_used=1,
                    match_count=1,
                    std_dev=0.0,
                    min_shift=0.0,
                    max_shift=0.0,
                )
                for a in mol.GetAtoms()
                if a.GetSymbol() == "C"
            ]
            return PredictionResult(
                smiles=smiles, predictions=preds, carbon_count=len(preds), success_count=len(preds)
            )

    lsd_file = setup_run(tmp_path, monkeypatch, ["CCCC=O", "CC(=O)CC"])
    ranking = rank_assigned([lsd_file], Hose())
    assert ranking.order_by == "mae"
    maes = [c.mae for c in ranking.candidates]
    assert maes == sorted(maes)
    assert all(c.posterior is None for c in ranking.candidates)
    assert all(a.sigma is None for c in ranking.candidates for a in c.atoms)


@requires_shiftpred
def test_real_fast_tier_prefers_matching_isomer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ailsa.prediction.shiftpred_backend import ShiftpredPredictor

    lsd_file = setup_run(tmp_path, monkeypatch, ["CCCC=O", "CC(=O)CC"])
    ranking = rank_assigned([lsd_file], ShiftpredPredictor("fast"))
    assert ranking.order_by == "posterior"
    assert ranking.candidates[0].smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC(=O)CC"))
    assert ranking.candidates[0].posterior > 0.5
