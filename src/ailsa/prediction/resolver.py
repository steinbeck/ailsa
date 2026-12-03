"""Shared 13C-predictor backend resolution.

This module centralizes backend selection so that ``ailsa predict c13``, ``ailsa lsd rank`` (both
modes) and ``ailsa lsd run`` resolve their predictor through one code path (RANK-01: single
prediction path, no divergent code).

Backends (``BACKENDS``):

- ``shiftpred-fast`` (default, D-02): shiftpred fast tier, licence-clean training data.
- ``shiftpred-accurate``: shiftpred accurate tier (needs torch).
- ``hose``: the HOSE-code ladder, only on explicit request (``backend="hose"``, or ``db``/``table``
  given without a backend). It is never chosen automatically and never a fallback (D-03).

If the requested shiftpred tier is unusable, :class:`ShiftpredUnavailable` propagates to the caller
(loud failure, message with a ``Fix:`` line); the HOSE ladder is not reached.

HOSE ladder (backend ``hose``):

1. Explicit ``db`` path        -> :meth:`C13Predictor.from_database`
2. Explicit ``table`` path     -> :meth:`C13Predictor.from_table_file`
3. Auto-detected SQLite DB     -> :meth:`C13Predictor.from_database`
   (via :meth:`DatabaseFinder.find_hose_database`)
4. Auto-detected JSON table    -> :meth:`C13Predictor.from_table_file`
   (via :meth:`DatabaseFinder.find_hose_table`, then the shipped
   ``hose_nmrshiftdb.json.gz`` fallback -- see the filename trap below)

Layering: ``prediction/`` is a lower tier than ``cli/``. This module must
never reach into the CLI package (doing so would invert the cli -> prediction
dependency direction and risk an import cycle). The three shipped-table
candidate paths used by ``cli/lsd.py:_get_default_table_path``
are therefore *replicated* here rather than imported.

Filename trap (research Pitfall 3): ``DatabaseFinder.find_hose_table`` looks
for ``hose_lookup.json.gz``, which is NOT what ships on disk. The file that
actually ships is ``hose_nmrshiftdb.json.gz`` (located by lsd.py's
``_get_default_table_path``). Step 4 below therefore tries
``find_hose_table()`` first and, on a miss, falls back to the replicated
shipped-table candidates so the JSON fallback still resolves the real file.

This module emits NO ``click.echo`` output: it is library code. It raises
exceptions and lets the CLIs translate them to ``SystemExit``.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ailsa.database.finder import DatabaseFinder

from .predictor import C13Predictor

if TYPE_CHECKING:
    from .shiftpred_backend import ShiftpredPredictor

BACKENDS = ("shiftpred-fast", "shiftpred-accurate", "hose")
DEFAULT_BACKEND = "shiftpred-fast"


def _shipped_table_candidates() -> list[Path]:
    """Return the candidate locations for the shipped JSON HOSE table.

    Replicates (does NOT import) the three candidate paths used by
    ``cli/lsd.py:_get_default_table_path`` so the JSON fallback locates the
    file that actually ships (``hose_nmrshiftdb.json.gz``):

    1. ``<project_root>/data/reference/hose_nmrshiftdb.json.gz``
    2. ``<package_dir>/data/hose_nmrshiftdb.json.gz``
    3. ``~/.lucy/hose_nmrshiftdb.json.gz``
    """
    import ailsa

    package_dir = Path(ailsa.__file__).parent
    # package_dir = .../ailsa/src/ailsa -> project_root = .../ailsa
    project_root = package_dir.parent.parent

    return [
        project_root / "data" / "reference" / "hose_nmrshiftdb.json.gz",
        package_dir / "data" / "hose_nmrshiftdb.json.gz",
        Path.home() / ".lucy" / "hose_nmrshiftdb.json.gz",
    ]


def _find_shipped_table() -> Path | None:
    """Return the first existing shipped JSON HOSE table, or None."""
    for candidate in _shipped_table_candidates():
        if candidate.exists():
            return candidate
    return None


def resolve_c13_predictor(
    db: str | Path | None = None,
    table: str | Path | None = None,
    max_radius: int = 6,
    backend: str | None = None,
    solvent: str | None = None,
) -> C13Predictor | ShiftpredPredictor:
    """Resolve the 13C predictor.

    Args:
        db: Explicit SQLite database path (HOSE backend, priority 1).
        table: Explicit JSON HOSE-table path (HOSE backend, priority 2).
        max_radius: Maximum HOSE radius for prediction (default 6, HOSE only).
        backend: One of :data:`BACKENDS`. None means ``hose`` if ``db`` or ``table`` is given,
            else :data:`DEFAULT_BACKEND`.
        solvent: Solvent name for the accurate tier (None = unknown). Not valid for ``hose``.

    Raises:
        ValueError: Unknown backend, or a solvent given with the HOSE backend.
        ShiftpredUnavailable: The requested shiftpred tier cannot be used (no fallback).
        RuntimeError: HOSE backend requested and none can be located.
    """
    if backend is None:
        backend = "hose" if (db or table) else DEFAULT_BACKEND
    if backend not in BACKENDS:
        raise ValueError(f"unknown backend {backend!r}; choose from {', '.join(BACKENDS)}")
    if backend != "hose":
        from .shiftpred_backend import ShiftpredPredictor

        return ShiftpredPredictor(backend.removeprefix("shiftpred-"), solvent)
    if solvent is not None:
        raise ValueError("--solvent is not available with the hose backend")

    # Priority 1: explicit database path
    if db:
        return C13Predictor.from_database(Path(db), max_radius=max_radius)

    # Priority 2: explicit table path
    if table:
        return C13Predictor.from_table_file(Path(table), max_radius=max_radius)

    # Priority 3: auto-detect database (DB-first)
    db_path = DatabaseFinder.find_hose_database()
    if db_path:
        return C13Predictor.from_database(db_path, max_radius=max_radius)

    # Priority 4: auto-detect JSON table.
    # Try the finder first, then the replicated shipped-table candidates
    # (the finder looks for hose_lookup.json.gz, which does not ship; the
    # shipped file is hose_nmrshiftdb.json.gz -- see filename trap above).
    table_path = DatabaseFinder.find_hose_table()
    if table_path is None:
        table_path = _find_shipped_table()
    if table_path is not None:
        return C13Predictor.from_table_file(table_path, max_radius=max_radius)

    # No backend found.
    raise RuntimeError(
        "No prediction backend found.\n\n"
        "Options:\n"
        "  1. Download database: ailsa database download\n"
        "  2. Build JSON table: ailsa predict build-table <coconut.sd>"
    )
