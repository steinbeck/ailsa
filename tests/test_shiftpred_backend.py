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
from tests.conftest import requires_hosegen, requires_shiftpred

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


@pytest.mark.parametrize(
    ("given", "name"),
    [("CDCl3", "CDCl3"), ("cdcl3", "CDCl3"), ("MeOD", "CD3OD"), ("methanol-d4", "CD3OD"),
     ("DMSO-d6", "DMSO"), (" acetone-d6 ", "Acetone"), ("pyridine-d5", "Pyr"),
     ("H2O+D2O", "D2O"), (None, None), ("", None), ("unknown", None)],
)
def test_solvent_spellings_normalised(given: str | None, name: str | None) -> None:
    assert sb.normalise_solvent(given) == name


def test_unknown_solvent_refused_with_fix() -> None:
    with pytest.raises(ValueError, match="Fix:") as exc:
        sb.normalise_solvent("THF")
    assert "CD3OD" in str(exc.value)
    assert sb.normalise_solvent("THF", strict=False) is None
    # refused before shiftpred or torch is touched
    with pytest.raises(ValueError, match="does not know the solvent"):
        resolve_c13_predictor(backend="shiftpred-accurate", solvent="cdcl4")


@requires_shiftpred
def test_solvent_names_match_shiftpred() -> None:
    from shiftpred.featurize import SOLVENTS

    assert tuple(SOLVENTS[:-1]) == sb.SOLVENT_NAMES


@requires_hosegen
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
@pytest.mark.parametrize("tier", ["fast", "accurate"])
def test_scoring_file_is_checksum_pinned(monkeypatch: pytest.MonkeyPatch, tier: str) -> None:
    import shiftpred

    rel = f"{tier}/scoring.json"
    assert rel in sb._TIER_FILES[tier]
    assert sb.verify_models(tier, shiftpred.MODEL_DIR)[rel] == sb.MODEL_SHA256[rel]
    bad = {**sb.MODEL_SHA256, rel: "0" * 64}
    monkeypatch.setattr(sb, "MODEL_SHA256", bad)
    monkeypatch.setattr(sb, "_verified", {})
    with pytest.raises(ShiftpredUnavailable, match=rel.replace(".", r"\.")) as exc:
        sb.verify_models(tier, shiftpred.MODEL_DIR)
    assert "Fix:" in str(exc.value)


def test_missing_scoring_file_is_loud(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import hashlib

    (tmp_path / "fast").mkdir()
    (tmp_path / "fast" / "table.spft").write_bytes(b"")
    empty = hashlib.sha256(b"").hexdigest()
    monkeypatch.setattr(sb, "MODEL_SHA256", {**sb.MODEL_SHA256, "fast/table.spft": empty})
    monkeypatch.setattr(sb, "_verified", {})
    with pytest.raises(ShiftpredUnavailable, match=r"fast/scoring\.json is missing") as exc:
        sb.verify_models("fast", str(tmp_path))
    assert "Fix:" in str(exc.value)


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


# ---------------------------------------------------------------------------- CLI

BUTANONE_LSD = """\
MULT 1 C 3 3 ; 29.4 CH3
MULT 2 C 2 0 ; 209.3 C=O
MULT 3 C 3 2 ; 36.9 CH2
MULT 4 C 3 3 ; 7.9 CH3
MULT 5 O 2 0 ; carbonyl O
HSQC 1 1
HSQC 3 3
HSQC 4 4
BOND 2 5
DUPL 1
"""


def _invoke(group: Any, args: list[str]) -> Any:
    from click.testing import CliRunner

    return CliRunner().invoke(group, args)


@requires_shiftpred
def test_cli_predict_default_is_shiftpred_fast() -> None:
    import json

    from ailsa.cli import cli

    out = _invoke(cli, ["predict", "c13", BUTANONE, "--format", "json"])
    assert out.exit_code == 0, out.output
    data = json.loads(out.stdout)
    assert data["backend"] == "shiftpred-fast" and data["tier"] == "fast"
    assert data["shiftpred_version"] == "1.2.0"
    for p in data["predictions"]:
        assert {"atom_index", "shift", "sigma", "status", "support"} <= set(p)


@requires_shiftpred
def test_cli_predict_text_has_sigma_status_and_summary() -> None:
    from ailsa.cli import cli

    out = _invoke(cli, ["predict", "c13", BUTANONE])
    assert out.exit_code == 0, out.output
    assert "Sigma" in out.stdout and "Status" in out.stdout
    assert out.stdout.strip().splitlines()[-1].split()[0] == "4"


@requires_hosegen
def test_cli_predict_hose_keeps_keys_and_announces_db_table() -> None:
    import json

    from ailsa.cli import cli

    table = _shipped_table()
    if table is None:
        pytest.skip("shipped HOSE table not present")
    out = _invoke(cli, ["predict", "c13", BUTANONE, "--table", str(table), "--format", "json"])
    assert out.exit_code == 0, out.output
    assert out.stderr.count("HOSE backend") == 1
    first = json.loads(out.stdout)["predictions"][0]
    assert {"atom_index", "shift", "confidence", "radius_used", "match_count", "std_dev"} <= set(
        first
    )
    explicit = _invoke(
        cli,
        ["predict", "c13", BUTANONE, "--backend", "hose", "--table", str(table), "--format",
         "json"],
    )
    assert explicit.exit_code == 0 and "HOSE backend" not in explicit.stderr


def test_cli_blocked_shiftpred_exits_1_with_fix(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from ailsa.cli import cli
    from ailsa.cli.lsd import lsd

    monkeypatch.setitem(sys.modules, "shiftpred", None)
    out = _invoke(cli, ["predict", "c13", "CCO"])
    assert out.exit_code == 1 and "Fix:" in out.stderr
    lsd_file = tmp_path / "compound.lsd"
    lsd_file.write_text(BUTANONE_LSD)
    out = _invoke(lsd, ["rank", "--assigned", str(lsd_file)])
    assert out.exit_code == 1 and "Fix:" in out.stderr


@requires_shiftpred
def test_single_path_predict_equals_rank(tmp_path: Path) -> None:
    """predict c13 and lsd rank --assigned report identical per-carbon shifts."""
    import json

    from ailsa.cli import cli
    from ailsa.cli.lsd import lsd
    from ailsa.lsd import LSDRunner

    if not LSDRunner.is_available():
        pytest.skip("LSD not installed")
    lsd_file = tmp_path / "compound.lsd"
    lsd_file.write_text(BUTANONE_LSD)
    run = LSDRunner().run_file(lsd_file, output_dir=tmp_path)
    assert run.solution_count >= 1, run.stderr

    ranked = _invoke(lsd, ["rank", "--assigned", str(lsd_file), "--format", "json"])
    assert ranked.exit_code == 0, ranked.output
    cand = json.loads(ranked.stdout)["candidates"][0]
    pred = _invoke(cli, ["predict", "c13", cand["smiles"], "--format", "json"])
    assert pred.exit_code == 0, pred.output
    from_predict = sorted(round(p["shift"], 2) for p in json.loads(pred.stdout)["predictions"])
    from_rank = sorted(round(a["predicted"], 2) for a in cand["atoms"])
    assert from_predict == from_rank
