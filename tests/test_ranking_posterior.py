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
    keys = ["a", "b", "c"]
    assert posterior.order_indices([-3.0, -3.0, -1.0], [2.0, 1.0, 5.0], keys) == [2, 1, 0]
    assert posterior.order_indices([-3.0, -3.0], [1.0, 1.0], ["b", "a"]) == [1, 0]


def test_order_indices_follow_log_evidence_where_posterior_underflows() -> None:
    # exp(-799) and exp(-1e9) are both 0.0 as posteriors; the log evidence still orders them
    keys = ["a", "b", "c"]
    assert posterior.order_indices([-1e9, -800.0, -1.0], [0.1, 0.2, 9.0], keys) == [2, 1, 0]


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


# Same shifts as BUTANONE_LSD, but atoms 1 and 4 swap their H counts (another family's run)
BUTANONE_LSD_SWAPPED_H = """\
MULT 1 C 3 2 ; 29.4 CH2
MULT 2 C 2 0 ; 209.3 C=O
MULT 3 O 2 0 ; carbonyl O
MULT 4 C 3 3 ; 36.9 CH3
MULT 5 C 3 3 ; 7.9 CH3
"""


def setup_two_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, smiles: list[str]
) -> tuple[Path, Path]:
    """Two LSD inputs that differ only in H counts; both runs yield the same structures."""
    first, second = tmp_path / "family_a.lsd", tmp_path / "family_b.lsd"
    first.write_text(BUTANONE_LSD)
    second.write_text(BUTANONE_LSD_SWAPPED_H)
    for f in (first, second):
        f.with_suffix(".sol").write_text("")
    graphs = [graph_from_smiles(s, i) for i, s in enumerate(smiles, start=1)]
    monkeypatch.setattr(
        LSDSolutionAnalyzer, "parse_sol_file", staticmethod(lambda _p: graphs)
    )
    return first, second


@requires_shiftpred
def test_assigned_multi_file_posterior_independent_of_file_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = setup_two_runs(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O", "CC(C)C=O"])
    pred = StubGraphPredictor(fast_scoring_path())
    ab = rank_assigned([first, second], pred)
    ba = rank_assigned([second, first], pred)
    assert ab.order_by == ba.order_by == "posterior"
    assert [c.smiles for c in ab.candidates] == [c.smiles for c in ba.candidates]
    assert [c.posterior for c in ab.candidates] == [c.posterior for c in ba.candidates]
    assert [c.log_evidence for c in ab.candidates] == [c.log_evidence for c in ba.candidates]
    assert ab.observed == ba.observed == {1: 29.4, 2: 209.3, 4: 36.9, 5: 7.9}


@requires_shiftpred
def test_assigned_disputed_h_count_gives_no_h(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = setup_two_runs(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])
    seen: list[list[tuple[float, int | None]]] = []
    real_score = posterior.score

    def spy(peaks: Any, cands: Any, params: Any) -> tuple[list[float], list[float]]:
        seen.append(list(peaks))
        return real_score(peaks, cands, params)

    import ailsa.ranking.assigned as assigned_mod

    monkeypatch.setattr(assigned_mod, "score", spy)
    rank_assigned([first, second], StubGraphPredictor(fast_scoring_path()))
    # atoms 1 and 4 disagree between the files; atoms 2 and 5 agree
    assert seen == [[(29.4, None), (209.3, 0), (36.9, None), (7.9, 3)]]


@requires_shiftpred
def test_assigned_disputed_shift_is_averaged_and_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = setup_two_runs(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])
    second.write_text(BUTANONE_LSD.replace("29.4 CH3", "29.6 CH3"))
    pred = StubGraphPredictor(fast_scoring_path())
    ab = rank_assigned([first, second], pred)
    ba = rank_assigned([second, first], pred)
    assert ab.observed[1] == ba.observed[1] == pytest.approx(29.5)
    assert any("LSD atom 1" in w and "29.4" in w and "29.6" in w for w in ab.warnings)
    assert [c.log_evidence for c in ab.candidates] == [c.log_evidence for c in ba.candidates]


# A lactam/lactim tautomer pair (one InChIKey); LSD numbers 1..7 in both SMILES orders
TAUTOMER_LSD = """\
MULT 1 O 2 0 ; O
MULT 2 C 2 0 ; 162.0
MULT 3 C 2 1 ; 120.0
MULT 4 C 2 1 ; 140.0
MULT 5 C 2 1 ; 106.0
MULT 6 C 2 1 ; 135.0
MULT 7 N 2 1 ; N
"""
LACTAM, LACTIM = "O=c1cccc[nH]1", "Oc1ccccn1"


class TautomerAwarePredictor(StubGraphPredictor):
    """Fits the lactim exactly and the lactam 5 ppm off (it looks for an N-H)."""

    def predict_graph(self, graph: Any) -> dict[Any, dict[str, Any]]:
        observed = {2: 162.0, 3: 120.0, 4: 140.0, 5: 106.0, 6: 135.0}
        lactam = any(
            e == "N" and h == 1 for e, h in zip(graph.elements, graph.hcounts, strict=True)
        )
        return {
            i: {"shift": observed[i] + (5.0 if lactam else 0.0), "sigma": 1.0,
                "status": "ok", "support": 3}
            for i, e in zip(graph.ids, graph.elements, strict=True)
            if e == "C"
        }


@requires_shiftpred
def test_assigned_terms_follow_the_tautomer_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert Chem.MolToInchiKey(Chem.MolFromSmiles(LACTAM)) == Chem.MolToInchiKey(
        Chem.MolFromSmiles(LACTIM)
    )
    lsd_file = tmp_path / "taut.lsd"
    lsd_file.write_text(TAUTOMER_LSD)
    lsd_file.with_suffix(".sol").write_text("")
    pred = TautomerAwarePredictor(fast_scoring_path())

    def run(smiles: list[str]) -> Any:
        graphs = [graph_from_smiles(s, i) for i, s in enumerate(smiles, start=1)]
        monkeypatch.setattr(
            LSDSolutionAnalyzer, "parse_sol_file", staticmethod(lambda _p: graphs)
        )
        return rank_assigned([lsd_file], pred)

    both = run([LACTAM, LACTIM])  # the lactam comes first, the lactim fits better
    alone = run([LACTIM])
    assert both.distinct == 1
    shown = both.candidates[0]
    assert shown.smiles == Chem.MolToSmiles(Chem.MolFromSmiles(LACTIM))
    assert shown.mae == 0.0
    assert shown.log_evidence == alone.candidates[0].log_evidence


@requires_shiftpred
def test_assigned_non_carbon_shix_is_no_peak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lsd_file = setup_run(tmp_path, monkeypatch, ["CC(=O)CC", "CCCC=O"])
    plain = rank_assigned([lsd_file], StubGraphPredictor(fast_scoring_path()))
    shix = "".join(f"SHIX {n} {s}\n" for n, s in plain.observed.items()) + "SHIX 3 120.0\n"
    lsd_file.write_text(BUTANONE_LSD + shix)
    with_o = rank_assigned([lsd_file], StubGraphPredictor(fast_scoring_path()))
    assert 3 not in with_o.observed
    assert with_o.observed == plain.observed
    assert [c.log_evidence for c in with_o.candidates] == [
        c.log_evidence for c in plain.candidates
    ]


# ------------------------------------------------------------------ nearest-line ranker


def _solutions(smiles: list[str]) -> list[Any]:
    from ailsa.lsd.parser import LSDSolution

    return [LSDSolution(index=i, smiles=s) for i, s in enumerate(smiles, start=1)]


BUTANONE_SHIFTS = [29.4, 209.3, 36.9, 7.9]


@requires_shiftpred
def test_nearest_line_orders_by_posterior() -> None:
    from ailsa.prediction.shiftpred_backend import ShiftpredPredictor
    from ailsa.ranking.ranker import SolutionRanker

    ranker = SolutionRanker(ShiftpredPredictor("fast"))
    result = ranker.rank(_solutions(["CCCC=O", "CC(=O)CC"]), BUTANONE_SHIFTS)
    assert result.order_by == "posterior"
    top = result.solutions[0]
    assert top.smiles == "CC(=O)CC" and top.posterior is not None and top.posterior > 0.5
    assert top.log_evidence is not None
    assert all(a.sigma is not None and a.status for a in top.assignments)
    assert top.mae >= 0 and top.matched_count >= 0


@requires_shiftpred
def test_nearest_line_plausible_first() -> None:
    from ailsa.prediction.shiftpred_backend import ShiftpredPredictor
    from ailsa.ranking.ranker import SolutionRanker

    ranker = SolutionRanker(ShiftpredPredictor("fast"))
    # the formula of butanone makes benzene implausible by DBE
    result = ranker.rank(_solutions(["c1ccccc1", "CC(=O)CC"]), BUTANONE_SHIFTS, formula="C4H8O")
    assert [s.is_plausible for s in result.solutions] == [True, False]


class _FixedShifts:
    """shiftpred-style predictor (fast scoring file) with fixed shifts per SMILES, sigma 1."""

    def __init__(self, shifts: dict[str, list[float]]) -> None:
        self.scoring_path = fast_scoring_path()
        self.shifts = shifts

    def predict_from_smiles(self, smiles: str) -> PredictionResult:
        preds = [
            PredictedShift(atom_index=i, shift=s, confidence=1.0, hose_code="", radius_used=0,
                           match_count=0, std_dev=0.0, min_shift=0.0, max_shift=0.0, sigma=1.0,
                           status="ok", support=3)
            for i, s in enumerate(self.shifts[smiles])
        ]
        return PredictionResult(smiles=smiles, predictions=preds, carbon_count=len(preds),
                                success_count=len(preds))


@requires_shiftpred
def test_nearest_line_dominated_tail_follows_log_evidence() -> None:
    from ailsa.ranking.ranker import SolutionRanker

    observed = [10.0, 60.0, 120.0, 200.0]
    shifts = {
        "CCCC": observed,  # exact fit: takes practically all of the posterior
        "CC(C)C": [-10.0, 40.0, 100.0, 220.0],  # every carbon 20 ppm off: MAE 20
        "C1CCC1": [-70.0, 60.0, 120.0, 280.0],  # two carbons 80 ppm off: MAE 40
    }
    result = SolutionRanker(_FixedShifts(shifts)).rank(_solutions(list(shifts)), observed)
    assert result.order_by == "posterior"
    lead, second, third = result.solutions
    assert lead.smiles == "CCCC"
    # both tail posteriors round to 0.0 at six decimals, and MAE alone would swap them
    assert second.posterior == 0.0 and third.posterior == 0.0
    assert second.mae > third.mae
    assert second.smiles == "C1CCC1"
    assert second.log_evidence is not None and third.log_evidence is not None
    assert second.log_evidence > third.log_evidence


def test_nearest_line_hose_keeps_old_order() -> None:
    from unittest.mock import MagicMock

    from ailsa.prediction import C13Predictor
    from ailsa.ranking.ranker import SolutionRanker

    predictor = MagicMock(spec=C13Predictor)

    def predict(smiles: str) -> PredictionResult:
        shift = 30.0 if smiles == "CC" else 100.0
        p = PredictedShift(atom_index=0, shift=shift, confidence=1.0, hose_code="", radius_used=1,
                           match_count=1, std_dev=0.0, min_shift=0.0, max_shift=0.0)
        return PredictionResult(smiles=smiles, predictions=[p], carbon_count=1, success_count=1)

    predictor.predict_from_smiles.side_effect = predict
    result = SolutionRanker(predictor).rank(_solutions(["CCC", "CC"]), [30.0])
    assert result.order_by == "mae"
    assert [s.smiles for s in result.solutions] == ["CC", "CCC"]
    assert result.solutions[0].posterior is None


@requires_shiftpred
def test_nearest_line_unavailable_propagates() -> None:
    from ailsa.prediction.shiftpred_backend import ShiftpredUnavailable
    from ailsa.ranking.ranker import SolutionRanker

    class Broken:
        scoring_path = fast_scoring_path()

        def predict_from_smiles(self, smiles: str) -> PredictionResult:
            raise ShiftpredUnavailable("gone.\nFix: reinstall")

    with pytest.raises(ShiftpredUnavailable):
        SolutionRanker(Broken()).rank(_solutions(["CC"]), [30.0])  # type: ignore[arg-type]


# ------------------------------------------------------------------ case rank


def _butanone_problem() -> Any:
    from ailsa.case.model import Atom, Problem, RunRecord

    atoms = [
        Atom(id=1, element="C", shift=29.4, hydrogens=3),
        Atom(id=2, element="C", shift=209.3, hydrogens=0),
        Atom(id=3, element="O"),
        Atom(id=4, element="C", shift=36.9, hydrogens=2),
        Atom(id=5, element="C", shift=7.9, hydrogens=3),
    ]
    run = RunRecord(number=1, directory="run1", elim=0, solutions=2, max_solutions=10)
    return Problem(formula="C4H8O", dataset="t", atoms=atoms, runs=[run])


@pytest.mark.parametrize("backend", ["shiftpred", "hose"])
def test_case_rank_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, backend: str
) -> None:
    from ailsa.case import rank as case_rank

    if backend == "shiftpred":
        pytest.importorskip("shiftpred")
        from ailsa.prediction.shiftpred_backend import ShiftpredPredictor

        predictor: Any = ShiftpredPredictor("fast")
    else:

        class Hose:
            def predict_from_smiles(self, smiles: str) -> PredictionResult:
                mol = Chem.MolFromSmiles(smiles)
                table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
                preds = [
                    PredictedShift(atom_index=a.GetIdx(), shift=table[a.GetTotalNumHs()],
                                   confidence=1.0, hose_code="", radius_used=1, match_count=1,
                                   std_dev=0.0, min_shift=0.0, max_shift=0.0)
                    for a in mol.GetAtoms() if a.GetSymbol() == "C"
                ]
                return PredictionResult(smiles=smiles, predictions=preds,
                                        carbon_count=len(preds), success_count=len(preds))

        predictor = Hose()

    (tmp_path / "run1").mkdir()
    (tmp_path / "run1" / "compound.sol").write_text("")
    graphs = [graph_from_smiles(s, i) for i, s in enumerate(["CCCC=O", "CC(=O)CC"], start=1)]
    monkeypatch.setattr(LSDSolutionAnalyzer, "parse_sol_file", staticmethod(lambda _p: graphs))
    monkeypatch.setattr(case_rank, "resolve_c13_predictor", lambda: predictor)
    monkeypatch.setattr(case_rank, "derive_identity", lambda _s: None)
    result = case_rank.rank_problem(_butanone_problem(), tmp_path)
    assert result.distinct == 2
    best = result.candidates[0]
    assert best.smiles == "CCC(C)=O"
    assert best.mae >= 0 and best.max_error >= 0
    if backend == "shiftpred":
        assert result.order_by == "posterior" and best.posterior is not None
        assert best.posterior > result.candidates[1].posterior
    else:
        assert result.order_by == "mae" and best.posterior is None


@requires_shiftpred
def test_case_rank_dominated_tail_follows_log_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import math

    from ailsa.case import rank as case_rank

    class Table:
        """H-count shift table with the fast tier's scoring file (posterior path)."""

        scoring_path = fast_scoring_path()

        def predict_from_smiles(self, smiles: str) -> PredictionResult:
            mol = Chem.MolFromSmiles(smiles)
            table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
            preds = [
                PredictedShift(atom_index=a.GetIdx(), shift=table[a.GetTotalNumHs()],
                               confidence=1.0, hose_code="", radius_used=0, match_count=0,
                               std_dev=0.0, min_shift=0.0, max_shift=0.0, sigma=1.0)
                for a in mol.GetAtoms() if a.GetSymbol() == "C"
            ]
            return PredictionResult(smiles=smiles, predictions=preds,
                                    carbon_count=len(preds), success_count=len(preds))

    def fixed_score(
        peaks: list[Any], terms: list[Any], params: dict[str, Any]
    ) -> tuple[list[float], list[float]]:
        # log evidence in candidate order: a dominant leader and a tail far below it
        loge = [0.0, -30.0, -40.0][: len(terms)]
        z = sum(math.exp(x) for x in loge)
        return [math.exp(x) / z for x in loge], loge

    (tmp_path / "run1").mkdir()
    (tmp_path / "run1" / "compound.sol").write_text("")
    smiles = ["CC(=O)CC", "CC1CCO1", "C=CCCO"]
    graphs = [graph_from_smiles(s, i) for i, s in enumerate(smiles, start=1)]
    monkeypatch.setattr(LSDSolutionAnalyzer, "parse_sol_file", staticmethod(lambda _p: graphs))
    monkeypatch.setattr(case_rank, "resolve_c13_predictor", lambda: Table())
    monkeypatch.setattr(case_rank, "derive_identity", lambda _s: None)
    monkeypatch.setattr(case_rank._posterior, "score", fixed_score)
    result = case_rank.rank_problem(_butanone_problem(), tmp_path)
    assert result.order_by == "posterior"
    lead, second, third = result.candidates
    assert lead.smiles == "CCC(C)=O"
    assert second.posterior == 0.0 and third.posterior == 0.0
    # MAE alone would put the third candidate second
    assert second.mae > third.mae
    assert second.smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC1CCO1"))
