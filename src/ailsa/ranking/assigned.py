"""Rank LSD solutions atom by atom against the observed 13C shifts.

LSD numbers the atoms of every solution as in its input file. The predicted shift of each
carbon can therefore be compared with the observed shift of that same atom instead of with
the nearest observed line. A wrong structure can then no longer borrow lines that belong to
other atoms, which makes the comparison much sharper, for example between regioisomers.

The observed shift of each carbon is read from the LSD input: from ``SHIX`` lines if there
are any, otherwise from the first number in the comment of its ``MULT`` line
(``MULT 1 C 2 0 ; 155.71 Cq``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from rdkit import Chem, RDLogger

from ailsa.lsd.analyzer import LSDSolutionAnalyzer, SolutionGraph
from ailsa.prediction.models import PredictionResult
from ailsa.prediction.shiftpred_backend import heavy_graph_from_solution
from ailsa.ranking.posterior import CarbonTerm, carbon_terms, load_params, order_indices, score

_SHIX = re.compile(r"^\s*SHIX\s+(\d+)\s+(-?\d+(?:\.\d+)?)", re.IGNORECASE | re.MULTILINE)
_MULT = re.compile(
    r"^\s*MULT\s+(\d+)\s+C\s+\d\s+\d\s*;\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE | re.MULTILINE
)
_DUPL1 = re.compile(r"^\s*DUPL\s+1\b", re.IGNORECASE | re.MULTILINE)
_MULT_ATOM = re.compile(r"^\s*MULT\s+(\d+)\s+([A-Za-z]{1,2})\s+\d+\s+(\d+)", re.MULTILINE)


class Predictor(Protocol):
    def predict_from_smiles(self, smiles: str) -> PredictionResult: ...


@dataclass
class AtomError:
    """One carbon: observed and predicted shift; error is predicted minus observed."""

    lsd_atom: int
    observed: float
    predicted: float
    error: float
    sigma: float | None = None
    status: str | None = None
    support: int | None = None


@dataclass
class AssignedCandidate:
    """One distinct structure with its best-fitting atom assignment."""

    rank: int
    smiles: str
    inchikey: str
    mae: float
    within_tolerance: int
    compared: int
    carbons: int
    max_error: float
    worst_atom: int
    source: str
    solution: int
    atoms: list[AtomError] = field(default_factory=list)
    posterior: float | None = None
    log_evidence: float | None = None


@dataclass
class AssignedRanking:
    total: int
    distinct: int
    skipped: int
    observed: dict[int, float]
    candidates: list[AssignedCandidate]
    warnings: list[str] = field(default_factory=list)
    order_by: str = "mae"  # "posterior" (shiftpred backend) or "mae" (HOSE backend)
    # Per candidate (by InChIKey): atom map, per-atom prediction basis, mapping status.
    # Kept apart from AssignedCandidate so the CLI JSON stays unchanged.
    details: dict[str, dict[str, Any]] = field(default_factory=dict)


def observed_shifts(lsd_text: str) -> dict[int, float]:
    """Observed 13C shift of each LSD carbon, from SHIX lines or the MULT comments."""
    shix = {int(a): float(s) for a, s in _SHIX.findall(lsd_text)}
    if shix:
        return shix
    return {int(a): float(s) for a, s in _MULT.findall(lsd_text) if -20.0 <= float(s) <= 260.0}


def _molecule(graph: SolutionGraph) -> tuple[Chem.Mol, str, list[int]] | None:
    """Sanitised molecule, canonical SMILES, and the LSD number of each SMILES atom in order."""
    mol = graph.to_rdkit_mol()
    if mol is None:
        return None
    lsd_of = [a.GetAtomMapNum() for a in mol.GetAtoms()]
    for a in mol.GetAtoms():
        a.SetAtomMapNum(0)
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        return None
    smiles = Chem.MolToSmiles(mol)
    order = [int(i) for i in mol.GetProp("_smilesAtomOutputOrder").strip("[],").split(",") if i]
    return mol, smiles, [lsd_of[i] for i in order]


def _mult_atoms(lsd_text: str) -> dict[int, tuple[str, int]]:
    """LSD atom number -> (element, hydrogen count) from the MULT lines."""
    return {int(n): (el, int(h)) for n, el, h in _MULT_ATOM.findall(lsd_text)}


def _atom_map(
    mol: Chem.Mol, lsd_order: list[int], mult: dict[int, tuple[str, int]]
) -> tuple[list[dict[str, Any]], str]:
    """Depiction atom (position in the canonical SMILES) -> LSD atom, with a sanity check.

    Element and implicit hydrogen count must agree with the atom's MULT line; otherwise the
    map is withheld ("unavailable") rather than guessed. Molecules carry no explicit H.
    """
    order = [int(i) for i in mol.GetProp("_smilesAtomOutputOrder").strip("[],").split(",") if i]
    entries: list[dict[str, Any]] = []
    for position, mol_index in enumerate(order):
        atom = mol.GetAtomWithIdx(mol_index)
        lsd = lsd_order[position]
        known = mult.get(lsd)
        if (
            known is None
            or known[0].upper() != atom.GetSymbol().upper()
            or known[1] != atom.GetTotalNumHs()
        ):
            return [], "unavailable"
        entries.append(
            {
                "depiction_index": position,
                "lsd_atom": lsd,
                "element": atom.GetSymbol(),
                "h_count": atom.GetTotalNumHs(),
            }
        )
    return entries, "ok"


def rank_assigned(
    lsd_files: list[Path], predictor: Predictor, tolerance: float = 3.0
) -> AssignedRanking:
    """Rank the solutions of one or more LSD runs; each run's ``.sol`` lies next to its input.

    With several inputs (per-family runs) the posterior uses one peak list of the carbons of
    all inputs, independent of their order: a peak keeps its H count only when every input
    agrees on it, and a shift the inputs disagree on is averaged (with a warning).

    Raises ValueError when an input names no observed shifts, FileNotFoundError when a
    ``.sol`` file is missing.
    """
    RDLogger.DisableLog("rdApp.*")  # type: ignore[attr-defined]
    use_graph = hasattr(predictor, "predict_graph")
    params = load_params(predictor) if use_graph else {}
    best: dict[str, AssignedCandidate] = {}
    details: dict[str, dict[str, Any]] = {}
    predicted: dict[str, PredictionResult] = {}
    by_position: dict[str, dict[int, dict[str, Any]]] = {}
    terms: dict[str, list[CarbonTerm] | None] = {}
    # Observed carbons over all inputs, collected as sets so that the merged peak list does
    # not depend on the order of the files: per-family runs differ exactly in the H counts.
    shifts_seen: dict[int, set[float]] = {}
    peak_h_seen: dict[int, set[int | None]] = {}
    warnings: list[str] = []
    total = skipped = 0
    for lsd_file in lsd_files:
        text = lsd_file.read_text(errors="replace")
        mult = _mult_atoms(text)
        # a SHIX line of another element is not a 13C peak
        observed = {
            n: s
            for n, s in observed_shifts(text).items()
            if mult.get(n, ("C", None))[0].upper() == "C"
        }
        if not observed:
            raise ValueError(
                f"{lsd_file}: no observed 13C shifts (write SHIX lines, or the shift first in "
                "each carbon's MULT comment, e.g. 'MULT 1 C 2 0 ; 155.71')"
            )
        if not _DUPL1.search(text):
            warnings.append(
                f"{lsd_file.name}: no DUPL 1, so LSD kept only one atom assignment per structure; "
                "add DUPL 1 to compare every assignment"
            )
        for n, shift in observed.items():
            shifts_seen.setdefault(n, set()).add(shift)
            peak_h_seen.setdefault(n, set()).add(mult[n][1] if n in mult else None)
        sol = lsd_file.with_suffix(".sol")
        if not sol.exists():
            raise FileNotFoundError(f"{sol} not found (run LSD on {lsd_file.name} first)")
        for number, graph in enumerate(LSDSolutionAnalyzer.parse_sol_file(sol), start=1):
            total += 1
            parsed = _molecule(graph)
            if parsed is None:
                skipped += 1
                continue
            mol, smiles, lsd_order = parsed
            out_order = mol.GetProp("_smilesAtomOutputOrder").strip("[],").split(",")
            order = [int(i) for i in out_order if i]
            if use_graph:
                if smiles not in by_position:  # one structure, many assignments: predict once
                    out = predictor.predict_graph(heavy_graph_from_solution(graph))  # type: ignore[attr-defined]
                    by_position[smiles] = {
                        pos: out[lsd] for pos, lsd in enumerate(lsd_order) if lsd in out
                    }
                pos_pred = by_position[smiles]
                errors = [
                    AtomError(
                        lsd,
                        observed[lsd],
                        round(pos_pred[pos]["shift"], 2),
                        round(pos_pred[pos]["shift"] - observed[lsd], 2),
                        sigma=round(pos_pred[pos]["sigma"], 3),
                        status=pos_pred[pos]["status"],
                        support=pos_pred[pos]["support"],
                    )
                    for pos, lsd in enumerate(lsd_order)
                    if pos in pos_pred and lsd in observed
                ]
            else:
                if smiles not in predicted:
                    predicted[smiles] = predictor.predict_from_smiles(smiles)
                errors = [
                    AtomError(
                        lsd, observed[lsd], round(p.shift, 2), round(p.shift - observed[lsd], 2)
                    )
                    for p in predicted[smiles].predictions
                    if (lsd := lsd_order[p.atom_index]) in observed
                ]
            if not errors:
                skipped += 1
                continue
            mae = sum(abs(e.error) for e in errors) / len(errors)
            worst = max(errors, key=lambda e: abs(e.error))
            key = Chem.MolToInchiKey(mol) or smiles  # type: ignore[no-untyped-call]
            cand = AssignedCandidate(
                rank=0,
                smiles=smiles,
                inchikey=key,
                mae=round(mae, 3),
                within_tolerance=sum(1 for e in errors if abs(e.error) <= tolerance),
                compared=len(errors),
                carbons=sum(1 for a in mol.GetAtoms() if a.GetSymbol() == "C"),
                max_error=round(abs(worst.error), 2),
                worst_atom=worst.lsd_atom,
                source=lsd_file.name if len(lsd_files) == 1 else str(lsd_file),
                solution=number,
                atoms=sorted(errors, key=lambda e: e.lsd_atom),
            )
            old = best.get(key)
            if old is None or cand.mae < old.mae:
                best[key] = cand
                if use_graph and (old is None or old.smiles != smiles):
                    # The posterior terms belong to the structure shown: mobile-H tautomers
                    # share one InChIKey but get different predictions.
                    terms[key] = carbon_terms(
                        mol, {order[pos]: v for pos, v in by_position[smiles].items()}, params
                    )
                atom_map, status = _atom_map(mol, lsd_order, mult)
                if use_graph:
                    basis: dict[int, dict[str, Any]] = {
                        lsd_order[pos]: {
                            "sigma": by_position[smiles][pos]["sigma"],
                            "status": by_position[smiles][pos]["status"],
                            "support": by_position[smiles][pos]["support"],
                        }
                        for pos in by_position[smiles]
                        if lsd_order[pos] in observed
                    }
                else:
                    basis = {
                        lsd_order[p.atom_index]: {
                            "hose_code": p.hose_code,
                            "radius_used": p.radius_used,
                            "match_count": p.match_count,
                            "std_dev": p.std_dev,
                            "min_shift": p.min_shift,
                            "max_shift": p.max_shift,
                            "confidence": p.confidence,
                        }
                        for p in predicted[smiles].predictions
                        if lsd_order[p.atom_index] in observed
                    }
                details[key] = {
                    "atom_map": atom_map,
                    "mapping_status": status,
                    "basis": basis,
                }
    observed_all: dict[int, float] = {}
    peak_h: dict[int, int | None] = {}
    for n in sorted(shifts_seen):
        shifts = shifts_seen[n]
        hs = peak_h_seen[n]
        if len(shifts) > 1:
            warnings.append(
                f"LSD atom {n}: the inputs give different observed shifts "
                f"({', '.join(f'{s:g}' for s in sorted(shifts))}); the posterior uses their mean "
                "and no H count for this peak"
            )
        observed_all[n] = (
            next(iter(shifts)) if len(shifts) == 1 else round(sum(shifts) / len(shifts), 4)
        )
        # One H count only where every input agrees on it (and on the shift); otherwise None,
        # which sends every candidate through the same assignment instead of favouring the
        # family whose file happened to come last.
        peak_h[n] = next(iter(hs)) if len(hs) == 1 and len(shifts) == 1 else None
    if use_graph and best:
        keys = list(best)
        peaks = [(observed_all[n], peak_h[n]) for n in sorted(observed_all)]
        post, loge = score(peaks, [terms[k] for k in keys], params)
        for k, p_, le in zip(keys, post, loge, strict=True):
            best[k].posterior = round(p_, 6)
            best[k].log_evidence = round(le, 3)
        idx = order_indices(loge, [best[k].mae for k in keys], keys)
        ranked = [best[keys[i]] for i in idx]
        order_by = "posterior"
    else:
        ranked = sorted(best.values(), key=lambda c: (c.mae, -c.within_tolerance, c.max_error))
        order_by = "mae"
    for i, cand in enumerate(ranked, start=1):
        cand.rank = i
    return AssignedRanking(
        total=total,
        distinct=len(ranked),
        skipped=skipped,
        observed=dict(sorted(observed_all.items())),
        candidates=ranked,
        warnings=warnings,
        order_by=order_by,
        details=details,
    )
