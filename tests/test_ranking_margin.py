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
