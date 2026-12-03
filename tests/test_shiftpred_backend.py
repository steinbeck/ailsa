"""shiftpred backend: resolver, loud failure, normalisation, LSD graph route, single path."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

from ailsa.lsd.analyzer import SolutionAtom, SolutionGraph
from ailsa.prediction import resolver as resolver_mod
from ailsa.prediction import shiftpred_backend as sb
from ailsa.prediction.predictor import C13Predictor
from ailsa.prediction.resolver import BACKENDS, resolve_c13_predictor
from ailsa.prediction.shiftpred_backend import (
    SHIFTPRED_PIN,
    ShiftpredPredictor,
    ShiftpredUnavailable,
    heavy_graph_from_solution,
)
from tests.conftest import requires_shiftpred

BUTANONE = "CC(=O)CC"
HAS_TORCH = importlib.util.find_spec("torch") is not None


def _shipped_table() -> Path | None:
    return resolver_mod._find_shipped_table()


def _butanone_solution() -> SolutionGraph:
    """Butan-2-one as an LSD solution: 1 CH3, 2 C=O, 3 CH2, 4 CH3, 5 O."""
    atoms = {
        1: SolutionAtom(1, "C", 3, [2], [1]),
        2: SolutionAtom(2, "C", 0, [1, 3, 5], [1, 1, 2]),
        3: SolutionAtom(3, "C", 2, [2, 4], [1, 1]),
        4: SolutionAtom(4, "C", 3, [3], [1]),
        5: SolutionAtom(5, "O", 0, [2], [2]),
    }
    return SolutionGraph(solution_number=1, atoms=atoms)


@requires_shiftpred
def test_default_is_fast_tier() -> None:
    p = resolve_c13_predictor()
    assert isinstance(p, ShiftpredPredictor)
    assert p.tier == "fast" and p.backend == "shiftpred-fast"


@requires_shiftpred
@pytest.mark.skipif(HAS_TORCH, reason="torch is installed")
def test_accurate_without_torch_is_loud() -> None:
    with pytest.raises(ShiftpredUnavailable, match="torch") as exc:
        resolve_c13_predictor(backend="shiftpred-accurate")
    assert "Fix:" in str(exc.value)


def test_unknown_backend_and_solvent_with_hose() -> None:
    with pytest.raises(ValueError) as exc:
        resolve_c13_predictor(backend="nope")
    for name in BACKENDS:
        assert name in str(exc.value)
    with pytest.raises(ValueError):
        resolve_c13_predictor(backend="hose", solvent="CDCl3")


@requires_shiftpred
def test_fast_tier_rejects_solvent() -> None:
    with pytest.raises(ValueError, match="no solvent"):
        resolve_c13_predictor(solvent="CDCl3")


def test_hose_on_explicit_request(monkeypatch: pytest.MonkeyPatch) -> None:
    table = _shipped_table()
    if table is None:
        pytest.skip("shipped HOSE table not present")
    assert isinstance(resolve_c13_predictor(backend="hose", table=table), C13Predictor)
    assert isinstance(resolve_c13_predictor(table=table), C13Predictor)


def test_no_fallback_when_shiftpred_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: Any, **_k: Any) -> None:
        raise AssertionError("HOSE path must not be reached")

    monkeypatch.setitem(sys.modules, "shiftpred", None)
    monkeypatch.setattr(C13Predictor, "from_database", boom)
    monkeypatch.setattr(C13Predictor, "from_table_file", boom)
    with pytest.raises(ShiftpredUnavailable) as exc:
        resolve_c13_predictor()
    assert "Fix:" in str(exc.value) and SHIFTPRED_PIN in str(exc.value)


@requires_shiftpred
def test_checksum_mismatch_names_file(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = dict(sb.MODEL_SHA256)
    bad["fast/table.spft"] = "0" * 64
    monkeypatch.setattr(sb, "MODEL_SHA256", bad)
    monkeypatch.setattr(sb, "_verified", {})
    with pytest.raises(ShiftpredUnavailable, match=r"fast/table\.spft"):
        ShiftpredPredictor("fast")


@requires_shiftpred
def test_fast_predict_from_smiles() -> None:
    res = ShiftpredPredictor("fast").predict_from_smiles(BUTANONE)
    assert res.carbon_count == 4 and res.success_count == 4
    assert max(p.shift for p in res.predictions) > 150
    for p in res.predictions:
        assert p.sigma is not None and p.sigma > 0
        assert isinstance(p.status, str) and p.status
        assert isinstance(p.support, int)
        assert p.hose_code is None and p.confidence is None and p.radius_used is None


@requires_shiftpred
def test_invalid_smiles_is_an_error() -> None:
    with pytest.raises(ValueError):
        ShiftpredPredictor("fast").predict_from_smiles("C(")


@requires_shiftpred
def test_graph_equals_smiles() -> None:
    pred = ShiftpredPredictor("fast")
    by_graph = pred.predict_graph(heavy_graph_from_solution(_butanone_solution()))
    by_smiles = {p.atom_index: p for p in pred.predict_from_smiles(BUTANONE).predictions}
    # LSD atom -> RDKit atom index of CC(=O)CC
    corr = {1: 0, 2: 1, 3: 3, 4: 4}
    assert set(by_graph) == set(corr)
    for lsd_atom, rd_idx in corr.items():
        assert by_graph[lsd_atom]["shift"] == pytest.approx(by_smiles[rd_idx].shift)
        assert by_graph[lsd_atom]["sigma"] == pytest.approx(by_smiles[rd_idx].sigma)


@requires_shiftpred
def test_backend_info_fields() -> None:
    info = sb.backend_info(ShiftpredPredictor("fast"))
    assert info["backend"] == "shiftpred-fast" and info["version"] == "1.2.0"
    assert info["model_sha256"] == sb.MODEL_SHA256["fast/table.spft"]
