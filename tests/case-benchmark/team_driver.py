"""Unattended driver for interactive team runs (D-05 route b), batch operation.

Runs each case as an interactive team run: ``blind_case_team.sh`` starts inside a fresh
detached tmux session, the driver answers the workspace-trust dialog, watches the run record,
types ``/exit`` once the run is settled, waits for the launcher to copy transcripts and render,
sweeps the leftover processes of that run only, and writes post-run evidence next to the run.

Usage:
  python team_driver.py caseA caseB ...                 # explicit list of dataset folder names
  python team_driver.py caseA -k 2 --mode smoke --results /abs/path/outside/any/repo
Env:
  CASE_DATA_DIR        (required) dir containing the dataset folders
  CLAUDE_MODEL         (required) model id; a results root holding runs of another model is
                       refused
  CLAUDE_BIN           (required) absolute path of the pinned Claude Code binary
  CASE_RESULTS_DIR     results root (default as blind_case_batch.py); it must lie outside any
                       repository, because the harness loads the CLAUDE.md of every parent
  CASE_RUN_TIME_LIMIT_S  time limit of one run in seconds (default 9000)
  CASE_PROJECT_DIR     ailsa repo root; its .venv/bin/ailsa is used when present
  CASE_ANSWERKEY_PATHS / CASE_STASH_DIR   optional lockout, as in blind_case_batch.py

Post-run evidence per case, in <results>/<case>/: ``driver.json`` (always, with ``terminal``
and ``end_reason``; nudges typed into the session are recorded there with time and text and
are counted by the D-07 gate, which fails any nudged run), ``mechanics.json``, ``mechanics.md``.
``<results>/summary.tsv`` lists all cases. Cases with ``meta.json`` or a terminal
``driver.json`` are skipped on a re-run.

Process safety (the compute host is shared): the driver signals only the pid it read from the
run's own ``launcher.pid`` after re-checking that the process still looks like this case's
interactive launcher, descendants it saw below that launcher (same pid and identical
arguments) and harnesses carrying this run's exact ``--settings <run_dir>/hooks.json``. It never
matches processes by name alone.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shlex
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ailsa.record.events import EVENTS, FINISHED, HEARTBEAT, HOOKS_SETTINGS, MARKER
from ailsa.record.fold import fold
from ailsa.record.log import read_events
from ailsa.record.mechanics import DRIVER_MAX_NUDGES, DRIVER_NUDGE_PREFIX

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import blind_case_batch as bcb  # noqa: E402  (has_dataset, lockout, restore, foreign_runs)
from gitguard import INSIDE, OUTSIDE, git_worktree_state  # noqa: E402

NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]+$")  # tmux session names: '.' is not allowed
ENV_FILE = ".team-env.sh"
TRUST_RE = re.compile(r"do you trust|trust this folder|trust the files", re.IGNORECASE)
BYPASS_RE = re.compile(r"bypass permissions mode", re.IGNORECASE)
# The interactive form of the watchdog's launcher pattern.
LAUNCHER_RE = re.compile(r"(^|[ /])ailsa run start .* --skill ailsa --interactive --blin[d]( |$)")

TEAM_NUDGE = (
    DRIVER_NUDGE_PREFIX
    + " No progress for a while. Check ailsa run status and the team's state, then continue"
    " the CASE workflow: message the specialist whose step is pending. A solver round"
    " that is still running is the LSD engineer's to wait for (ailsa lsd wait) and report."
    " Specialist steps stay with the specialists. End with ailsa run finalize, then"
    " ailsa run close --reason \"result declared\""
    " (or ailsa run close --reason ... when no result can be declared)."
)

# Busy detection looks at the executable, never at the argument text: the harness and the shell
# wrappers carry the fence and the command text ("ailsa run finalize", "LSD", ...).
BUSY_EXES = frozenset({"ailsa", "LSD", "outlsd"})
PYTHON_EXE_RE = re.compile(r"^python(\d+(\.\d+)*)?$")
WRAPPER_EXES = frozenset({"bash", "sh", "dash", "zsh", "tmux", "env", "nice", "timeout"})

SNAPSHOT_CAP = 2000
LAUNCHER_PID_FILE = "launcher.pid"
META_WAIT_S = 60.0
PS_FAIL_LIMIT = 20  # consecutive failed ps polls before the driver gives up on a case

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
    """Thin tmux wrapper; every call is one argv list with stdin from /dev/null.

    Each driver talks to its own tmux server (private socket ``ailsa-bench-<pid>``), so no stale
    server-wide variables of an older server leak into a blind run.
    """

    def __init__(self, socket: str | None = None) -> None:
        self.socket = socket or f"ailsa-bench-{os.getpid()}"

    def _run(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["tmux", "-L", self.socket, *argv],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def new_session(self, name: str, command: str, env: Mapping[str, str] | None = None) -> None:
        """Start a detached session; the environment never travels in argv (see the env file)."""
        assert not env, "the environment goes through the env file, not tmux argv"
        self._run("new-session", "-d", "-s", name, "-x", "200", "-y", "50", command)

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

    def kill_server(self) -> None:
        """End this driver's private tmux server; a missing tmux or server is no problem."""
        try:
            self._run("kill-server")
        except (OSError, subprocess.SubprocessError):
            pass


# --- process seam ----------------------------------------------------------------------------


def ps_table() -> ProcTable | None:
    """pid -> (ppid, args) of every process; None when ps fails (no liveness decision then)."""
    try:
        out = subprocess.run(
            ["ps", "-ww", "-A", "-o", "pid=", "-o", "ppid=", "-o", "args="],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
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


def _run_names(case_results: Path) -> frozenset[str]:
    """Names of the run folders already present (an earlier attempt's)."""
    try:
        return frozenset(
            d.name for d in (case_results / "ailsa-runs").iterdir() if d.is_dir()
        )
    except OSError:
        return frozenset()


def find_run_dir(case_results: Path, exclude: frozenset[str] = frozenset()) -> Path | None:
    """The newest run folder of this case's own workspace (not an excluded one), or None."""
    ws = case_results / "ailsa-runs"
    try:
        cands = [
            d for d in ws.iterdir()
            if d.is_dir() and d.name not in exclude and (d / MARKER).exists()
        ]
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


def _harness_evidence(event: Mapping[str, Any]) -> bool:
    """True for an event only the harness can produce: the launcher's own run.bound is not."""
    kind = event.get("type")
    if kind == "session.started":
        return True
    if kind == "run.bound":
        return (event.get("payload") or {}).get("via") != "launcher"
    return False


def read_state(run_dir: Path) -> dict[str, Any]:
    """first_event, settled (closed or a valid, non-stale declaration) from the log (no write)."""
    try:
        log = read_events(run_dir)
        events = log["events"]
        first = any(_harness_evidence(e) for e in events)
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


def _session_name(case: str, suffix: str) -> str:
    """tmux session name of a case: '.' becomes '_' (tmux reads it as a window separator)."""
    return f"ailsa-team-{case.replace('.', '_')}-{suffix}"


def _write_env_file(case_results: Path, env: Mapping[str, str]) -> Path:
    """The runner's environment as a 0600 file the tmux command sources (never in argv)."""
    target = case_results / ENV_FILE
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        os.fchmod(fh.fileno(), 0o600)
        for key, value in env.items():
            fh.write(f"export {key}={shlex.quote(value)}\n")
    return target


def drive_case(
    case: str,
    cfg: Config,
    *,
    tmux: Any,
    ps: Callable[[], ProcTable | None],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    stop: Any = None,
    session_suffix: str | None = None,
) -> dict[str, Any]:
    """Run one case to its end; never raises (problems go to ``error``)."""
    stop = stop or _NeverStop()
    suffix = session_suffix or secrets.token_hex(3)
    session = _session_name(case, suffix)
    result = new_result(case, session, clock.utc())
    if not NAME_RE.match(case) or not SESSION_RE.match(session):
        result["error"] = "invalid_name"
        result["exit_path"] = "no_start"
        result["ended_utc"] = clock.utc()
        return result
    state: dict[str, Any] = {
        "snapshot": {}, "pid": None, "run_dir": None, "stale_runs": frozenset(),
    }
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
    if not LAUNCHER_RE.search(args):
        return False
    return any(_same_path(el, case_dir) for el in _argv(args))


def _same_path(element: str, case_dir: Path) -> bool:
    """An argv element names case_dir (trailing slash, relative or symlinked spelling)."""
    if not element or element.startswith("-"):
        return False
    if os.path.normpath(element) == os.path.normpath(str(case_dir)):
        return True
    try:
        return Path(element).resolve() == Path(case_dir).resolve()
    except (OSError, RuntimeError):
        return False


def _table(ps: Callable[[], ProcTable | None], clock: Any, tries: int = 3) -> ProcTable | None:
    """The process table, retried a few times; None when ps keeps failing (no decision)."""
    for attempt in range(tries):
        table = ps()
        if table is not None:
            return table
        if attempt < tries - 1:
            clock.sleep(1)
    return None


def _set_aside_stale(
    case_results: Path,
    case_dir: Path,
    state: dict[str, Any],
    result: dict[str, Any],
    ps: Callable[[], ProcTable | None],
    clock: Any,
) -> bool:
    """Keep an earlier attempt out of this one; False when the start must be refused.

    A launcher.pid left by an earlier attempt is moved into ``stale-<UTC>/`` (never deleted)
    and the run folders already present are remembered, so this attempt adopts neither. A
    leftover pid that still is this case's live launcher refuses the start.
    """
    state["stale_runs"] = _run_names(case_results)
    pid_file = case_results / LAUNCHER_PID_FILE
    if not pid_file.exists():
        return True
    old_pid = _launcher_pid(case_results)
    table = _table(ps, clock)
    if old_pid is not None and table is not None and _launcher_alive(table, old_pid, case_dir):
        result["error"] = f"stale_attempt: launcher {old_pid} of an earlier attempt still runs"
        result["exit_path"] = "no_start"
        return False
    target = case_results / f"stale-{clock.utc()}"
    target.mkdir(parents=True, exist_ok=True)
    pid_file.replace(target / LAUNCHER_PID_FILE)
    return True


def _drive(
    case: str,
    cfg: Config,
    session: str,
    result: dict[str, Any],
    state: dict[str, Any],
    tmux: Any,
    ps: Callable[[], ProcTable | None],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    stop: Any,
) -> None:
    case_results = cfg.results / case
    case_dir = cfg.data_dir / case
    state["case_dir"] = case_dir
    case_results.mkdir(parents=True, exist_ok=True)
    if not _set_aside_stale(case_results, case_dir, state, result, ps, clock):
        return
    env_file = _write_env_file(case_results, cfg.env)
    runner = shlex.join(["bash", str(cfg.runner), str(case_dir), str(case_results), cfg.mode])
    command = shlex.join(
        ["bash", "-c", f"set -a; . {shlex.quote(str(env_file))}; set +a; exec {runner}"]
    )
    tmux.new_session(session, command)
    t0 = clock.monotonic()
    last_progress = t0
    last_log_change = t0
    sig: tuple[int | None, float | None] | None = None
    log_size: int | None = None
    settled = False
    first_seen = False
    ps_failures = 0
    hard_limit = cfg.time_limit_s + cfg.launcher_wait_s + cfg.exit_grace_s
    while True:
        now = clock.monotonic()
        elapsed = now - t0
        if stop.is_set():
            result["aborted"] = True
            _end_sequence(cfg, session, result, state, tmux, ps, signal_fn, clock, term_only=True)
            return
        table = ps()
        if table is None:  # ps failed: no liveness decision this round
            ps_failures += 1
            if ps_failures >= PS_FAIL_LIMIT:
                result["error"] = result["error"] or "ps failed repeatedly"
                result["exit_path"] = result["exit_path"] or "no_start"
                return
            _pause(stop, clock, cfg.poll_s)
            continue
        ps_failures = 0
        if state["pid"] is None:
            cand = _launcher_pid(case_results)
            if cand is not None and _launcher_alive(table, cand, case_dir):
                state["pid"] = cand
        pid = state["pid"]
        if pid is not None and not _launcher_alive(table, pid, case_dir):
            result["exit_path"] = result["exit_path"] or (
                "exit_command" if state.get("exit_sent") else "launcher_ended"
            )
            late_dir = state["run_dir"] or find_run_dir(case_results, state["stale_runs"])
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
            state["run_dir"] = find_run_dir(case_results, state["stale_runs"])
            if state["run_dir"] is not None:
                result["run_dir"] = str(state["run_dir"])
        run_dir: Path | None = state["run_dir"]
        if pid is not None:
            snap: dict[int, str] = state["snapshot"]
            for old_pid in [k for k, a in snap.items() if k not in table or table[k][1] != a]:
                del snap[old_pid]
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
        _pause(stop, clock, cfg.poll_s)


def _pause(stop: Any, clock: Any, seconds: float) -> None:
    """Wait one poll; a stop event, when it can wait, ends the wait the moment it is set."""
    waiter = getattr(stop, "wait", None)
    if waiter is not None:
        waiter(seconds)
    else:
        clock.sleep(seconds)


def _wait_gone(
    cfg: Config,
    state: dict[str, Any],
    ps: Callable[[], ProcTable | None],
    clock: Any,
    seconds: float,
) -> bool:
    """Wait up to ``seconds`` for the launcher to end; True when it is gone."""
    step = max(1.0, min(cfg.poll_s, 5.0))
    deadline = clock.monotonic() + seconds
    while True:
        table = ps()
        if table is not None and not _launcher_alive(table, state["pid"], state["case_dir"]):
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
    ps: Callable[[], ProcTable | None],
    signal_fn: Callable[[int, int], None],
    clock: Any,
    *,
    term_only: bool = False,
) -> None:
    """End the launcher: /exit, a second /exit, SIGTERM, SIGKILL; each step is recorded."""
    pid = state["pid"]
    if pid is None:
        result["exit_path"] = result["exit_path"] or "launcher_ended"
        return
    table = _table(ps, clock)
    if table is None:  # ps keeps failing: no decision, no signal
        return
    if not _launcher_alive(table, pid, state["case_dir"]):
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
    table = _table(ps, clock)
    if table is not None and _launcher_alive(table, pid, state["case_dir"]):
        signal_fn(pid, signal.SIGTERM)
        result["exit_path"] = "sigterm"
        if _wait_gone(cfg, state, ps, clock, cfg.term_grace_s):
            return
    table = _table(ps, clock)
    if table is not None and _launcher_alive(table, pid, state["case_dir"]):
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
    ps: Callable[[], ProcTable | None],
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
    try:
        result["leftover"], result["killed"] = sweep_run(
            state["run_dir"], state["snapshot"], state["pid"], ps=ps, signal_fn=signal_fn,
            clock=clock,
        )
    finally:
        if tmux.has_session(session):
            tmux.kill_session(session)
            result["tmux_session_killed"] = True
        (case_results / ENV_FILE).unlink(missing_ok=True)  # the tokens do not stay on disk


# --- sweep -----------------------------------------------------------------------------------


def sweep_run(
    run_dir: Path | str | None,
    snapshot: Mapping[int, str],
    launcher_pid: int | None,
    *,
    ps: Callable[[], ProcTable | None],
    signal_fn: Callable[[int, int], None],
    clock: Any = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Find and end what this run left behind; returns (leftover, killed).

    Candidates are (a) pids seen below this run's launcher that are still alive with identical
    arguments, and (b) processes carrying this run's own ``--settings <run_dir>/hooks.json``.
    Nothing else is ever signalled.
    """
    clock = clock or Clock()
    own = os.getpid()

    def candidates() -> dict[int, str] | None:
        table = _table(ps, clock)
        if table is None:
            return None
        found = {
            pid: table[pid][1]
            for pid, args in snapshot.items()
            if pid in table and table[pid][1] == args and pid != own
        }
        if run_dir is not None:
            marker = f"--settings {run_dir}/{HOOKS_SETTINGS}"
            for pid, (_ppid, args) in table.items():
                if marker in args and pid != own:
                    found[pid] = args
        return found

    leftover_map = candidates() or {}
    leftover = [{"pid": p, "args": a} for p, a in sorted(leftover_map.items())]
    killed: list[dict[str, Any]] = []
    for pid, args in sorted(leftover_map.items()):
        signal_fn(pid, signal.SIGTERM)
        killed.append({"pid": pid, "args": args, "signal": "SIGTERM"})
    if leftover_map:
        clock.sleep(2)
        survivors = candidates() or {}
        for entry in killed:
            if survivors.get(entry["pid"]) == entry["args"]:
                signal_fn(entry["pid"], signal.SIGKILL)
                entry["signal"] = "SIGKILL"
    return leftover, killed


# --- end marker and post-run evidence ---------------------------------------------------------

DEADLINE_RE = re.compile(r"time[ _-]?limit|deadline", re.IGNORECASE)


def _record_facts(run_dir: Path | str | None) -> tuple[bool, bool]:
    """(declared, deadline) from the folded record: a valid non-stale declaration; a close or
    attempt end that names the time limit or the deadline."""
    if not run_dir:
        return False, False
    try:
        log = read_events(Path(run_dir))
        events = log["events"]
        final = fold(events, log["integrity"]).get("final") or {}
    except Exception:  # noqa: BLE001
        return False, False
    declared = bool(final.get("valid")) and not final.get("stale")
    reasons: list[str] = []
    ended = [e for e in events if e.get("type") == "run.attempt.ended"]
    if ended:
        reasons.append(str((ended[-1].get("payload") or {}).get("reason") or ""))
    for e in events:
        if e.get("type") == "run.finished":
            reasons.append(str((e.get("payload") or {}).get("reason") or ""))
    return declared, any(DEADLINE_RE.search(r) for r in reasons)


def end_reason(result: Mapping[str, Any]) -> str:
    """Why the case ended; first match wins (see the post-run evidence contract)."""
    if result.get("aborted"):
        return "aborted"
    if result.get("exit_path") == "no_start":
        return "no_start"
    if result.get("error"):
        return "error"
    declared, deadline = _record_facts(result.get("run_dir"))
    if declared:
        return "declared"
    if deadline:
        return "deadline"
    if result.get("exit_path") in ("sigterm", "sigkill"):
        return "forced"
    return "closed"


def finalize_result(result: dict[str, Any]) -> dict[str, Any]:
    result["terminal"] = True
    result["end_reason"] = end_reason(result)
    return result


def write_driver_json(case_results: Path, result: Mapping[str, Any]) -> None:
    case_results.mkdir(parents=True, exist_ok=True)
    target = case_results / "driver.json"
    tmp = case_results / ".driver.json.tmp"
    tmp.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    os.replace(tmp, target)


def _ailsa(ailsa_bin: str, args: list[str], workspace: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, AILSA_WORKSPACE=str(workspace))
    return subprocess.run(
        [ailsa_bin, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )


def post_run(case_results: Path, result: dict[str, Any], ailsa_bin: str) -> None:
    """verify and mechanics of the run; both land next to the run, never inside it."""
    run_dir = result.get("run_dir")
    if not run_dir:
        return
    ws = case_results / "ailsa-runs"
    try:
        proc = _ailsa(ailsa_bin, ["run", "verify", "--run", run_dir, "--format", "json"], ws)
        try:
            result["verify"] = json.loads(proc.stdout)
        except ValueError:
            result["verify"] = None
        result["verify_clean"] = proc.returncode == 0 and result["verify"] is not None
    except (OSError, subprocess.SubprocessError) as exc:
        result["verify"] = None
        result["verify_clean"] = None
        result["error"] = result["error"] or f"verify failed: {type(exc).__name__}"
    write_driver_json(case_results, result)  # mechanics reads nudges from it
    try:
        js = _ailsa(ailsa_bin, ["run", "mechanics", "--run", run_dir, "--format", "json"], ws)
        (case_results / "mechanics.json").write_text(js.stdout)
        md = _ailsa(ailsa_bin, ["run", "mechanics", "--run", run_dir], ws)
        (case_results / "mechanics.md").write_text(md.stdout)
    except (OSError, subprocess.SubprocessError):
        pass


def run_case(
    case: str,
    cfg: Config,
    ailsa_bin: str,
    *,
    stop: Any,
    seams: Mapping[str, Any],
) -> dict[str, Any]:
    """One case start to finish; writes driver.json on every path."""
    case_results = cfg.results / case
    try:
        result = drive_case(case, cfg, stop=stop, **seams)
    except Exception as exc:  # noqa: BLE001 - drive_case does not raise; belt and braces
        result = new_result(case, "", datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
        result["error"] = f"{type(exc).__name__}: {exc}"
    finalize_result(result)
    write_driver_json(case_results, result)
    try:
        post_run(case_results, result, ailsa_bin)
    except Exception as exc:  # noqa: BLE001
        result["error"] = result["error"] or f"post_run: {type(exc).__name__}: {exc}"
    write_driver_json(case_results, result)
    return result


# --- batch entry -----------------------------------------------------------------------------


def _seams() -> dict[str, Any]:
    return {"tmux": Tmux(), "ps": ps_table, "signal_fn": send_signal, "clock": Clock()}


def _is_done(case_results: Path) -> bool:
    if (case_results / "meta.json").exists():
        return True
    try:
        return bool(json.loads((case_results / "driver.json").read_text()).get("terminal"))
    except (OSError, ValueError):
        return False


def _runtime_s(case_results: Path) -> str:
    try:
        meta = json.loads((case_results / "meta.json").read_text())
        if meta.get("runtime_s") is not None:
            return str(meta["runtime_s"])
    except (OSError, ValueError):
        pass
    try:
        drv = json.loads((case_results / "driver.json").read_text())
        fmt = "%Y-%m-%dT%H:%M:%SZ"
        a = datetime.strptime(drv["started_utc"], fmt)
        b = datetime.strptime(drv["ended_utc"], fmt)
        return str(int((b - a).total_seconds()))
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def write_summary(results: Path) -> Path:
    rows = ["case\texit_path\tnudges\tverify_clean\tleftover\truntime_s\toutcome"]
    for drv_path in sorted(results.glob("*/driver.json")):
        case_results = drv_path.parent
        try:
            drv = json.loads(drv_path.read_text())
        except (OSError, ValueError):
            continue
        outcome = ""
        try:
            outcome = json.loads((case_results / "meta.json").read_text()).get("outcome") or ""
        except (OSError, ValueError):
            pass
        rows.append(
            "\t".join(
                [
                    case_results.name,
                    str(drv.get("exit_path")),
                    str(drv.get("nudge_count")),
                    str(drv.get("verify_clean")),
                    str(len(drv.get("leftover") or [])),
                    _runtime_s(case_results),
                    str(outcome),
                ]
            )
        )
    target = results / "summary.tsv"
    target.write_text("\n".join(rows) + "\n")
    return target


def _env_for_runner(ailsa_bin: str, time_limit_s: int) -> dict[str, str]:
    env: dict[str, str] = {}
    for key, value in os.environ.items():
        if key in ("PATH", "HOME", "USER", "LANG", "LC_ALL", "CASE_PROJECT_DIR",
                   "CASE_ANSWERKEY_DIR") or key.startswith(("CLAUDE_", "ANTHROPIC_")) \
                or key.endswith("_DATABASE"):  # the reference-DB choice
            env[key] = value
    env["AILSA_BIN"] = ailsa_bin
    env["CASE_RUN_TIME_LIMIT_S"] = str(time_limit_s)
    return env


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Drive interactive team runs unattended.")
    ap.add_argument("cases", nargs="+")
    ap.add_argument("-k", "--concurrency", type=int, default=1)
    ap.add_argument("--mode", default="full", choices=["full", "smoke"])
    ap.add_argument("--results", default=bcb.RESULTS_DEFAULT)
    ap.add_argument("--stall-s", type=float, default=900)
    ap.add_argument(
        "--max-nudges", type=int, default=DRIVER_MAX_NUDGES,
        help="Operational rescue cap: a nudged run still fails the D-07 gate.",
    )
    ap.add_argument("--exit-grace-s", type=float, default=30)
    ap.add_argument("--launcher-wait-s", type=float, default=180)
    ap.add_argument("--first-event-s", type=float, default=300)
    ap.add_argument("--poll-s", type=float, default=15)
    args = ap.parse_args(argv)

    data = os.environ.get("CASE_DATA_DIR", "")
    if not data or not Path(data).is_dir():
        sys.exit("CASE_DATA_DIR is unset or not a directory")
    if re.search(r"\s", data):
        sys.exit("CASE_DATA_DIR contains whitespace; the launcher is recognised by its "
                 "argv in ps output, which cannot be matched for such a path")
    if re.search(r"\s", str(args.results)):
        sys.exit("the results path contains whitespace; the launcher is recognised by its "
                 "argv in ps output, which cannot be matched for such a path")
    model = os.environ.get("CLAUDE_MODEL", "")
    if not model:
        sys.exit("CLAUDE_MODEL is unset; a benchmark run must name its model")
    claude_bin = os.environ.get("CLAUDE_BIN", "")
    if not os.path.isabs(claude_bin) or not os.access(claude_bin, os.X_OK):
        sys.exit("CLAUDE_BIN must be the absolute path of an executable Claude Code binary")
    results = Path(args.results).absolute()
    git_state = git_worktree_state(results)
    if git_state == INSIDE:
        sys.exit(f"results folder {results} lies inside a git work tree; use one outside any "
                 "repository (the harness would load its CLAUDE.md)")
    if git_state != OUTSIDE:
        sys.exit(f"git could not tell whether results folder {results} lies inside a git work "
                 "tree (a git error is no evidence of being outside); refusing")
    bad = bcb.foreign_runs(results, model)
    if bad:
        sys.exit(f"{results} already holds {len(bad)} run(s) not recorded as {model} "
                 f"(e.g. {bad[0]}); a series must not mix models. Name a new results folder.")
    results.mkdir(parents=True, exist_ok=True)

    project = Path(os.environ.get("CASE_PROJECT_DIR") or HERE.parent.parent)
    venv_ailsa = project / ".venv" / "bin" / "ailsa"
    ailsa_bin = str(venv_ailsa) if venv_ailsa.exists() else "ailsa"
    try:
        time_limit = int(os.environ.get("CASE_RUN_TIME_LIMIT_S", "9000"))
    except ValueError:
        sys.exit("CASE_RUN_TIME_LIMIT_S must be an integer")
    cfg = Config(
        results=results, data_dir=Path(data), runner=HERE / "blind_case_team.sh",
        env=_env_for_runner(ailsa_bin, time_limit), mode=args.mode, stall_s=args.stall_s,
        max_nudges=args.max_nudges, exit_grace_s=args.exit_grace_s,
        launcher_wait_s=args.launcher_wait_s, first_event_s=args.first_event_s,
        poll_s=args.poll_s, time_limit_s=time_limit,
    )
    stop = threading.Event()

    def on_signal(signum: int, frame: Any) -> None:
        stop.set()

    old = {
        signal.SIGTERM: signal.signal(signal.SIGTERM, on_signal),
        signal.SIGINT: signal.signal(signal.SIGINT, on_signal),
    }
    total = len(args.cases)
    print(f"Team driver: {total} cases, k={args.concurrency}, mode={args.mode}, "
          f"data={data}", flush=True)
    seams = _seams()
    done_n = 0

    def work(case: str) -> tuple[str, str]:
        case_results = results / case
        if _is_done(case_results):
            return case, "skip(done)"
        if not NAME_RE.match(case) or not bcb.has_dataset(Path(data) / case):
            return case, "skip(no-dataset)"
        if stop.is_set():
            return case, "skip(stopped)"
        res = run_case(case, cfg, ailsa_bin, stop=stop, seams=seams)
        return case, (
            f"exit_path={res.get('exit_path')} end_reason={res.get('end_reason')} "
            f"nudges={res.get('nudge_count')} verify_clean={res.get('verify_clean')} "
            f"leftover={len(res.get('leftover') or [])}"
        )

    # The watchdog stops and checks this series' driver only through this pid file.
    bcb.write_batch_pid(results)
    bcb.lockout()
    try:
        with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as ex:
            pending = {ex.submit(work, c) for c in args.cases}
            while pending:
                finished, pending = wait(pending, timeout=1.0, return_when=FIRST_COMPLETED)
                for fut in finished:
                    done_n += 1
                    name, line = fut.result()
                    print(f"[{done_n}/{total}] {name}: {line}", flush=True)
    finally:
        kill_server = getattr(seams["tmux"], "kill_server", None)
        if kill_server is not None:
            kill_server()
        bcb.restore()
        bcb.remove_batch_pid(results)
        for sig, handler in old.items():
            signal.signal(sig, handler)
    write_summary(results)
    print(f"\nWrote {results}/summary.tsv", flush=True)
    return 1 if stop.is_set() else 0


if __name__ == "__main__":
    sys.exit(main())
