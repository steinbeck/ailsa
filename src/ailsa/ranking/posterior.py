"""Posterior ordering of candidate structures with shiftpred's scoring.

The order of a ranking comes from ``shiftpred.scoring.rank_candidates`` with the scoring
parameters of the tier that predicted (``scoring.json`` next to the model: the fast tier uses
nu 2 and norm "sum", the accurate tier nu 10 and norm "sqrt"). The parameters are never refit
and never taken from the no-argument loader, which would load the accurate file for a fast
prediction. shiftpred and RDKit are imported inside functions.
"""

from __future__ import annotations

from typing import Any

_params_cache: dict[str, dict[str, Any]] = {}

# One carbon of a candidate: (mu, sigma_model, n_H, sigma_class), as rank_candidates expects.
CarbonTerm = tuple[float, float, int | None, float]


def is_shiftpred(predictor: Any) -> bool:
    """True when ``predictor`` is a shiftpred backend (it carries the tier's scoring file)."""
    return getattr(predictor, "scoring_path", None) is not None


def load_params(predictor: Any) -> dict[str, Any]:
    """Scoring parameters of the predicting tier, loaded from its own scoring.json."""
    path = getattr(predictor, "scoring_path", None)
    if not path:
        raise ValueError("predictor has no scoring_path: posterior ordering needs shiftpred")
    cached = _params_cache.get(path)
    if cached is None:
        import shiftpred

        cached = dict(shiftpred.scoring_params(path))
        _params_cache[path] = cached
    return cached


def carbon_terms(
    mol: Any,
    predictions: dict[int, dict[str, Any]],
    params: dict[str, Any],
    rdkit_index_of: dict[int, int] | None = None,
) -> list[CarbonTerm] | None:
    """Scoring terms for every carbon of a sanitised molecule, or None if one is missing.

    ``predictions`` maps an id to ``{"shift", "sigma", ...}``. With ``rdkit_index_of`` (id ->
    RDKit atom index) the ids are LSD numbers; without it they are RDKit atom indices.
    """
    from shiftpred.chem import carbon_class

    class_sigma = params["class_sigma"]
    id_of = {v: k for k, v in rdkit_index_of.items()} if rdkit_index_of else None
    terms: list[CarbonTerm] = []
    for atom in mol.GetAtoms():
        if atom.GetSymbol() != "C":
            continue
        key = id_of.get(atom.GetIdx()) if id_of is not None else atom.GetIdx()
        pred = predictions.get(key) if key is not None else None
        if pred is None or pred.get("shift") is None:
            return None
        sc = class_sigma.get(carbon_class(atom), class_sigma["_all"])
        terms.append((float(pred["shift"]), float(pred["sigma"]), atom.GetTotalNumHs(), float(sc)))
    return terms or None


def score(
    peaks: list[tuple[float, int | None]],
    candidates: list[list[CarbonTerm] | None],
    params: dict[str, Any],
) -> tuple[list[float], list[float]]:
    """Posterior and log evidence per candidate (None candidates get the unparsable score)."""
    from shiftpred.scoring import rank_candidates

    posterior, log_evidence = rank_candidates(peaks, candidates, params)
    return [float(x) for x in posterior], [float(x) for x in log_evidence]


def order_indices(log_evidence: list[float], maes: list[float], keys: list[str]) -> list[int]:
    """Indices in posterior order: log evidence (descending), then MAE, then key.

    The posterior is a softmax of log evidence / T (T > 0), so ordering by the raw log evidence
    gives the posterior order exactly. Callers pass the raw values from ``score``, never the
    rounded posterior stored for display: rounding (or underflow) turns the dominated tail into
    ties that MAE would then decide.
    """
    return sorted(range(len(log_evidence)), key=lambda i: (-log_evidence[i], maes[i], keys[i]))
