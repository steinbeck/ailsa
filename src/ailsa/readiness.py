"""Readiness probes for a CASE run (``ailsa check``).

Verifies every capability the frontier skill relies on and reports what is missing, with a fix
line for each. Probes read environment state only (binaries, DB files and tables); they make no
chemistry judgement. DB probes are read-only and bounded (``LIMIT 1``, no aggregates). A probe
that itself breaks becomes a failed item and exit code 2, never an ok.

Capabilities: LSD tools, RDKit, hosegen, shiftpred (required, fast tier and all model checksums),
the reference and fragment databases; optional: python3, NMRPipe, the installed skill and the
shiftpred accurate tier (needs torch). Skill runs rank with the accurate tier and therefore
call ``ailsa check --require-accurate``, which makes that last item required.

Standard library only at module level; RDKit, hosegen and shiftpred are imported inside probes.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailsa.record.env import command_skill_files, probe_lsd, probe_outlsd, skill_file_hashes
from ailsa.record.fsutil import sha256_file

DB_ENV_VAR = "LUCY_DATABASE"
FRAGMENTS_ENV_VAR = "LUCY_FRAGMENTS_DATABASE"

_LSD_FIX = "install LSD from http://eos.univ-reims.fr/LSD/ and put LSD and outlsd on PATH"
_LSD_NAMES = ("LSD", "lsd")  # the names probe_lsd looks for, in its order
_OUTLSD_NAMES = ("outlsd",)
_EXEC_TIMEOUT = 5  # seconds for the one execution probe of a binary
_HYBRID_COLS = ("sp3_count", "sp2_count", "sp1_count")
_NEIGHBOUR_COLS = (
    "has_carbon_neighbor",
    "has_oxygen_neighbor",
    "has_nitrogen_neighbor",
    "has_sulfur_neighbor",
    "has_halogen_neighbor",
)
_NOT_CHECKED_DB = "not checked: reference database missing"


@dataclass
class CheckItem:
    id: str
    required: bool
    status: str  # ok | warn | fail
    detail: str
    fix: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "required": self.required,
            "status": self.status,
            "detail": self.detail,
            "fix": self.fix,
        }


def exit_code(items: list[CheckItem], probe_failed: bool) -> int:
    if probe_failed:
        return 2
    if any(i.required and i.status == "fail" for i in items):
        return 1
    return 0


def _ok(id_: str, required: bool, detail: str) -> CheckItem:
    return CheckItem(id_, required, "ok", detail, None)


def _fail(id_: str, required: bool, detail: str, fix: str) -> CheckItem:
    return CheckItem(id_, required, "fail", detail, fix)


def _warn(id_: str, detail: str, fix: str | None = None) -> CheckItem:
    return CheckItem(id_, False, "warn", detail, fix)


def _connect_ro(path: Path) -> sqlite3.Connection:
    from ailsa.record.parity import _connect_ro as connect

    return connect(path)


def _has_row(path: Path, sql: str) -> bool:
    """True if the fixed, parameterless ``sql`` (always ``... LIMIT 1``) returns a row."""
    conn = _connect_ro(path)
    try:
        return conn.execute(sql).fetchone() is not None
    finally:
        conn.close()


def _locate(
    env_var: str, finder: Callable[[], Path | None], *, empty_is_set: bool = False
) -> tuple[Path | None, str, str | None]:
    """(path, tier, problem). A set variable is the only candidate; no silent fall-through.

    With ``empty_is_set`` an empty value counts as set (and wrong), matching the tool's own
    lookup for that variable (``LUCY_FRAGMENTS_DATABASE``).
    """
    env = os.environ.get(env_var)
    if env or (empty_is_set and env is not None):
        p = Path(env)
        if env and p.is_file() and p.suffix == ".db":
            return p, env_var, None
        return None, env_var, f"{env_var} is set to {env!r} which is not an existing .db file"
    found = finder()
    return found, "search", None


# ------------------------------------------------------------------ probes


def _probe_ailsa(_ctx: dict[str, Any]) -> CheckItem:
    from ailsa._version import __version__

    return _ok("ailsa", True, f"version {__version__}")


def _which(names: tuple[str, ...]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def _exec_problem(names: tuple[str, ...]) -> str | None:
    """None if the binary on PATH starts and exits on its own, else why it did not.

    Runs it once with no arguments and empty stdin in a fresh temporary directory with a
    short timeout: LSD then prints its banner and outlsd its usage, and neither writes a
    file. A non-zero exit code is normal there; only a start failure (wrong architecture,
    missing library, no permission), a signal or a timeout counts.
    """
    import subprocess
    import tempfile

    path = _which(names)
    if path is None:
        return "is no longer on PATH"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [path], stdin=subprocess.DEVNULL, capture_output=True,
                timeout=_EXEC_TIMEOUT, cwd=tmp,
            )
    except subprocess.TimeoutExpired:
        return f"did not exit within {_EXEC_TIMEOUT} s"
    except OSError as exc:
        return f"cannot be executed ({exc.strerror or type(exc).__name__})"
    if proc.returncode < 0:
        return f"was killed by signal {-proc.returncode}"
    return None


def _probe_lsd(_ctx: dict[str, Any]) -> CheckItem:
    info = probe_lsd()
    if not info.get("path"):
        return _fail("lsd", True, "LSD not found on PATH", _LSD_FIX)
    if not info.get("version"):
        problem = _exec_problem(_LSD_NAMES) or "ran but printed no LSD-x.y banner"
        return _fail("lsd", True, f"LSD at {info['path']} {problem}", _LSD_FIX)
    return _ok("lsd", True, f"{info['path']} (version {info['version']})")


def _probe_outlsd(_ctx: dict[str, Any]) -> CheckItem:
    info = probe_outlsd()
    if not info.get("path"):
        return _fail("outlsd", True, "outlsd not found on PATH", _LSD_FIX)
    problem = _exec_problem(_OUTLSD_NAMES)
    if problem:
        return _fail("outlsd", True, f"outlsd at {info['path']} {problem}", _LSD_FIX)
    return _ok("outlsd", True, f"{info['path']} (runs)")


def _probe_rdkit(_ctx: dict[str, Any]) -> CheckItem:
    try:
        import rdkit  # noqa: F401
    except ImportError as exc:
        return _fail("rdkit", True, f"RDKit not importable: {exc}", "install rdkit (conda-forge)")
    return _ok("rdkit", True, "importable")


def _hosegen_available() -> bool:
    # ailsa.prediction.hose imports RDKit at module level: without RDKit this raises.
    from ailsa.prediction.hose import HOSEGEN_AVAILABLE

    return bool(HOSEGEN_AVAILABLE)


def _probe_hosegen(_ctx: dict[str, Any]) -> CheckItem:
    try:
        available = _hosegen_available()
    except ImportError as exc:  # a missing capability (exit 1), not a broken probe
        return _fail(
            "hosegen",
            True,
            f"HOSE module not importable: {exc}",
            "install rdkit and the HOSE code generator (hosegen), see docs/INSTALLATION.md",
        )
    if not available:
        return _fail(
            "hosegen",
            True,
            "hosegen is not available",
            "install the HOSE code generator (hosegen) with pip --no-deps, "
            "see docs/INSTALLATION.md",
        )
    return _ok("hosegen", True, "available")


def _probe_shiftpred(_ctx: dict[str, Any]) -> CheckItem:
    from ailsa.prediction import shiftpred_backend as sb

    fix = f'uv pip install "{sb.SHIFTPRED_PIN}" (see docs/INSTALLATION.md)'
    try:
        predictor = sb.ShiftpredPredictor("fast")
        sb.verify_models("accurate")  # all model files ship in the package, torch or not
        result = predictor.predict_from_smiles("CCO")
    except sb.ShiftpredUnavailable as exc:
        detail = str(exc).split("\nFix:")[0].strip()
        return _fail("shiftpred", True, detail, fix)
    shifts = [p.shift for p in result.predictions]
    if len(shifts) != 2 or not all(isinstance(s, float) for s in shifts):
        detail = f"test prediction for CCO returned {shifts!r}, expected 2 shifts"
        return _fail("shiftpred", True, detail, fix)
    return _ok(
        "shiftpred", True, f"shiftpred {predictor.version}, default tier fast, models verified"
    )


def _probe_shiftpred_accurate(ctx: dict[str, Any]) -> CheckItem:
    from ailsa.prediction import shiftpred_backend as sb

    required = bool(ctx.get("require_accurate"))
    fix = "install torch (CPU) from https://download.pytorch.org/whl/cpu"

    def problem(detail: str) -> CheckItem:
        if required:
            return _fail("shiftpred-accurate", True, detail, fix)
        return _warn("shiftpred-accurate", detail, fix)

    try:
        import torch  # noqa: F401
    except ImportError:
        return problem(
            "torch not installed; the skill ranks with the accurate tier"
            if required
            else "torch not installed; only needed for --backend shiftpred-accurate"
        )
    try:
        sb.ShiftpredPredictor("accurate").predict_from_smiles("CCO")
    except sb.ShiftpredUnavailable as exc:
        return problem(str(exc).split("\nFix:")[0].strip())
    return _ok("shiftpred-accurate", required, "accurate tier loads and predicts")


def _probe_reference_db(ctx: dict[str, Any]) -> CheckItem:
    from ailsa.database.finder import DatabaseFinder

    path, tier, problem = _locate(DB_ENV_VAR, DatabaseFinder.find_hose_database)
    if problem:
        return _fail(
            "reference-db", True, problem, "point LUCY_DATABASE at the reference DB or unset it"
        )
    if path is None:
        return _fail(
            "reference-db",
            True,
            "no reference database found; prediction would silently fall back to the "
            "bundled shift table",
            "ailsa database download, or set LUCY_DATABASE",
        )
    ctx["db"] = path
    return _ok("reference-db", True, f"{path} (found via {tier})")


def _probe_columns(ctx: dict[str, Any]) -> CheckItem:
    db = ctx.get("db")
    if db is None:
        return _fail("reference-db-columns", True, _NOT_CHECKED_DB, "fix reference-db first")
    conn = _connect_ro(db)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(hose_stats)").fetchall()}
    finally:
        conn.close()
    missing = [c for c in _HYBRID_COLS + _NEIGHBOUR_COLS if c not in cols]
    if missing:
        ctx["columns_missing"] = True
        return _fail(
            "reference-db-columns",
            True,
            "hose_stats lacks columns: " + ", ".join(missing),
            "the DB is an old schema: ailsa database download (current DB)",
        )
    return _ok("reference-db-columns", True, "hybridisation and neighbour columns present")


def _data_probe(
    ctx: dict[str, Any], id_: str, cols: tuple[str, ...], what: str
) -> CheckItem:
    db = ctx.get("db")
    if db is None:
        return _fail(id_, True, _NOT_CHECKED_DB, "fix reference-db first")
    if ctx.get("columns_missing"):
        return _fail(
            id_,
            True,
            "not checked: reference DB columns missing",
            "fix reference-db-columns first",
        )
    cond = " OR ".join(f"{c} > 0" for c in cols)  # column names are fixed literals
    if _has_row(db, f"SELECT 1 FROM hose_stats WHERE {cond} LIMIT 1"):
        return _ok(id_, True, f"{what} data present")
    return _fail(
        id_,
        True,
        f"hose_stats has no {what} data (every count is zero)",
        "the DB is an old or unfilled build: ailsa database download (current DB)",
    )


def _probe_hybridisation(ctx: dict[str, Any]) -> CheckItem:
    return _data_probe(ctx, "detection-hybridisation-data", _HYBRID_COLS, "hybridisation")


def _probe_neighbours(ctx: dict[str, Any]) -> CheckItem:
    return _data_probe(ctx, "detection-neighbours-data", _NEIGHBOUR_COLS, "neighbour")


def _probe_hhb(ctx: dict[str, Any]) -> CheckItem:
    id_ = "detection-hhb-data"
    db = ctx.get("db")
    if db is None:
        return _fail(id_, True, _NOT_CHECKED_DB, "fix reference-db first")
    fix = (
        "ailsa database generate-bond-pairs --db <path> (on the compute host), "
        "or ailsa database download"
    )
    if not _has_row(db, "SELECT 1 FROM sqlite_master WHERE name = 'bond_pair_stats' LIMIT 1"):
        return _fail(id_, True, "table bond_pair_stats is missing", fix)
    if not _has_row(db, "SELECT 1 FROM bond_pair_stats LIMIT 1"):
        return _fail(id_, True, "table bond_pair_stats is empty", fix)
    return _ok(id_, True, "bond_pair_stats has data")


def _probe_fragment_db(_ctx: dict[str, Any]) -> CheckItem:
    from ailsa.database.finder import DatabaseFinder

    id_ = "fragment-db"
    fix = (
        "copy the fragment DB and set LUCY_FRAGMENTS_DATABASE, or place it at "
        "~/.local/share/ailsa/ailsa-fragments.db; ailsa fragment build rebuilds it (hours)"
    )
    path, tier, problem = _locate(
        FRAGMENTS_ENV_VAR, DatabaseFinder.find_fragments_database, empty_is_set=True
    )
    if problem:
        return _fail(id_, True, problem, fix)
    if path is None:
        return _fail(id_, True, "no fragment database found", fix)
    for table in ("ssc", "ssc_bitset"):  # fixed literals
        if not _has_row(path, f"SELECT 1 FROM {table} LIMIT 1"):
            return _fail(id_, True, f"{path}: table {table} is empty", fix)
    return _ok(id_, True, f"{path} (found via {tier})")


def _probe_python3(_ctx: dict[str, Any]) -> CheckItem:
    found = shutil.which("python3")
    if found:
        return _ok("python3", False, found)
    return _warn("python3", "python3 not on PATH", "install python3")


def _probe_nmrpipe(_ctx: dict[str, Any]) -> CheckItem:
    found = shutil.which("nmrPipe")
    if found:
        return _ok("nmrpipe", False, found)
    return _warn(
        "nmrpipe", "nmrPipe not on PATH; only needed for NUS reconstruction (ailsa nus ...)"
    )


def _packaged_skill_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parent / "skills" / "ailsa"
    out: dict[str, str] = {}
    for sub in ("commands", "references"):
        if (root / sub).is_dir():
            for rel, digest in skill_file_hashes(root / sub).items():
                out[f"{sub}/{rel}"] = digest
    if (root / "INDEX.md").is_file():
        out["INDEX.md"] = sha256_file(root / "INDEX.md")
    if (root / "agents").is_dir():
        for p in sorted((root / "agents").glob("ailsa-*.md")):
            out[f"agents/{p.name}"] = sha256_file(p)
    return dict(sorted(out.items()))


def _probe_skill(_ctx: dict[str, Any]) -> CheckItem:
    fix = "ailsa skill install ailsa --target claude --link"
    installed = command_skill_files()
    if installed is None:
        return _warn("skill-installed", "frontier skill not installed for Claude Code", fix)
    if installed != _packaged_skill_hashes():
        return _warn("skill-installed", "installed skill differs from the packaged skill", fix)
    return _ok("skill-installed", False, "installed skill matches the packaged skill")


_PROBES: tuple[tuple[str, bool, Callable[[dict[str, Any]], CheckItem]], ...] = (
    ("ailsa", True, _probe_ailsa),
    ("lsd", True, _probe_lsd),
    ("outlsd", True, _probe_outlsd),
    ("rdkit", True, _probe_rdkit),
    ("hosegen", True, _probe_hosegen),
    ("shiftpred", True, _probe_shiftpred),
    ("reference-db", True, _probe_reference_db),
    ("reference-db-columns", True, _probe_columns),
    ("detection-hybridisation-data", True, _probe_hybridisation),
    ("detection-neighbours-data", True, _probe_neighbours),
    ("detection-hhb-data", True, _probe_hhb),
    ("fragment-db", True, _probe_fragment_db),
    ("python3", False, _probe_python3),
    ("nmrpipe", False, _probe_nmrpipe),
    ("skill-installed", False, _probe_skill),
    ("shiftpred-accurate", False, _probe_shiftpred_accurate),
)


def run_checks(require_accurate: bool = False) -> tuple[list[CheckItem], bool]:
    """Run every probe in fixed order. Returns (items, any probe raised).

    ``require_accurate`` makes the shiftpred accurate tier a required capability (skill runs).
    """
    ctx: dict[str, Any] = {"require_accurate": require_accurate}
    items: list[CheckItem] = []
    probe_failed = False
    for id_, required, fn in _PROBES:
        if id_ == "shiftpred-accurate" and require_accurate:
            required = True
        try:
            items.append(fn(ctx))
        except sqlite3.Error as exc:
            items.append(
                CheckItem(id_, required, "fail", f"database error: {exc}", "check the DB file")
            )
            if id_ == "reference-db-columns":
                ctx["columns_missing"] = True
        except Exception as exc:  # noqa: BLE001 - a broken probe must never read as ok
            probe_failed = True
            items.append(
                CheckItem(id_, required, "fail", f"probe error: {type(exc).__name__}: {exc}", None)
            )
    return items, probe_failed
