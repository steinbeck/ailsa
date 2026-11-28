"""Tests of the interactive team runner and its tmux driver (fakes only, no real tmux/claude)."""

from __future__ import annotations

import json
import os
import pty
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "tests" / "case-benchmark"
TEAM_SH = BENCH / "blind_case_team.sh"

needs_bash = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


# --- runner contract -----------------------------------------------------------------------


def test_team_runner_launch_line_and_order() -> None:
    text = TEAM_SH.read_text()
    needles = [
        'run start "$CASE_DIR" --skill ailsa --interactive --blind ',
        '--result-file "$RESULTS_DIR/launch.json"',
        '--harness-bin "$CLAUDE_BIN"',
        '-- --teammate-mode in-process --append-system-prompt "$FENCE"',
        "< /dev/tty &",
    ]
    pos = [text.index(n) for n in needles]
    assert pos == sorted(pos)
    assert 'echo "$LPID" > "$RESULTS_DIR/launcher.pid"' in text
    assert 'wait "$LPID"' in text
    assert os.access(TEAM_SH, os.X_OK)


def test_team_runner_forbidden_text() -> None:
    text = TEAM_SH.read_text()
    for bad in ("--resume-attempts", "--deadline", "HEADLESS EXECUTION", "rm -rf"):
        assert bad not in text
    assert not re.search(r"\bCASE\d+\b", text)
    assert "lucy" not in text.lower()
    assert "UNATTENDED TEAM RUN" in text
    assert "BLIND CASE EVALUATION" in text
    assert '"route":"team"' in text or '"route":"team"' in text.replace("\\", "")


def _run_in_pty(argv: list[str], env: dict[str, str]) -> tuple[int, str]:
    pid, fd = pty.fork()
    if pid == 0:  # child: session leader with a controlling terminal
        try:
            os.execvpe(argv[0], argv, env)
        finally:
            os._exit(127)
    out = b""
    while True:
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status), out.decode(errors="replace")


def _fakes(tmp_path: Path) -> dict[str, Path]:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text(
        '#!/bin/sh\n[ "$1" = --version ] && { echo "9.9.9 (Claude Code)"; exit 0; }\nexit 1\n'
    )
    claude.chmod(0o755)
    run_dir = tmp_path / "ws" / "run-1"
    (run_dir / "renderings").mkdir(parents=True)
    (run_dir / "renderings" / "final_results.md").write_text("- SMILES: `CCO`\n")
    ailsa = bindir / "ailsa"
    ailsa.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "a = sys.argv[1:]\n"
        "if a[:2] == ['run', 'start']:\n"
        "    out = a[a.index('--result-file') + 1]\n"
        f"    json.dump({{'run_id': 'r1', 'run_dir': {str(run_dir)!r}, 'exit_code': 0,\n"
        "               'state': 'result_declared', 'attempts': 1, 'reason': None,\n"
        "               'signal': None}, open(out, 'w'))\n"
        "elif a[:2] == ['run', 'status']:\n"
        "    print(json.dumps({'final': {'outcome': 'proposal'}}))\n"
    )
    ailsa.chmod(0o755)
    return {"claude": claude, "ailsa": ailsa}


def _case(tmp_path: Path) -> Path:
    case = tmp_path / "data" / "caseA"
    case.mkdir(parents=True)
    (case / "molecular-formula.txt").write_text("C2H6O\n")
    return case


@needs_bash
def test_team_runner_writes_meta_and_pid(tmp_path: Path) -> None:
    fakes = _fakes(tmp_path)
    case = _case(tmp_path)
    results = tmp_path / "results" / "caseA"
    env = dict(
        os.environ,
        CLAUDE_MODEL="m-test",
        CLAUDE_BIN=str(fakes["claude"]),
        AILSA_BIN=str(fakes["ailsa"]),
        CASE_PROJECT_DIR=str(tmp_path),
    )
    rc, out = _run_in_pty(["bash", str(TEAM_SH), str(case), str(results), "full"], env)
    assert rc == 0, out
    meta = json.loads((results / "meta.json").read_text())
    assert meta["route"] == "team"
    assert meta["model"] == "m-test"
    assert meta["claude_bin"] == str(fakes["claude"])
    assert meta["claude_version"] == "9.9.9 (Claude Code)"
    assert meta["run_id"] == "r1"
    assert meta["run_state"] == "result_declared"
    assert meta["outcome"] == "proposal"
    assert meta["launcher_rc"] == 0
    assert (results / "launcher.pid").read_text().strip().isdigit()
    assert (results / "analysis" / "final_results.md").exists()


@needs_bash
def test_team_runner_refuses_git_worktree(tmp_path: Path) -> None:
    fakes = _fakes(tmp_path)
    case = _case(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, stdin=subprocess.DEVNULL)
    results = repo / "out" / "caseA"
    env = dict(
        os.environ, CLAUDE_MODEL="m-test", CLAUDE_BIN=str(fakes["claude"]),
        AILSA_BIN=str(fakes["ailsa"]),
    )
    rc, _ = _run_in_pty(["bash", str(TEAM_SH), str(case), str(results), "full"], env)
    assert rc == 2
    meta = json.loads((results / "meta.json").read_text())
    assert meta["reason"] == "results_inside_git_worktree"


# --- driver core (fake tmux, fake process table, fake clock) -------------------------------

import importlib.util  # noqa: E402
import signal as _signal  # noqa: E402

from tests.record._fixture_record import build_fixture_record  # noqa: E402


def _load_driver():
    spec = importlib.util.spec_from_file_location("team_driver", BENCH / "team_driver.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["team_driver"] = mod
    spec.loader.exec_module(mod)
    return mod


td = _load_driver()
LPID = 100


class World:
    """Fake host: process table, signals, tmux calls, clock with a scripted tick callback."""

    def __init__(self, tmp_path: Path, case: str = "caseA") -> None:
        self.t = 0.0
        self.case = case
        self.tmp = tmp_path
        self.results = tmp_path / "results"
        self.data = tmp_path / "data"
        self.case_dir = self.data / case
        self.run_dir = self.results / case / "ailsa-runs" / "run-1"
        self.table: dict[int, tuple[int, str]] = {}
        self.signals: list[tuple[int, int]] = []
        self.calls: list[tuple[str, ...]] = []
        self.screens: list[str] = [""]
        self.on_tick = lambda t: None
        self.on_exit = lambda: None
        self.ignore_term = False
        self.session_alive = True
        self.exits = 0

    # launcher
    def launcher_args(self) -> str:
        return (
            f"/v/bin/python3 /v/bin/ailsa run start {self.case_dir} --skill ailsa "
            "--interactive --blind --model m --formula X"
        )

    def start_launcher(self) -> None:
        (self.results / self.case).mkdir(parents=True, exist_ok=True)
        (self.results / self.case / "launcher.pid").write_text(f"{LPID}\n")
        self.table[LPID] = (1, self.launcher_args())

    def kill_launcher(self) -> None:
        self.table.pop(LPID, None)

    def make_run(self, **kw) -> None:
        build_fixture_record(self.run_dir, **kw)

    # seams
    def ps(self):
        return dict(self.table)

    def signal_fn(self, pid: int, sig: int) -> None:
        self.signals.append((pid, sig))
        if sig == _signal.SIGKILL or (sig == _signal.SIGTERM and not self.ignore_term):
            self.table.pop(pid, None)


class FakeClock:
    def __init__(self, world: World) -> None:
        self.w = world

    def monotonic(self) -> float:
        return self.w.t

    def sleep(self, s: float) -> None:
        self.w.t += s
        self.w.on_tick(self.w.t)

    def utc(self) -> str:
        return f"2026-01-01T00:00:{int(self.w.t) % 60:02d}Z"


class FakeTmux:
    def __init__(self, world: World) -> None:
        self.w = world

    def new_session(self, name, command, env):
        self.w.calls.append(("new", name, command))
        self.w.start_launcher()

    def send_literal(self, name, text):
        self.w.calls.append(("literal", name, text))
        if text == "/exit":
            self.w.exits += 1
            self.w.on_exit()

    def send_enter(self, name):
        self.w.calls.append(("enter", name))

    def capture(self, name):
        return self.w.screens.pop(0) if len(self.w.screens) > 1 else self.w.screens[0]

    def has_session(self, name):
        return self.w.session_alive

    def kill_session(self, name):
        self.w.calls.append(("kill", name))
        self.w.session_alive = False


def _cfg(w: World, **kw):
    base = dict(
        results=w.results, data_dir=w.data, runner=Path("/x/blind_case_team.sh"),
        poll_s=5, stall_s=100, exit_grace_s=10, launcher_wait_s=30, first_event_s=60,
        term_grace_s=5, time_limit_s=1000,
    )
    base.update(kw)
    return td.Config(**base)


def _drive(w: World, cfg=None, case=None, **kw):
    cfg = cfg or _cfg(w)
    return td.drive_case(
        case or w.case, cfg, tmux=FakeTmux(w), ps=w.ps, signal_fn=w.signal_fn,
        clock=FakeClock(w), session_suffix="abc123", **kw,
    )


def _literals(w: World) -> list[str]:
    return [c[2] for c in w.calls if c[0] == "literal"]


def test_done_sends_exit_once(tmp_path: Path) -> None:
    w = World(tmp_path)

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(declared=False)
        if t >= 20 and not (w.run_dir / "finished.json").exists():
            (w.run_dir / "finished.json").write_text("{}")

    w.on_tick = tick
    w.on_exit = w.kill_launcher
    res = _drive(w)
    assert _literals(w) == ["/exit"]
    session = res["session"]
    assert w.calls.count(("enter", session)) == 1
    assert ("literal", session, "/exit") in w.calls
    assert res["exit_path"] == "exit_command"
    assert res["nudge_count"] == 0
    assert res["first_event_s"] is not None
    assert not w.signals


def test_declared_not_closed_counts_as_settled(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.on_tick = lambda t: w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    w.on_exit = w.kill_launcher
    res = _drive(w)
    assert not (w.run_dir / "finished.json").exists()
    assert _literals(w) == ["/exit"]
    assert res["exit_path"] == "exit_command"


def test_trust_dialog(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.screens = ["Do you trust the files in this folder?"]

    def tick(t: float) -> None:
        if t >= 20 and not w.run_dir.exists():
            w.make_run(declared=False)
        if t >= 60:
            w.kill_launcher()

    w.on_tick = tick
    res = _drive(w)
    assert res["trust_dialog_answered"] is True
    assert [c for c in w.calls if c[0] == "enter"] == [("enter", res["session"])]
    assert res["exit_path"] == "launcher_ended"


def test_bypass_warning_aborts(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.screens = ["WARNING: Bypass Permissions mode ... 1. No, exit  2. Yes, I accept"]
    res = _drive(w)
    assert res["error"] == "bypass_warning"
    assert not [c for c in w.calls if c[0] == "enter"]
    assert w.signals == [(LPID, _signal.SIGTERM)]
    assert res["exit_path"] in ("sigterm", "launcher_ended")


def test_no_start(tmp_path: Path) -> None:
    w = World(tmp_path)
    res = _drive(w)
    assert res["exit_path"] == "no_start"
    assert "first_event_s" in res["error"]
    assert w.signals == [(LPID, _signal.SIGTERM)]


def test_busy_rule() -> None:
    v = "/v/bin"
    none: frozenset[int] = frozenset()
    assert td.is_busy(f"{v}/python3 {v}/ailsa lsd run x.lsd", 5, harness_pids=none)
    assert td.is_busy(f"{v}/ailsa pick a b", 5, harness_pids=none)
    assert td.is_busy("python3 -m ailsa run status", 5, harness_pids=none)
    assert td.is_busy("/opt/lsd/LSD x.lsd", 5, harness_pids=none)
    assert td.is_busy("/opt/lsd/outlsd 1", 5, harness_pids=none)
    harness = (
        "/home/u/opt/claude-9.9.9/claude --model m --settings /r/hooks.json "
        '--append-system-prompt "x ailsa run finalize then ailsa run close --reason x LSD"'
    )
    assert not td.is_busy(harness, 7, harness_pids={7})
    assert not td.is_busy(harness, 8, harness_pids=none)
    assert not td.is_busy('bash -c -l "ailsa run close --reason x"', 9, harness_pids=none)
    assert not td.is_busy("tmux new-session -d -s s 'bash runner ailsa'", 9, harness_pids=none)
    assert not td.is_busy(f"{v}/python3 -m pytest", 9, harness_pids=none)


def _stalled_world(tmp_path: Path) -> World:
    w = World(tmp_path)
    w.on_tick = lambda t: w.make_run(declared=False) if t >= 5 and not w.run_dir.exists() else None
    return w


def test_stall_nudges_capped(tmp_path: Path) -> None:
    w = _stalled_world(tmp_path)
    res = _drive(w)
    nudges = res["nudges"]
    assert len(nudges) == 2 == res["nudge_count"]
    assert all(n["text"].startswith(td.DRIVER_NUDGE_PREFIX) and n["utc"] for n in nudges)
    assert _literals(w).count(td.TEAM_NUDGE) == 2
    assert res["exit_path"] == "sigterm"  # the launcher ignored two /exit commands


def test_stall_max_nudges_option(tmp_path: Path) -> None:
    w = _stalled_world(tmp_path)
    res = _drive(w, _cfg(w, max_nudges=1))
    assert res["nudge_count"] == 1


def test_busy_tool_suppresses_nudge(tmp_path: Path) -> None:
    w = _stalled_world(tmp_path)
    w.table[101] = (LPID, f"/opt/claude/claude --model m --settings {w.run_dir}/hooks.json")
    w.table[102] = (101, "/v/bin/python3 /v/bin/ailsa lsd run x.lsd")
    w.table[103] = (102, "/opt/lsd/LSD x.lsd")
    res = _drive(w)
    assert res["nudges"] == []


def test_stall_detected_despite_fence_text(tmp_path: Path) -> None:
    w = _stalled_world(tmp_path)
    fence = '--append-system-prompt "run ailsa run finalize ... ailsa run close --reason x"'
    w.table[101] = (LPID, f"/opt/claude/claude --model m --settings {w.run_dir}/hooks.json {fence}")
    w.table[102] = (101, 'bash -c -l "ailsa run close --reason x"')
    res = _drive(w, _cfg(w, max_nudges=1))
    assert res["nudge_count"] == 1


def test_exit_fallback_to_sigkill(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.ignore_term = True
    w.on_tick = lambda t: (
        w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    )
    res = _drive(w)
    assert w.exits == 2
    assert w.signals == [(LPID, _signal.SIGTERM), (LPID, _signal.SIGKILL)]
    assert res["exit_path"] == "sigkill"


def test_exit_fallback_second_exit_works(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.on_tick = lambda t: (
        w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    )
    w.on_exit = lambda: w.kill_launcher() if w.exits >= 2 else None
    res = _drive(w)
    assert w.exits == 2 and not w.signals
    assert res["exit_path"] == "exit_command"


def test_foreign_process_on_launcher_pid_is_not_signalled(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.on_tick = lambda t: (
        w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    )
    w.on_exit = lambda: w.table.__setitem__(LPID, (1, "/usr/bin/vim notes.txt"))
    _drive(w)
    assert w.signals == []


def test_names_validated(tmp_path: Path) -> None:
    w = World(tmp_path)
    res = _drive(w, case="bad name;x")
    assert res["error"] == "invalid_name"
    assert w.calls == []
    res = td.drive_case(
        "ok", _cfg(w), tmux=FakeTmux(w), ps=w.ps, signal_fn=w.signal_fn,
        clock=FakeClock(w), session_suffix="x y",
    )
    assert res["error"] == "invalid_name" and w.calls == []


def test_tmux_argv(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def fake_run(argv, **kw):
        seen.append(argv)
        assert kw["stdin"] is subprocess.DEVNULL
        return subprocess.CompletedProcess(argv, 0, stdout="screen", stderr="")

    monkeypatch.setattr(td.subprocess, "run", fake_run)
    t = td.Tmux()
    t.new_session("s1", "bash x", {"A": "1"})
    t.send_literal("s1", "/exit")
    t.send_enter("s1")
    assert t.capture("s1") == "screen"
    assert t.has_session("s1")
    t.kill_session("s1")
    assert seen[0] == ["tmux", "new-session", "-d", "-s", "s1", "-x", "200", "-y", "50",
                       "-e", "A=1", "bash x"]
    assert seen[1] == ["tmux", "send-keys", "-t", "=s1:", "-l", "/exit"]
    assert seen[2] == ["tmux", "send-keys", "-t", "=s1:", "Enter"]
    assert seen[3] == ["tmux", "capture-pane", "-p", "-t", "=s1:"]
    assert seen[4] == ["tmux", "has-session", "-t", "=s1"]
    assert seen[5] == ["tmux", "kill-session", "-t", "=s1"]
