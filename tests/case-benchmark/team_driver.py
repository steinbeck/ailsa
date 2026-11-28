"""Unattended driver for interactive team runs (core: start, dialogs, completion, nudges, end).

Each case runs ``blind_case_team.sh`` inside a fresh detached tmux session. The driver answers
the workspace-trust dialog, watches the run record, types ``/exit`` once the run is settled and
ends the launcher by a bounded fallback when ``/exit`` does not. Every key typed into the
session and every forced step is recorded in the result dict (written as ``driver.json`` by the
batch entry), because the D-07 gate reads those records.

Process safety (the compute host is shared): the driver signals only the pid it read from the
run's own ``launcher.pid`` after re-checking that the process still looks like this case's
interactive launcher, plus (Plan sweep) descendants it saw below that launcher and harnesses
carrying this run's exact ``--settings <run_dir>/hooks.json``. It never matches processes by
name alone.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shlex
import signal
import subprocess
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ailsa.record.events import EVENTS, FINISHED, HEARTBEAT, HOOKS_SETTINGS, MARKER
from ailsa.record.fold import fold
from ailsa.record.log import read_events
from ailsa.record.mechanics import DRIVER_MAX_NUDGES, DRIVER_NUDGE_PREFIX

NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
TRUST_RE = re.compile(r"do you trust|trust this folder|trust the files", re.IGNORECASE)
BYPASS_RE = re.compile(r"bypass permissions mode", re.IGNORECASE)
# The interactive form of the watchdog's launcher pattern.
LAUNCHER_RE = re.compile(r"(^|[ /])ailsa run start .* --skill ailsa --interactive --blin[d]( |$)")

TEAM_NUDGE = (
    DRIVER_NUDGE_PREFIX
    + " No progress for a while. Check ailsa run status and the team's state; continue the"
    " CASE workflow (message the specialist whose step is pending, or do the step yourself)"
    " and end with ailsa run finalize, then ailsa run close --reason \"result declared\""
    " (or ailsa run close --reason ... when no result can be declared)."
)

# Busy detection looks at the executable, never at the argument text: the harness and the shell
# wrappers carry the fence and the command text ("ailsa run finalize", "LSD", ...).
BUSY_EXES = frozenset({"ailsa", "LSD", "outlsd"})
PYTHON_EXE_RE = re.compile(r"^python(\d+(\.\d+)*)?$")
WRAPPER_EXES = frozenset({"bash", "sh", "dash", "zsh", "tmux", "env", "nice", "timeout"})

FIRST_EVENT_TYPES = ("run.bound", "session.started")
SNAPSHOT_CAP = 2000
LAUNCHER_PID_FILE = "launcher.pid"
META_WAIT_S = 60.0

ProcTable = dict[int, tuple[int, str]]


@dataclass
class Config:
    """Settings of one driven batch."""

    results: Path
    data_dir: Path
    runner: Path
    env: dict[str, str] = field(default_factory=dict)
    mode: str = "full"
    stall_s: float = 900
    # Operational rescue cap only: the D-07 gate fails any nudged run regardless (Plan 02).
    max_nudges: int = DRIVER_MAX_NUDGES
    exit_grace_s: float = 30
    launcher_wait_s: float = 180
    first_event_s: float = 300
    poll_s: float = 15
    time_limit_s: float = 9000
    term_grace_s: float = 20


class Tmux:
    """Thin tmux wrapper; every call is one argv list with stdin from /dev/null."""

    def _run(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["tmux", *argv],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def new_session(self, name: str, command: str, env: Mapping[str, str]) -> None:
        argv = ["new-session", "-d", "-s", name, "-x", "200", "-y", "50"]
        for key, value in env.items():
            argv += ["-e", f"{key}={value}"]
        argv.append(command)
        self._run(*argv)

    def send_literal(self, name: str, text: str) -> None:
        self._run("send-keys", "-t", f"={name}:", "-l", text)

    def send_enter(self, name: str) -> None:
        self._run("send-keys", "-t", f"={name}:", "Enter")

    def capture(self, name: str) -> str:
        return self._run("capture-pane", "-p", "-t", f"={name}:").stdout

    def has_session(self, name: str) -> bool:
        return self._run("has-session", "-t", f"={name}").returncode == 0

    def kill_session(self, name: str) -> None:
        self._run("kill-session", "-t", f"={name}")


# --- process seam ----------------------------------------------------------------------------


def ps_table() -> ProcTable:
    """pid -> (ppid, args) of every process; empty when ps fails."""
    try:
        out = subprocess.run(
            ["ps", "-ww", "-A", "-o", "pid=", "-o", "ppid=", "-o", "args="],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    table: ProcTable = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), parts[2] if len(parts) > 2 else "")
    return table


def descendants(table: ProcTable, pid: int) -> list[int]:
    """Every process below ``pid`` (children first)."""
    children: dict[int, list[int]] = {}
    for child, (parent, _args) in table.items():
        children.setdefault(parent, []).append(child)
    found: list[int] = []
    queue = list(children.get(pid, []))
    while queue:
        child = queue.pop(0)
        if child in found or child == pid:
            continue
        found.append(child)
        queue.extend(children.get(child, []))
    return found


def send_signal(pid: int, sig: int) -> None:
    try:
        os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _argv(args: str) -> list[str]:
    try:
        return shlex.split(args)
    except ValueError:
        return args.split()


def is_busy(args: str, pid: int, *, harness_pids: frozenset[int] | set[int]) -> bool:
    """True for a process that is an ailsa tool, LSD or outlsd at work.

    Only the executable counts (directly, or a Python interpreter running the ``ailsa``
    console script or ``-m ailsa``); the harness, shells, tmux and other wrappers never count,
    whatever their arguments say.
    """
    if pid in harness_pids:
        return False
    argv = _argv(args)
    if not argv:
        return False
    exe = os.path.basename(argv[0])
    if exe in WRAPPER_EXES:
        return False
    if exe in BUSY_EXES:
        return True
    if PYTHON_EXE_RE.match(exe) and len(argv) > 1:
        return os.path.basename(argv[1]) == "ailsa" or argv[1:3] == ["-m", "ailsa"]
    return False


def harness_pids(table: ProcTable, launcher_pid: int, run_dir: Path | str | None) -> set[int]:
    """Direct children of the launcher plus every process carrying this run's hook settings."""
    found = {pid for pid, (ppid, _a) in table.items() if ppid == launcher_pid}
    if run_dir is not None:
        marker = f"--settings {run_dir}/{HOOKS_SETTINGS}"
        for pid in descendants(table, launcher_pid):
            if marker in table[pid][1]:
                found.add(pid)
    return found


# --- clock seam ------------------------------------------------------------------------------


class Clock:
    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def utc(self) -> str:
        return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class _NeverStop:
    def is_set(self) -> bool:
        return False


# --- run folder reads ------------------------------------------------------------------------


def find_run_dir(case_results: Path) -> Path | None:
    """The newest run folder of this case's own workspace, or None."""
    ws = case_results / "ailsa-runs"
    try:
        cands = [d for d in ws.iterdir() if d.is_dir() and (d / MARKER).exists()]
    except OSError:
        return None
    if not cands:
        return None
    return max(cands, key=lambda d: d.stat().st_mtime)


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def _size(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except OSError:
        return None


def read_state(run_dir: Path) -> dict[str, Any]:
    """first_event, settled (closed or a valid, non-stale declaration) from the log (no write)."""
    try:
        log = read_events(run_dir)
        events = log["events"]
        first = any(e.get("type") in FIRST_EVENT_TYPES for e in events)
        closed = any(e.get("type") == "run.finished" for e in events)
        final = fold(events, log["integrity"]).get("final") or {}
    except Exception:  # noqa: BLE001 - an unreadable log reads as: not settled
        return {"first": False, "settled": False, "closed": False}
    declared = bool(final.get("valid")) and not final.get("stale")
    return {"first": first, "settled": closed or declared, "closed": closed}


def _launcher_pid(case_results: Path) -> int | None:
    try:
        text = (case_results / LAUNCHER_PID_FILE).read_text().strip()
    except OSError:
        return None
    return int(text) if text.isdigit() else None


def new_result(case: str, session: str, started: str) -> dict[str, Any]:
    return {
        "schema": 1,
        "case": case,
        "session": session,
        "run_dir": None,
        "started_utc": started,
        "ended_utc": None,
        "trust_dialog_answered": False,
        "first_event_s": None,
        "nudges": [],
        "nudge_count": 0,
        "exit_path": None,
        "launcher_rc": None,
        "verify": None,
        "verify_clean": None,
        "leftover": [],
        "killed": [],
        "tmux_session_killed": False,
        "aborted": False,
        "error": None,
    }


# --- one case --------------------------------------------------------------------------------


def drive_case(
    case: str,
    cfg: Config,
    *,
    tmux: Any,
    ps: Callable[[], ProcTable],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    stop: Any = None,
    session_suffix: str | None = None,
) -> dict[str, Any]:
    """Run one case to its end; never raises (problems go to ``error``)."""
    stop = stop or _NeverStop()
    suffix = session_suffix or secrets.token_hex(3)
    session = f"ailsa-team-{case}-{suffix}"
    result = new_result(case, session, clock.utc())
    if not NAME_RE.match(case) or not NAME_RE.match(session):
        result["error"] = "invalid_name"
        result["exit_path"] = "no_start"
        result["ended_utc"] = clock.utc()
        return result
    state: dict[str, Any] = {"snapshot": {}, "pid": None, "run_dir": None}
    try:
        _drive(case, cfg, session, result, state, tmux, ps, signal_fn, clock, stop)
    except Exception as exc:  # noqa: BLE001 - a case never takes the batch down
        result["error"] = f"{type(exc).__name__}: {exc}"
        try:
            _end_sequence(cfg, session, result, state, tmux, ps, signal_fn, clock, term_only=True)
        except Exception:  # noqa: BLE001
            pass
    try:
        _finish(cfg, case, session, result, state, tmux, ps, signal_fn, clock)
    except Exception as exc:  # noqa: BLE001
        result["error"] = result["error"] or f"{type(exc).__name__}: {exc}"
    result["ended_utc"] = clock.utc()
    return result


def _launcher_alive(
    table: ProcTable, pid: int | None, case_dir: Path
) -> bool:
    """The recorded pid still looks like this case's interactive launcher."""
    if pid is None or pid not in table:
        return False
    args = table[pid][1]
    return bool(LAUNCHER_RE.search(args)) and str(case_dir) in args


def _drive(
    case: str,
    cfg: Config,
    session: str,
    result: dict[str, Any],
    state: dict[str, Any],
    tmux: Any,
    ps: Callable[[], ProcTable],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    stop: Any,
) -> None:
    case_results = cfg.results / case
    case_dir = cfg.data_dir / case
    state["case_dir"] = case_dir
    command = shlex.join(["bash", str(cfg.runner), str(case_dir), str(case_results), cfg.mode])
    case_results.mkdir(parents=True, exist_ok=True)
    tmux.new_session(session, command, cfg.env)
    t0 = clock.monotonic()
    last_progress = t0
    last_log_change = t0
    sig: tuple[int | None, float | None] | None = None
    log_size: int | None = None
    settled = False
    first_seen = False
    hard_limit = cfg.time_limit_s + cfg.launcher_wait_s + cfg.exit_grace_s
    while True:
        now = clock.monotonic()
        elapsed = now - t0
        if stop.is_set():
            result["aborted"] = True
            _end_sequence(cfg, session, result, state, tmux, ps, signal_fn, clock, term_only=True)
            return
        table = ps()
        if state["pid"] is None:
            cand = _launcher_pid(case_results)
            if cand is not None and _launcher_alive(table, cand, case_dir):
                state["pid"] = cand
        pid = state["pid"]
        if pid is not None and not _launcher_alive(table, pid, case_dir):
            result["exit_path"] = result["exit_path"] or (
                "exit_command" if state.get("exit_sent") else "launcher_ended"
            )
            late_dir = state["run_dir"] or find_run_dir(case_results)
            if late_dir is not None:
                result["run_dir"] = str(late_dir)
            if not first_seen and not (late_dir and read_state(late_dir)["first"]):
                result["exit_path"] = "no_start"
                result["error"] = result["error"] or "launcher ended before the run started"
            return
        if pid is None and not tmux.has_session(session):
            result["exit_path"] = "no_start"
            result["error"] = "session ended before the launcher started"
            return
        if state["run_dir"] is None:
            state["run_dir"] = find_run_dir(case_results)
            if state["run_dir"] is not None:
                result["run_dir"] = str(state["run_dir"])
        run_dir: Path | None = state["run_dir"]
        if pid is not None:
            snap: dict[int, str] = state["snapshot"]
            for child in [pid, *descendants(table, pid)]:
                if len(snap) < SNAPSHOT_CAP:
                    snap[child] = table[child][1]
        # progress and settled
        if run_dir is not None:
            size = _size(run_dir / EVENTS)
            sig_now = (size, _mtime(run_dir / HEARTBEAT))
            if sig_now != sig:
                sig = sig_now
                last_progress = now
            if size != log_size:
                log_size = size
                last_log_change = now
                st = read_state(run_dir)
                settled = st["settled"]
                if st["first"] and not first_seen:
                    first_seen = True
                    result["first_event_s"] = round(elapsed, 1)
            if (run_dir / FINISHED).exists():
                settled = True
        if not first_seen:
            screen = tmux.capture(session) or ""
            if BYPASS_RE.search(screen):
                result["error"] = "bypass_warning"
                _end_sequence(
                    cfg, session, result, state, tmux, ps, signal_fn, clock, term_only=True
                )
                return
            if TRUST_RE.search(screen) and not result["trust_dialog_answered"]:
                tmux.send_enter(session)
                result["trust_dialog_answered"] = True
            if elapsed > cfg.first_event_s:
                result["error"] = "no run.bound or session.started event within first_event_s"
                result["exit_path"] = "no_start"
                _end_sequence(
                    cfg, session, result, state, tmux, ps, signal_fn, clock, term_only=True
                )
                result["exit_path"] = "no_start"
                return
        elif settled:
            if now - last_log_change >= cfg.exit_grace_s:
                _end_sequence(cfg, session, result, state, tmux, ps, signal_fn, clock)
                return
        elif (
            now - last_progress >= cfg.stall_s
            and len(result["nudges"]) < cfg.max_nudges
            and pid is not None
        ):
            hp = harness_pids(table, pid, run_dir)
            busy = any(
                is_busy(table[c][1], c, harness_pids=hp)
                for c in descendants(table, pid)
                if c in table
            )
            if not busy:
                tmux.send_literal(session, TEAM_NUDGE)
                tmux.send_enter(session)
                result["nudges"].append({"utc": clock.utc(), "text": TEAM_NUDGE})
                result["nudge_count"] = len(result["nudges"])
                last_progress = now
        if elapsed > hard_limit:
            _end_sequence(cfg, session, result, state, tmux, ps, signal_fn, clock)
            return
        clock.sleep(cfg.poll_s)


def _wait_gone(
    cfg: Config, state: dict[str, Any], ps: Callable[[], ProcTable], clock: Any, seconds: float
) -> bool:
    """Wait up to ``seconds`` for the launcher to end; True when it is gone."""
    step = max(1.0, min(cfg.poll_s, 5.0))
    deadline = clock.monotonic() + seconds
    while True:
        if not _launcher_alive(ps(), state["pid"], state["case_dir"]):
            return True
        if clock.monotonic() >= deadline:
            return False
        clock.sleep(step)


def _end_sequence(
    cfg: Config,
    session: str,
    result: dict[str, Any],
    state: dict[str, Any],
    tmux: Any,
    ps: Callable[[], ProcTable],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    *,
    term_only: bool = False,
) -> None:
    """End the launcher: /exit, a second /exit, SIGTERM, SIGKILL; each step is recorded."""
    pid = state["pid"]
    if pid is None or not _launcher_alive(ps(), pid, state["case_dir"]):
        result["exit_path"] = result["exit_path"] or "launcher_ended"
        return
    if not term_only:
        for _ in range(2):
            tmux.send_literal(session, "/exit")
            tmux.send_enter(session)
            state["exit_sent"] = True
            result["exit_path"] = "exit_command"
            wait = cfg.launcher_wait_s if _ == 0 else max(cfg.launcher_wait_s / 3, 1.0)
            if _wait_gone(cfg, state, ps, clock, wait):
                return
    # Re-validate right before every signal: the pid must still be this case's launcher.
    if _launcher_alive(ps(), pid, state["case_dir"]):
        signal_fn(pid, signal.SIGTERM)
        result["exit_path"] = "sigterm"
        if _wait_gone(cfg, state, ps, clock, cfg.term_grace_s):
            return
    if _launcher_alive(ps(), pid, state["case_dir"]):
        signal_fn(pid, signal.SIGKILL)
        result["exit_path"] = "sigkill"
        _wait_gone(cfg, state, ps, clock, 10)


def _finish(
    cfg: Config,
    case: str,
    session: str,
    result: dict[str, Any],
    state: dict[str, Any],
    tmux: Any,
    ps: Callable[[], ProcTable],
    signal_fn: Callable[[int, int], None],
    clock: Any,
) -> None:
    """After the end: collect the launcher's exit code, then close the tmux session by name."""
    case_results = cfg.results / case
    deadline = clock.monotonic() + META_WAIT_S
    meta = case_results / "meta.json"
    while not meta.exists() and clock.monotonic() < deadline and tmux.has_session(session):
        clock.sleep(2)
    try:
        rc = json.loads(meta.read_text()).get("launcher_rc")
        result["launcher_rc"] = rc if isinstance(rc, int) else None
    except (OSError, ValueError):
        result["launcher_rc"] = None
    if tmux.has_session(session):
        tmux.kill_session(session)
        result["tmux_session_killed"] = True
