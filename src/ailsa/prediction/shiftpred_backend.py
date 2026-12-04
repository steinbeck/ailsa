"""shiftpred backend for 13C shift prediction (fast and accurate tier).

Wraps the shiftpred package (heavy-atom graphs with explicit H counts, licence-clean training data)
behind the same surface the ranking code uses for the HOSE predictor
(``predict_from_smiles`` returning a :class:`PredictionResult`).

Library code: no click output, no import of ``ailsa.cli``. Standard library only at module level;
``shiftpred``, RDKit and torch are imported inside functions so ``import ailsa`` stays light.

There is no fallback. Every way shiftpred can be unusable (not importable, wrong version, a model
file whose sha256 differs from the pinned value, torch missing for the accurate tier) raises
:class:`ShiftpredUnavailable` with a ``Fix:`` line; the caller decides, nobody substitutes another
predictor.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

from ailsa.record.fsutil import sha256_file

from .models import PredictedShift, PredictionResult

if TYPE_CHECKING:
    from ailsa.lsd.analyzer import SolutionGraph

SHIFTPRED_PIN = "shiftpred[rdkit] @ git+https://github.com/steinbeck/shiftpred@v1.2.0"
EXPECTED_VERSION = "1.2.0"

# sha256 of the model files of shiftpred 1.2.0 (tag v1.2.0, commit 66dcb4a9f595). The two
# scoring.json files carry the posterior parameters (kappa, nu, T, norm, class sigmas) that
# order every ranking, so they are pinned like the models.
MODEL_SHA256: dict[str, str] = {
    "accurate/model.pt": "421b0cd8bfc7bf66f63dc845c5f91f0e52449d23dc100c27a47ee91110ec59d7",
    "accurate/support.spft": "2e112a721eed0ddf6afb967246acbb23c9d1c03eed54108c26bf429b9c7a6339",
    "accurate/conformal.json": "09ea02019efb5ef17a1b8b0623a751ef542ba35131789b40f7cc9afe32036445",
    "accurate/scoring.json": "86eb41934a60825d6c766c71105a29332bfd550fbff367058fdc5dff5c77dc3f",
    "fast/table.spft": "8528e482bbdd4371bef990e309f6b79f948c83211b22b524246b01f22943cb8c",
    "fast/scoring.json": "d1f0c1bd3fa2cbd8a83593a01a7ff0e6aa03a110676c03fb39c46cc153efc8fe",
}
TIERS = ("fast", "accurate")

_TIER_FILES = {
    "fast": ("fast/table.spft", "fast/scoring.json"),
    "accurate": (
        "accurate/model.pt",
        "accurate/support.spft",
        "accurate/conformal.json",
        "accurate/scoring.json",
    ),
}
_FIX_INSTALL = f'Fix: uv pip install "{SHIFTPRED_PIN}"'
_FIX_TORCH = (
    "Fix: install torch (CPU) from https://download.pytorch.org/whl/cpu, see docs/INSTALLATION.md"
)

_verified: dict[tuple[str, str], dict[str, str]] = {}

# shiftpred's solvent names (shiftpred.featurize.SOLVENTS without its catch-all "other").
# shiftpred matches them case-sensitively and turns any other spelling into "other", which
# carries no solvent information; so every spelling is normalised here, and unknown ones are
# refused rather than passed on.
SOLVENT_NAMES = ("CDCl3", "CD3OD", "DMSO", "C6D6", "Acetone", "CD3CN", "CD2Cl2", "Pyr", "D2O")
_SOLVENT_ALIASES: dict[str, str] = {
    **{name.lower(): name for name in SOLVENT_NAMES},
    "chloroform": "CDCl3",
    "chloroform-d": "CDCl3",
    "meod": "CD3OD",
    "methanol": "CD3OD",
    "methanol-d4": "CD3OD",
    "dmso-d6": "DMSO",
    "benzene": "C6D6",
    "benzene-d6": "C6D6",
    "acetone-d6": "Acetone",
    "acetonitrile": "CD3CN",
    "acetonitrile-d3": "CD3CN",
    "dichloromethane": "CD2Cl2",
    "dichloromethane-d2": "CD2Cl2",
    "pyridine": "Pyr",
    "pyridine-d5": "Pyr",
    "c5d5n": "Pyr",
    "water": "D2O",
    "h2o+d2o": "D2O",
    "d2o+h2o": "D2O",
}
_UNKNOWN_SOLVENT = {"", "unknown", "none", "n/a", "na", "-", "?"}


class ShiftpredUnavailable(RuntimeError):
    """shiftpred cannot be used as requested; the message ends with a ``Fix:`` line."""


def normalise_solvent(solvent: str | None, *, strict: bool = True) -> str | None:
    """shiftpred's name for ``solvent``; None when it is not given or marked unknown.

    Spellings are matched case-insensitively against shiftpred's names and common aliases
    (``MeOD`` and ``methanol-d4`` -> ``CD3OD``, ``DMSO-d6`` -> ``DMSO``, ...). A solvent shiftpred
    does not know raises ValueError with a ``Fix:`` line, or gives None (unknown) with
    ``strict=False``.
    """
    if solvent is None:
        return None
    key = solvent.strip().lower()
    if key in _UNKNOWN_SOLVENT:
        return None
    name = _SOLVENT_ALIASES.get(key)
    if name is None and strict:
        raise ValueError(
            f"shiftpred does not know the solvent {solvent!r}.\n"
            f"Fix: use one of {', '.join(SOLVENT_NAMES)} (MeOD, DMSO-d6 and similar spellings "
            "are accepted), or omit --solvent when the solvent is unknown or not in this list"
        )
    return name


def _import_shiftpred() -> Any:
    try:
        import shiftpred
    except ImportError as exc:  # also covers sys.modules["shiftpred"] = None
        raise ShiftpredUnavailable(f"shiftpred is not installed ({exc}).\n{_FIX_INSTALL}") from exc
    found = getattr(shiftpred, "__version__", "unknown")
    if found != EXPECTED_VERSION:
        raise ShiftpredUnavailable(
            f"shiftpred {found} is installed, AILSA needs {EXPECTED_VERSION}.\n{_FIX_INSTALL}"
        )
    return shiftpred


def verify_models(tier: str, model_dir: str | None = None) -> dict[str, str]:
    """Check the model files of ``tier`` against the pinned sha256 values (cached per process)."""
    if tier not in TIERS:
        raise ValueError(f"unknown shiftpred tier {tier!r}; choose from {', '.join(TIERS)}")
    if model_dir is None:
        model_dir = _import_shiftpred().MODEL_DIR
    key = (tier, str(model_dir))
    cached = _verified.get(key)
    if cached is not None:
        return cached
    found: dict[str, str] = {}
    for rel in _TIER_FILES[tier]:
        path = os.path.join(str(model_dir), rel)
        if not os.path.isfile(path):
            raise ShiftpredUnavailable(f"shiftpred model file {rel} is missing.\n{_FIX_INSTALL}")
        digest = sha256_file(path)
        if digest != MODEL_SHA256[rel]:
            raise ShiftpredUnavailable(
                f"shiftpred model file {rel} has sha256 {digest}, expected {MODEL_SHA256[rel]}.\n"
                f"{_FIX_INSTALL}"
            )
        found[rel] = digest
    _verified[key] = found
    return found


class ShiftpredPredictor:
    """13C predictor backed by shiftpred (``tier`` ``"fast"`` or ``"accurate"``)."""

    def __init__(self, tier: str = "fast", solvent: str | None = None) -> None:
        if tier not in TIERS:
            raise ValueError(f"unknown shiftpred tier {tier!r}; choose from {', '.join(TIERS)}")
        solvent = normalise_solvent(solvent)
        if solvent is not None and tier == "fast":
            raise ValueError(
                "the fast tier has no solvent input; use --backend shiftpred-accurate"
            )
        sp = _import_shiftpred()
        hashes = verify_models(tier, sp.MODEL_DIR)
        if tier == "accurate":
            from shiftpred.featurize import SOLVENTS

            if tuple(SOLVENTS[:-1]) != SOLVENT_NAMES:
                raise ShiftpredUnavailable(
                    f"shiftpred's solvent list {SOLVENTS} differs from the one AILSA maps to "
                    f"{SOLVENT_NAMES}.\n{_FIX_INSTALL}"
                )
        self.tier = tier
        self.backend = f"shiftpred-{tier}"
        self.version: str = sp.__version__
        self.solvent = solvent
        self.model_sha256: str = (
            hashes["fast/table.spft"] if tier == "fast" else hashes["accurate/model.pt"]
        )
        # verified above against the pinned checksum (a missing file has already failed)
        self.scoring_path = os.path.join(sp.MODEL_DIR, tier, "scoring.json")
        self.scoring_sha256: str = hashes[f"{tier}/scoring.json"]
        try:
            self._model = sp.load_fast() if tier == "fast" else sp.load_accurate()
        except ImportError as exc:
            raise ShiftpredUnavailable(
                f"the accurate tier needs torch ({exc}).\n{_FIX_TORCH}"
            ) from exc

    # ------------------------------------------------------------------ graph level

    def predict_graph(self, graph: Any) -> dict[Any, dict[str, Any]]:
        """Predict every carbon of a HeavyGraph; keys are the graph ids.

        Both tiers are normalised to ``shift`` (ppm), ``sigma`` (ppm), ``status``, ``support``.
        """
        if self.tier == "fast":
            raw = self._model.predict(graph)
            return {
                i: {
                    "shift": r["shift_cppm"] / 100.0,
                    "sigma": r["sigma_cppm"] / 100.0,
                    "status": r["status"],
                    "support": int(r["radius"]),
                }
                for i, r in raw.items()
            }
        res = self._model.predict_many([graph], [self.solvent])[0]
        return {
            i: {
                "shift": float(r["shift"]),
                "sigma": float(r["sigma"]),
                "status": str(r["status"]),
                "support": int(r["support"]),
            }
            for i, r in res.items()
        }

    # ------------------------------------------------------------------ molecule level

    def predict_from_mol(self, mol: Any, smiles: str = "") -> PredictionResult:
        """Predict from an RDKit molecule; ``atom_index`` is the RDKit atom index."""
        from shiftpred.graph import HeavyGraph

        graph = HeavyGraph.from_rdkit(mol)
        out = self.predict_graph(graph)
        preds = [
            PredictedShift(
                atom_index=int(i),
                shift=v["shift"],
                sigma=v["sigma"],
                status=v["status"],
                support=v["support"],
            )
            for i, v in sorted(out.items())
        ]
        carbons = sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 6)
        return PredictionResult(
            smiles=smiles, predictions=preds, carbon_count=carbons, success_count=len(preds)
        )

    def predict_from_smiles(self, smiles: str) -> PredictionResult:
        """Predict from SMILES (implicit hydrogens, as everywhere in AILSA)."""
        from rdkit import Chem

        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            raise ValueError(f"invalid SMILES: {smiles!r}")
        return self.predict_from_mol(mol, smiles=smiles)


def heavy_graph_from_solution(graph: SolutionGraph) -> Any:
    """HeavyGraph built from an LSD solution (ids = LSD atom numbers, H counts from LSD)."""
    from shiftpred.graph import HeavyGraph

    ids = sorted(graph.atoms)
    pos = {a: k for k, a in enumerate(ids)}
    elements = [graph.atoms[a].element for a in ids]
    hcounts = [graph.atoms[a].h_count for a in ids]
    seen: set[tuple[int, int]] = set()
    bonds: list[tuple[int, int, int]] = []
    for a in ids:
        atom = graph.atoms[a]
        for k, nb in enumerate(atom.neighbors):
            if nb not in pos:
                continue
            key = (min(a, nb), max(a, nb))
            if key in seen:
                continue
            seen.add(key)
            order = atom.bond_orders[k] if k < len(atom.bond_orders) else 1
            bonds.append((pos[a], pos[nb], order or 1))
    return HeavyGraph(elements, hcounts, bonds, ids=list(ids))


def backend_info(predictor: ShiftpredPredictor) -> dict[str, Any]:
    """Provenance of a predictor for result files."""
    return {
        "backend": predictor.backend,
        "version": predictor.version,
        "tier": predictor.tier,
        "model_sha256": predictor.model_sha256,
        "scoring_sha256": predictor.scoring_sha256,
        "solvent": predictor.solvent,
    }
