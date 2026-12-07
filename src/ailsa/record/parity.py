"""Parity between the maintainer Mac and the compute host (EVAL-03).

``fingerprint`` describes one host's toolchain and data in one JSON-able dict, quickly (no full
hash of the reference database unless ``deep``). ``compare`` turns two fingerprints into named
differences. There is no tolerance built into the code: a difference passes only through an
explicit waiver naming its field, and waived fields stay visible. Standard library only at
module level.

Comparison contract
-------------------
Must be equal (FAIL otherwise): ``code.tree_hash``, ``skill.files``, ``tools.lsd.version``,
``tools.outlsd.present``, ``tools.claude.version``, ``database.present``, ``database.user_version``,
``database.page_size``, ``database.schema_meta``, ``database.ddl_sha256``, ``database.max_rowid.*``,
``database.samples.*``, ``fragments.present``, ``fragments.max_rowid.*``, ``libraries.*`` (full
patch level) and ``python.version`` (major.minor.patch). Per-table fields are built from the
union of both sides, so a table missing on one side is a FAIL. No reference database on either
host is a FAIL on ``database.present`` too (all database fields would otherwise be equal).

Information only (never FAIL): ``host.*``, every ``*.path``, ``python.executable``, every
``*.mtime``, every ``tools.*.sha256`` and ``database.sha256``. Everything else is not compared.

WARN lines never change the exit code (empty tables, absent fragment DB, dirty tree, page_count
alone, no installed frontier skill).

A probe that failed soft (a section or a per-table probe stored as ``{"error": ...}``, see
``probe_errors``) is a probe failure, exit 2, on either host; it is never compared away.
"""

from __future__ import annotations

import fnmatch
import hashlib
import importlib.metadata
import json
import platform
import re
import shlex
import sqlite3
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailsa.record import env
from ailsa.record.fsutil import home_relative
from ailsa.record.remote import _ssh, validate_alias

KEY_LIBRARIES = (
    "ailsa",
    "rdkit",
    "numpy",
    "scipy",
    "pydantic",
    "click",
    "nmrglue",
    "shiftpred",
    "torch",
)
SAMPLED_TABLES = ("compounds", "shifts", "hose_stats")
WINDOW_ROWS = 2000
SAFE_TABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

MUST_EQUAL_PREFIXES = (
    "code.tree_hash",
    "skill.files",
    "tools.lsd.version",
    "tools.outlsd.present",
    "tools.claude.version",
    "database.present",
    "database.user_version",
    "database.page_size",
    "database.schema_meta",
    "database.ddl_sha256",
    "database.max_rowid",
    "database.samples",
    "fragments.present",
    "fragments.max_rowid",
    "libraries",
    "prediction",
    "python.version",
)
INFO_PATTERNS = (
    "host.*",
    "*.path",
    "python.executable",
    "*.mtime",
    "tools.*.sha256",
    "database.sha256",
)
# Compared and reported as one field, not split per key.
WHOLE_FIELDS = frozenset({"skill.files", "database.schema_meta"})


class ProbeError(RuntimeError):
    """A probe could not run (never to be read as "no difference")."""


@dataclass(frozen=True)
class Difference:
    field: str
    local: Any
    remote: Any
    severity: str  # FAIL, WAIVED, WARN, INFO
    message: str = ""


# ---------------------------------------------------------------- fingerprint


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _connect_ro(path: Path) -> sqlite3.Connection:
    # as_uri() percent-encodes the path: a '?', '#' or '%' in it would otherwise end the path
    # part of the URI and open another file.
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True, timeout=5)


def _tables(conn: sqlite3.Connection) -> tuple[list[str], list[str]]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
    safe: list[str] = []
    skipped: list[str] = []
    for (name,) in rows.fetchall():
        if name.startswith("sqlite_"):
            continue
        (safe if SAFE_TABLE.match(name) else skipped).append(name)
    return safe, skipped


def _max_rowids(conn: sqlite3.Connection, tables: Iterable[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in tables:
        try:
            row = conn.execute(f"SELECT max(rowid) FROM {_quote_ident(name)}").fetchone()
            out[name] = row[0] if row else None
        except sqlite3.Error as exc:
            out[name] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def _sample_checksum(conn: sqlite3.Connection, table: str, top: int) -> str:
    starts = {1, top // 4, top // 2, 3 * top // 4, top - WINDOW_ROWS + 1}
    digest = hashlib.sha256()
    for start in sorted(max(1, s) for s in starts):
        cur = conn.execute(
            f"SELECT * FROM {_quote_ident(table)} WHERE rowid >= ? ORDER BY rowid LIMIT ?",
            (start, WINDOW_ROWS),
        )
        for row in cur:
            digest.update(repr(row).encode("utf-8", errors="replace"))
    return digest.hexdigest()


def _database_section(path: Path | None, deep: bool) -> dict[str, Any]:
    if path is None or not Path(path).is_file():
        return {"present": False, "path": home_relative(path) if path else None}
    path = Path(path)
    info: dict[str, Any] = {"present": True, "path": home_relative(path)}
    conn = _connect_ro(path)
    try:
        info["user_version"] = conn.execute("PRAGMA user_version").fetchone()[0]
        info["page_size"] = conn.execute("PRAGMA page_size").fetchone()[0]
        info["page_count"] = conn.execute("PRAGMA page_count").fetchone()[0]
        try:
            meta = conn.execute("SELECT key, value FROM schema_meta").fetchall()
            info["schema_meta"] = {str(k): str(v) for k, v in meta}
        except sqlite3.Error:
            info["schema_meta"] = None
        ddl = conn.execute(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name"
        ).fetchall()
        info["ddl_sha256"] = hashlib.sha256(
            "\n".join(str(r[0]) for r in ddl).encode("utf-8")
        ).hexdigest()
        safe, skipped = _tables(conn)
        info["skipped_tables"] = skipped
        maxes = _max_rowids(conn, safe)
        info["max_rowid"] = maxes
        empty: list[str] = []
        empty_errors: dict[str, Any] = {}
        for name in safe:
            # Per table, as in _max_rowids: one unreadable table must not hide the section.
            try:
                row = conn.execute(f"SELECT 1 FROM {_quote_ident(name)} LIMIT 1").fetchone()
            except sqlite3.Error as exc:
                empty_errors[name] = {"error": f"{type(exc).__name__}: {exc}"}
                continue
            if row is None:
                empty.append(name)
        info["empty_tables"] = empty
        if empty_errors:
            info["empty_errors"] = empty_errors
        samples: dict[str, str] = {}
        for name in SAMPLED_TABLES:
            top = maxes.get(name)
            if isinstance(top, int):
                samples[name] = _sample_checksum(conn, name, top)
        info["samples"] = samples
    finally:
        conn.close()
    if deep:
        info["sha256"] = env._cached_sha256(path)
    return info


def _fragments_section(path: Path | None) -> dict[str, Any]:
    if path is None or not Path(path).is_file():
        return {"present": False, "path": home_relative(path) if path else None}
    path = Path(path)
    info: dict[str, Any] = {
        "present": True,
        "path": home_relative(path),
        "bytes": path.stat().st_size,
    }
    conn = _connect_ro(path)
    try:
        safe, skipped = _tables(conn)
        info["skipped_tables"] = skipped
        info["max_rowid"] = _max_rowids(conn, safe)
    finally:
        conn.close()
    return info


def _tree_hash() -> str | None:
    root = env._package_root()
    if not (root / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD:src/ailsa"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout.strip()
    return out if re.fullmatch(r"[0-9a-f]{40}", out) else None


def _library_versions() -> dict[str, str | None]:
    """Public versions (a PEP 440 local label such as ``+cpu`` is dropped for torch)."""
    out: dict[str, str | None] = {}
    for name in KEY_LIBRARIES:
        try:
            value = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
            continue
        out[name] = value.split("+", 1)[0] if name == "torch" else value
    return out


def _torch_build() -> str | None:
    """The raw torch version string including the build label, for information only."""
    try:
        return importlib.metadata.version("torch")
    except importlib.metadata.PackageNotFoundError:
        return None


def _prediction_section() -> dict[str, Any]:
    """Default 13C backend, shiftpred version, default tier and model checksums.

    Raises (and so becomes an ``error`` entry via the soft probe) when shiftpred is missing or
    any model file differs from the pinned checksum: such a host must not pass parity.
    """
    from ailsa.prediction import shiftpred_backend as sb
    from ailsa.prediction.resolver import DEFAULT_BACKEND

    tier = DEFAULT_BACKEND.removeprefix("shiftpred-")
    predictor = sb.ShiftpredPredictor(tier)
    models = {**sb.verify_models("fast"), **sb.verify_models("accurate")}
    # The skill ranks with the accurate tier: a host where it cannot predict must not pass.
    sb.ShiftpredPredictor("accurate").predict_from_smiles("CCO")
    return {
        "accurate_loads": True,
        "torch_version": _library_versions()["torch"],
        "default_backend": DEFAULT_BACKEND,
        "shiftpred_version": predictor.version,
        "tier": predictor.tier,
        "model_sha256": dict(sorted(models.items())),
        "scoring_sha256": predictor.scoring_sha256,
    }


def _claude(claude_bin: str | None) -> dict[str, Any]:
    probe = env.probe_binary(("claude",), banner=False, path=claude_bin)
    version = None
    if probe["path"] is not None:
        exe = claude_bin or _which("claude")
        if exe:
            try:
                text = env._run([exe, "--version"]).strip()
                version = text.splitlines()[0] if text else None
            except (OSError, subprocess.SubprocessError):
                version = None
    return {"version": version, "path": probe["path"], "sha256": probe["sha256"]}


def _which(name: str) -> str | None:
    import shutil

    return shutil.which(name)


def _tools(claude_bin: str | None, lsd: str | None, outlsd: str | None) -> dict[str, Any]:
    lsd_probe = env.probe_lsd(lsd)
    out_probe = env.probe_outlsd(outlsd)
    return {
        "claude": env._soft(lambda: _claude(claude_bin)),
        "lsd": {k: lsd_probe[k] for k in ("version", "path", "sha256")},
        "outlsd": {
            "present": out_probe["path"] is not None,
            "path": out_probe["path"],
            "sha256": out_probe["sha256"],
        },
    }


def fingerprint(
    *,
    database: Path | None = None,
    fragments: Path | None = None,
    claude_bin: str | None = None,
    lsd: str | None = None,
    outlsd: str | None = None,
    deep: bool = False,
) -> dict[str, Any]:
    """One host's toolchain and data as one dict. Every sub-probe fails soft."""
    soft = env._soft

    def db_path() -> Path | None:
        return database if database is not None else env.resolve_database_path()

    def frag_path() -> Path | None:
        if fragments is not None:
            return fragments
        from ailsa.cli.fragment import find_default_fragments_db

        return find_default_fragments_db()

    resolved_db = soft(db_path)
    resolved_frag = soft(frag_path)
    version_info = soft(env.ailsa_version_info)
    return {
        "schema": 1,
        "host": {
            "system": platform.system(),
            "machine": platform.machine(),
            "torch_build": _torch_build(),
        },
        "code": soft(
            lambda: {
                "tree_hash": _tree_hash(),
                "dirty": version_info.get("dirty") if isinstance(version_info, dict) else None,
            }
        ),
        "python": {
            "version": platform.python_version(),
            "executable": home_relative(sys.executable),
        },
        "libraries": soft(_library_versions),
        "prediction": soft(_prediction_section),
        "tools": soft(lambda: _tools(claude_bin, lsd, outlsd)),
        "skill": soft(lambda: {"files": env.command_skill_files()}),
        "database": resolved_db
        if isinstance(resolved_db, dict)
        else soft(lambda: _database_section(resolved_db, deep)),
        "fragments": resolved_frag
        if isinstance(resolved_frag, dict)
        else soft(lambda: _fragments_section(resolved_frag)),
    }


# ---------------------------------------------------------------- comparison


def _flatten(
    obj: dict[str, Any], prefix: str = "", out: dict[str, Any] | None = None
) -> dict[str, Any]:
    result: dict[str, Any] = {} if out is None else out
    for key, value in obj.items():
        name = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict) and name not in WHOLE_FIELDS:
            _flatten(value, name, result)
        else:
            result[name] = value
    return result


def probe_errors(fp: dict[str, Any], label: str) -> list[str]:
    """Every soft-probe failure in one fingerprint, as ``"<label> <field>: <message>"``.

    A section (or a per-table probe) that raised is stored as ``{"error": ...}``. Such a field
    is neither compared nor information: it means the probe could not run, so the check must
    end with exit 2 instead of reading the missing facts as equal.
    """
    return [
        f"{label} {key}: {value}"
        for key, value in sorted(_flatten(fp).items())
        if key == "error" or key.endswith(".error")
    ]


def _is_info(field: str) -> bool:
    return any(fnmatch.fnmatchcase(field, pat) for pat in INFO_PATTERNS)


def _is_must_equal(field: str) -> bool:
    return any(field == p or field.startswith(p + ".") for p in MUST_EQUAL_PREFIXES)


def compare(
    local: dict[str, Any], remote: dict[str, Any], waive: Sequence[str] = ()
) -> list[Difference]:
    """Named differences between two fingerprints; waived fields become ``WAIVED``."""
    flat_l = _flatten(local)
    flat_r = _flatten(remote)
    fields = sorted(set(flat_l) | set(flat_r))
    known = set(fields) | WHOLE_FIELDS
    for name in waive:
        if name not in known:
            raise ValueError(f"unknown field for --waive: {name!r}")
    waived = set(waive)
    out: list[Difference] = []
    for field in fields:
        lv, rv = flat_l.get(field), flat_r.get(field)
        if lv == rv:
            continue
        if _is_info(field):
            out.append(Difference(field, lv, rv, "INFO"))
        elif _is_must_equal(field):
            out.append(Difference(field, lv, rv, "WAIVED" if field in waived else "FAIL"))
    if flat_l.get("database.present") is False and flat_r.get("database.present") is False:
        # Every database field is then equal (absent), which is no parity at all.
        field = "database.present"
        out.append(
            Difference(
                field, False, False, "WAIVED" if field in waived else "FAIL",
                "no reference database on either host",
            )
        )
    return out


def warnings(local: dict[str, Any], remote: dict[str, Any]) -> list[Difference]:
    """Facts worth saying aloud that never change the exit code."""
    out: list[Difference] = []
    for label, fp in (("local", local), ("remote", remote)):
        db = fp.get("database") or {}
        empty = db.get("empty_tables") if isinstance(db, dict) else None
        if empty:
            out.append(
                Difference(
                    "database.empty_tables", None, None, "WARN",
                    f"{label}: reference DB has empty tables: {', '.join(empty)}",
                )
            )
        frag = fp.get("fragments") or {}
        if isinstance(frag, dict) and frag.get("present") is False:
            out.append(
                Difference("fragments.present", None, None, "WARN", f"{label}: no fragment DB")
            )
        code = fp.get("code") or {}
        if isinstance(code, dict) and code.get("dirty") is True:
            out.append(
                Difference("code.dirty", None, None, "WARN", f"{label}: working tree is dirty")
            )
        skill = fp.get("skill") or {}
        if isinstance(skill, dict) and "files" in skill and skill["files"] is None:
            out.append(
                Difference(
                    "skill.files", None, None, "WARN",
                    f"{label}: no frontier skill installed",
                )
            )
    flat_l, flat_r = _flatten(local), _flatten(remote)
    content = [
        f
        for f in set(flat_l) | set(flat_r)
        if f.startswith(("database.ddl_sha256", "database.max_rowid", "database.samples"))
    ]
    pages_l, pages_r = flat_l.get("database.page_count"), flat_r.get("database.page_count")
    if pages_l != pages_r and all(flat_l.get(f) == flat_r.get(f) for f in content):
        out.append(
            Difference(
                "database.page_count", pages_l, pages_r, "WARN",
                f"page_count differs (local={pages_l} remote={pages_r}), content checks equal",
            )
        )
    return out


def check_remote(
    alias: str, remote_ailsa: str, *, remote_args: Sequence[str] = (), timeout: float = 180
) -> dict[str, Any]:
    """Fingerprint of the compute host, taken over ssh with the absolute path of its ailsa."""
    try:
        validate_alias(alias)
    except ValueError as exc:
        raise ProbeError(str(exc)) from exc
    if not remote_ailsa.startswith("/"):
        raise ProbeError(f"remote ailsa must be an absolute path: {remote_ailsa!r}")
    command = shlex.join([remote_ailsa, "parity", "fingerprint", "--format", "json", *remote_args])
    try:
        proc = _ssh(alias, command, timeout=timeout)
    except OSError as exc:  # ssh missing or not executable: the probe could not run (exit 2)
        raise ProbeError(f"ssh to {alias} could not start: {exc}") from exc
    if proc.returncode == 255:
        detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise ProbeError(f"ssh to {alias} failed: {detail[-1] if detail else 'no output'}")
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise ProbeError(
            f"remote fingerprint exited {proc.returncode}: {detail[-1] if detail else 'no output'}"
        )
    try:
        data = json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except ValueError as exc:
        raise ProbeError(f"remote fingerprint is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ProbeError("remote fingerprint is not a JSON object")
    return data


def result_exit_code(differences: Iterable[Difference], probe_error: str | None) -> int:
    if probe_error:
        return 2
    return 1 if any(d.severity == "FAIL" for d in differences) else 0
