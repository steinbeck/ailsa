"""Rank-1/rank-2 margin of the ranking outputs."""

from __future__ import annotations

from ailsa.ranking.margin import margin_block, margin_line


def test_two_candidates() -> None:
    block = margin_block([-10.0, -12.5], [0.92, 0.08], [1.2, 0.9], shiftpred=True)
    assert block == {
        "log_evidence_gap": 2.5,
        "posterior_1": 0.92,
        "posterior_2": 0.08,
        "mae_gap": -0.3,
        "n_candidates": 2,
    }


def test_one_candidate_is_none() -> None:
    assert margin_block([-10.0], [1.0], [1.2], shiftpred=True) is None


def test_not_shiftpred_is_none() -> None:
    assert margin_block([-10.0, -12.5], [0.9, 0.1], [1.2, 0.9], shiftpred=False) is None


def test_missing_evidence_is_none() -> None:
    assert margin_block([-10.0, None], [0.9, None], [1.2, 0.9], shiftpred=True) is None
    assert margin_block([None, -10.0], [None, 0.9], [1.2, 0.9], shiftpred=True) is None


def test_gap_comes_from_raw_evidence_not_posteriors() -> None:
    # identical rounded posteriors, distinct raw evidence
    block = margin_block([-10.0, -310.0], [1.0, 0.0], [1.0, 1.0], shiftpred=True)
    assert block is not None
    assert block["log_evidence_gap"] == 300.0
    near = margin_block([-10.00004, -10.00001], [0.5, 0.5], [1.0, 1.0], shiftpred=True)
    assert near is not None
    assert abs(near["log_evidence_gap"]) < 1e-3


def test_margin_line_forms() -> None:
    block = margin_block([-10.0, -12.5], [0.92, 0.08], [1.2, 0.9], shiftpred=True)
    line = margin_line(block)
    assert line.startswith("Margin rank 1 to 2: log evidence gap 2.5")
    assert "0.92 vs 0.08" in line and "MAE gap -0.3 ppm (2 candidates)" in line
    assert margin_line(None) == (
        "Margin rank 1 to 2: not available (fewer than two candidates or no posterior)"
    )


# --- CLI outputs ------------------------------------------------------------------------------

import json  # noqa: E402
from pathlib import Path  # noqa: E402

from click.testing import CliRunner  # noqa: E402

from ailsa.cli.lsd import lsd  # noqa: E402
from ailsa.ranking.models import RankedSolution, RankingResult  # noqa: E402

MARGIN_KEYS = {"log_evidence_gap", "posterior_1", "posterior_2", "mae_gap", "n_candidates"}


class _FakeShiftpred:
    scoring_path = "x"
    backend = "shiftpred-fast"
    version = "1.2.0"
    tier = "fast"
    model_sha256 = "m"
    scoring_sha256 = "s"
    solvent = None


def _solutions(n: int, shiftpred: bool) -> list[RankedSolution]:
    data = [("CCO", 1.2, 0.92, -10.0), ("CCC", 0.9, 0.08, -12.5)][:n]
    return [
        RankedSolution(
            solution_index=i + 1, smiles=s, mae=m, matched_count=2, total_carbons=2,
            prediction_rate=1.0, assignments=[],
            posterior=p if shiftpred else None, log_evidence=le if shiftpred else None,
        )
        for i, (s, m, p, le) in enumerate(data)
    ]


def _run_nearest(monkeypatch, tmp_path: Path, n: int, shiftpred: bool, fmt: str):
    import ailsa.cli.lsd as cli

    predictor = _FakeShiftpred() if shiftpred else object()
    sols = _solutions(n, shiftpred)

    class _Ranker:
        def __init__(self, *a, **kw) -> None:
            pass

        def rank(self, *a, **kw) -> RankingResult:
            return RankingResult(
                solutions=sols, experimental_shifts=[18.3, 58.1], total_solutions=n,
                ranked_count=n, skipped_count=0, tolerance=3.0,
                order_by="posterior" if shiftpred else "mae",
            )

    monkeypatch.setattr(cli, "resolve_c13_predictor", lambda **kw: predictor)
    monkeypatch.setattr(cli, "SolutionRanker", _Ranker)
    f = tmp_path / "s.smi"
    f.write_text("CCO\nCCC\n")
    return CliRunner().invoke(lsd, ["rank", str(f), "--shifts", "18.3,58.1", "--format", fmt])


def test_nearest_json_margin(monkeypatch, tmp_path: Path) -> None:
    out = _run_nearest(monkeypatch, tmp_path, 2, True, "json")
    assert out.exit_code == 0, out.output
    d = json.loads(out.output)
    assert set(d["margin"]) == MARGIN_KEYS and d["margin"]["log_evidence_gap"] == 2.5
    assert "quality" in d["solutions"][0]


def test_nearest_json_margin_single_and_hose(monkeypatch, tmp_path: Path) -> None:
    d = json.loads(_run_nearest(monkeypatch, tmp_path, 1, True, "json").output)
    assert "margin" in d and d["margin"] is None
    d = json.loads(_run_nearest(monkeypatch, tmp_path, 2, False, "json").output)
    assert "margin" in d and d["margin"] is None


def test_nearest_text_margin_line(monkeypatch, tmp_path: Path) -> None:
    out = _run_nearest(monkeypatch, tmp_path, 2, True, "text")
    assert out.exit_code == 0, out.output
    assert "Margin rank 1 to 2: log evidence gap 2.5" in out.output


def _assigned(monkeypatch, tmp_path: Path, n: int, shiftpred: bool, fmt: str):
    from tests.test_ranking_assigned import _fake_assigned  # type: ignore[import-not-found]

    import ailsa.cli.lsd as cli
    import ailsa.ranking.assigned as ra

    def fake(*a, **kw):
        res = _fake_assigned(shiftpred)
        res.candidates = res.candidates[:n]
        return res

    monkeypatch.setattr(cli, "resolve_c13_predictor", lambda **kw: _FakeShiftpred() if shiftpred else object())
    monkeypatch.setattr(ra, "rank_assigned", fake)
    monkeypatch.setattr(cli, "_record_assigned", lambda *a, **kw: None)
    f = tmp_path / "x.lsd"
    f.write_text("MULT 1 C 3 3\n")
    return CliRunner().invoke(lsd, ["rank", "--assigned", str(f), "--format", fmt])


def test_assigned_json_margin(monkeypatch, tmp_path: Path) -> None:
    d = json.loads(_assigned(monkeypatch, tmp_path, 2, True, "json").output)
    assert set(d["margin"]) == MARGIN_KEYS
    assert d["margin"]["log_evidence_gap"] == 1.5 and d["margin"]["n_candidates"] == 2
    assert d["margin"]["mae_gap"] == -0.5


def test_assigned_json_margin_null_cases(monkeypatch, tmp_path: Path) -> None:
    assert json.loads(_assigned(monkeypatch, tmp_path, 1, True, "json").output)["margin"] is None
    assert json.loads(_assigned(monkeypatch, tmp_path, 2, False, "json").output)["margin"] is None


def test_assigned_text_margin_line(monkeypatch, tmp_path: Path) -> None:
    out = _assigned(monkeypatch, tmp_path, 2, True, "text")
    assert "Margin rank 1 to 2:" in out.output
