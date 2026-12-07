"""Margin between rank 1 and rank 2 of a ranking.

The margin tells the analyst how far rank 1 stands from rank 2. A small gap is a near tie,
which the analyst reports instead of naming a single winner. No cutoff is built in: a fixed
ppm or posterior threshold has no measured basis.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def margin_block(
    log_evidence: Sequence[float | None],
    posteriors: Sequence[float | None],
    maes: Sequence[float],
    *,
    shiftpred: bool,
) -> dict[str, float | int] | None:
    """Margin between rank 1 and rank 2, inputs in final rank order (index 0 = rank 1).

    The gap is taken from the raw log evidence that decided the order, never from rounded
    posteriors. ``mae_gap`` is MAE(rank 2) - MAE(rank 1) and can be negative, because the
    order is the posterior order, not the MAE order. Returns None for the HOSE backend, for
    fewer than two candidates, and when rank 1 or rank 2 has no log evidence.
    """
    if not shiftpred or len(maes) < 2 or len(log_evidence) < 2 or len(posteriors) < 2:
        return None
    le1, le2 = log_evidence[0], log_evidence[1]
    p1, p2 = posteriors[0], posteriors[1]
    if le1 is None or le2 is None or p1 is None or p2 is None:
        return None
    return {
        "log_evidence_gap": round(le1 - le2, 4),
        "posterior_1": p1,
        "posterior_2": p2,
        "mae_gap": round(maes[1] - maes[0], 3),
        "n_candidates": len(maes),
    }


def margin_line(block: Mapping[str, float | int] | None) -> str:
    """One text line for the margin block."""
    if block is None:
        return "Margin rank 1 to 2: not available (fewer than two candidates or no posterior)"
    return (
        f"Margin rank 1 to 2: log evidence gap {block['log_evidence_gap']:g}, "
        f"posterior {block['posterior_1']:g} vs {block['posterior_2']:g}, "
        f"MAE gap {block['mae_gap']:g} ppm ({block['n_candidates']} candidates)"
    )
