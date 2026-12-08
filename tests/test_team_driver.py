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

    def new_session(self, name, command, env=None):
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
    t = td.Tmux(socket="ailsa-bench-77")
    t.new_session("s1", "bash x")
    t.send_literal("s1", "/exit")
    t.send_enter("s1")
    assert t.capture("s1") == "screen"
    assert t.has_session("s1")
    t.kill_session("s1")
    t.kill_server()
    pre = ["tmux", "-L", "ailsa-bench-77"]
    assert seen[0] == [*pre, "new-session", "-d", "-s", "s1", "-x", "200", "-y", "50", "bash x"]
    assert seen[1] == [*pre, "send-keys", "-t", "=s1:", "-l", "/exit"]
    assert seen[2] == [*pre, "send-keys", "-t", "=s1:", "Enter"]
    assert seen[3] == [*pre, "capture-pane", "-p", "-t", "=s1:"]
    assert seen[4] == [*pre, "has-session", "-t", "=s1"]
    assert seen[5] == [*pre, "kill-session", "-t", "=s1"]
    assert seen[6] == [*pre, "kill-server"]
    assert td.Tmux().socket == f"ailsa-bench-{os.getpid()}"


# --- sweep, end marker, batch entry --------------------------------------------------------

import threading  # noqa: E402
import time  # noqa: E402

from ailsa.record.log import append_event  # noqa: E402
from tests.record._fixture_record import TOOL  # noqa: E402


def test_sweep_only_this_run(tmp_path: Path) -> None:
    w = World(tmp_path)
    own_harness = f"/opt/claude/claude --model m --settings {w.run_dir}/hooks.json"
    other_harness = "/opt/claude/claude --model m --settings /elsewhere/run-9/hooks.json"
    w.table = {
        200: (1, own_harness),  # seen in the snapshot
        201: (200, "/v/bin/ailsa lsd run x.lsd"),  # seen in the snapshot
        202: (1, own_harness),  # not in the snapshot but carries this run's settings
        900: (1, "/opt/claude/claude --model other"),  # foreign
        901: (1, other_harness),  # harness of another run
        203: (1, "/usr/bin/vim"),  # pid reused with other args since the snapshot
    }
    snapshot = {200: own_harness, 201: "/v/bin/ailsa lsd run x.lsd", 203: "/v/bin/ailsa pick"}
    left, killed = td.sweep_run(
        w.run_dir, snapshot, LPID, ps=w.ps, signal_fn=w.signal_fn, clock=FakeClock(w)
    )
    assert {e["pid"] for e in left} == {200, 201, 202}
    assert {e["pid"] for e in killed} == {200, 201, 202}
    assert {pid for pid, _ in w.signals} == {200, 201, 202}
    assert all(e["signal"] == "SIGTERM" for e in killed)
    assert 900 in w.table and 901 in w.table and 203 in w.table


def test_sweep_kills_survivors_of_sigterm(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.ignore_term = True
    w.table = {300: (1, "/v/bin/ailsa x")}
    _, killed = td.sweep_run(
        None, {300: "/v/bin/ailsa x"}, None, ps=w.ps, signal_fn=w.signal_fn, clock=FakeClock(w)
    )
    assert killed[0]["signal"] == "SIGKILL"
    assert w.signals == [(300, _signal.SIGTERM), (300, _signal.SIGKILL)]


CONTRACT_KEYS = {
    "schema", "case", "session", "run_dir", "started_utc", "ended_utc", "trust_dialog_answered",
    "first_event_s", "nudges", "nudge_count", "exit_path", "launcher_rc", "verify",
    "verify_clean", "leftover", "killed", "tmux_session_killed", "aborted", "error",
}


def test_driver_json_shape(tmp_path: Path) -> None:
    w = _stalled_world(tmp_path)
    w.on_exit = w.kill_launcher
    nudged = []

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(declared=False)
        if t >= 150 and not nudged:  # after the first nudge the run settles
            nudged.append(1)
            (w.run_dir / "finished.json").write_text("{}")
            w.table[400] = (LPID, f"/opt/claude/claude --settings {w.run_dir}/hooks.json")

    w.on_tick = tick
    res = _drive(w, _cfg(w, max_nudges=1))
    td.finalize_result(res)
    assert CONTRACT_KEYS <= set(res)
    assert res["nudge_count"] == 1 and res["nudges"][0]["text"] == td.TEAM_NUDGE
    assert res["tmux_session_killed"] is True
    assert [e["pid"] for e in res["leftover"]] == [400]  # the harness the launcher left behind
    assert res["terminal"] is True


def _end(**kw):
    base = {"aborted": False, "exit_path": "exit_command", "error": None, "run_dir": None}
    base.update(kw)
    return td.end_reason(base)


def test_terminal_marker(tmp_path: Path) -> None:
    declared = tmp_path / "declared"
    build_fixture_record(declared, declared=True, hooks=False)
    undeclared = tmp_path / "undeclared"
    build_fixture_record(undeclared, declared=False, hooks=False)
    closed = tmp_path / "closed"
    build_fixture_record(closed, declared=False, hooks=False)
    fin = {"state": "closed", "reason": "closed by user"}
    append_event(closed, "run.finished", fin, actor=TOOL)
    limited = tmp_path / "limited"
    build_fixture_record(limited, declared=False, hooks=False)
    append_event(limited, "run.finished", {"state": "closed", "reason": "time limit"}, actor=TOOL)

    assert _end(run_dir=str(declared)) == "declared"
    assert _end(run_dir=str(declared), exit_path="sigterm") == "declared"
    assert _end(exit_path="no_start", error="x") == "no_start"
    assert _end(error="bypass_warning", exit_path="sigterm") == "error"
    assert _end(run_dir=str(declared), error="boom") == "error"
    assert _end(run_dir=str(limited)) == "deadline"
    assert _end(run_dir=str(undeclared), exit_path="sigkill") == "forced"
    assert _end(aborted=True, exit_path="no_start", error="x") == "aborted"
    assert _end(run_dir=str(closed)) == "closed"
    assert _end(run_dir=str(undeclared), exit_path="launcher_ended") == "closed"


def _fake_ailsa(project: Path, verify_rc: int = 0) -> Path:
    exe = project / ".venv" / "bin" / "ailsa"
    exe.parent.mkdir(parents=True)
    exe.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "a = sys.argv[1:]\n"
        "if a[:2] == ['run', 'verify']:\n"
        "    print(json.dumps({'clean': True, 'artefacts_ok': True}))\n"
        f"    sys.exit({verify_rc})\n"
        "if a[:2] == ['run', 'mechanics']:\n"
        "    print(json.dumps({'run_id': 'r'}) if '--format' in a else '# mechanics report')\n"
    )
    exe.chmod(0o755)
    return exe


@pytest.fixture
def batch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data = tmp_path / "data"
    for name in ("CASEx1", "CASEx2"):
        (data / name).mkdir(parents=True)
        (data / name / "molecular-formula.txt").write_text("C2H6O\n")
    (data / "CASEnoMF").mkdir()
    project = tmp_path / "proj"
    _fake_ailsa(project)
    claude = tmp_path / "claude"
    claude.write_text("#!/bin/sh\n")
    claude.chmod(0o755)
    monkeypatch.setenv("CASE_DATA_DIR", str(data))
    monkeypatch.setenv("CLAUDE_MODEL", "m-test")
    monkeypatch.setenv("CLAUDE_BIN", str(claude))
    monkeypatch.setenv("CASE_PROJECT_DIR", str(project))
    monkeypatch.setattr(td.bcb, "ANSWERKEY_PATHS", [])
    results = tmp_path / "out" / "results"
    rd = tmp_path / "rd"
    build_fixture_record(rd, declared=True)
    calls: list[str] = []

    def fake_drive(case, cfg, **kw):
        calls.append(case)
        res = td.new_result(case, f"ailsa-team-{case}-x", "2026-01-01T00:00:00Z")
        res.update(run_dir=str(rd), exit_path="exit_command", ended_utc="2026-01-01T00:01:00Z")
        res["nudges"] = [{"utc": "2026-01-01T00:00:30Z", "text": td.TEAM_NUDGE}]
        res["nudge_count"] = 1
        return res

    monkeypatch.setattr(td, "drive_case", fake_drive)
    return {"results": results, "calls": calls, "data": data, "tmp": tmp_path}


def _main(batch, *cases, extra=()):
    return td.main([*cases, "--results", str(batch["results"]), *extra])


def test_main_post_run_files_and_summary(batch, capsys) -> None:
    assert _main(batch, "CASEx1", "CASEx2", "CASEnoMF") == 0
    cdir = batch["results"] / "CASEx1"
    drv = json.loads((cdir / "driver.json").read_text())
    assert drv["terminal"] is True and drv["end_reason"] == "declared"
    assert drv["verify_clean"] is True and drv["verify"]["clean"] is True
    assert json.loads((cdir / "mechanics.json").read_text()) == {"run_id": "r"}
    assert (cdir / "mechanics.md").read_text().startswith("# mechanics")
    out = capsys.readouterr().out
    assert "[" in out and "exit_path=exit_command end_reason=declared nudges=1" in out
    assert "verify_clean=True leftover=0" in out
    assert "CASEnoMF: skip(no-dataset)" in out
    rows = (batch["results"] / "summary.tsv").read_text().splitlines()
    assert rows[0].split("\t") == [
        "case", "exit_path", "nudges", "verify_clean", "leftover", "runtime_s", "outcome",
    ]
    assert rows[1].split("\t")[:6] == ["CASEx1", "exit_command", "1", "True", "0", "60"]
    assert len(rows) == 3


def test_main_skips_done_cases(batch) -> None:
    (batch["results"] / "CASEx1").mkdir(parents=True)
    (batch["results"] / "CASEx1" / "meta.json").write_text('{"model": "m-test"}')
    (batch["results"] / "CASEx2").mkdir()
    (batch["results"] / "CASEx2" / "driver.json").write_text('{"terminal": true}')
    assert _main(batch, "CASEx1", "CASEx2") == 0
    assert batch["calls"] == []


def test_main_does_not_skip_non_terminal_driver_json(batch) -> None:
    (batch["results"] / "CASEx2").mkdir(parents=True)
    (batch["results"] / "CASEx2" / "driver.json").write_text('{"terminal": false}')
    assert _main(batch, "CASEx2") == 0
    assert batch["calls"] == ["CASEx2"]


def test_main_env_refusals(batch, monkeypatch) -> None:
    monkeypatch.delenv("CLAUDE_MODEL")
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "CLAUDE_MODEL" in str(e.value)
    monkeypatch.setenv("CLAUDE_MODEL", "m-test")
    monkeypatch.setenv("CLAUDE_BIN", "claude")
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "CLAUDE_BIN" in str(e.value)
    monkeypatch.setenv("CLAUDE_BIN", "/nonexistent/claude")
    with pytest.raises(SystemExit):
        _main(batch, "CASEx1")
    monkeypatch.setenv("CASE_DATA_DIR", str(batch["tmp"] / "nope"))
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "CASE_DATA_DIR" in str(e.value)
    assert batch["calls"] == []


def test_main_records_its_pid_for_the_watchdog(batch, monkeypatch) -> None:
    """The watchdog finds this series' driver only through <results>/batch.pid."""
    seen: list[str] = []
    fake = td.drive_case

    def spy(case, cfg, **kw):
        seen.append((batch["results"] / "batch.pid").read_text().strip())
        return fake(case, cfg, **kw)

    monkeypatch.setattr(td, "drive_case", spy)
    assert _main(batch, "CASEx1") == 0
    assert seen == [str(os.getpid())]
    assert not (batch["results"] / "batch.pid").exists()


def test_main_refuses_git_worktree(batch) -> None:
    repo = batch["tmp"] / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, stdin=subprocess.DEVNULL)
    batch["results"] = repo / "out"
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "git work tree" in str(e.value)
    assert batch["calls"] == []


def test_main_refuses_when_git_cannot_tell(batch, monkeypatch) -> None:
    """A git failure (dubious ownership, timeout) is no evidence of being outside a repo."""
    monkeypatch.setattr(td, "git_worktree_state", lambda path: "unknown")
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "could not tell" in str(e.value)
    assert batch["calls"] == []


@needs_bash
def test_team_runner_refuses_when_git_cannot_tell(tmp_path: Path) -> None:
    fakes = _fakes(tmp_path)
    case = _case(tmp_path)
    git = fakes["claude"].parent / "git"
    git.write_text(
        "#!/bin/sh\necho \"fatal: detected dubious ownership in repository at '/x'\" >&2\n"
        "exit 128\n"
    )
    git.chmod(0o755)
    results = tmp_path / "results" / "caseA"
    env = dict(
        os.environ, CLAUDE_MODEL="m-test", CLAUDE_BIN=str(fakes["claude"]),
        AILSA_BIN=str(fakes["ailsa"]), PATH=f"{git.parent}:{os.environ['PATH']}",
    )
    rc, out = _run_in_pty(["bash", str(TEAM_SH), str(case), str(results), "full"], env)
    assert rc == 2, out
    meta = json.loads((results / "meta.json").read_text())
    assert meta["reason"] == "results_git_state_unknown"


def test_main_refuses_foreign_model(batch) -> None:
    (batch["results"] / "CASEx2").mkdir(parents=True)
    (batch["results"] / "CASEx2" / "meta.json").write_text('{"model": "other"}')
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "mix models" in str(e.value)
    assert batch["calls"] == []


def test_main_signal_path_aborts_and_restores(batch, monkeypatch) -> None:
    key = batch["tmp"] / "key"
    key.mkdir()
    (key / "a.txt").write_text("x")
    monkeypatch.setattr(td.bcb, "ANSWERKEY_PATHS", [str(key)])
    monkeypatch.setattr(td.bcb, "STASH", batch["tmp"] / "stash")
    seen_stashed: list[bool] = []

    def waiting_drive(case, cfg, *, stop, **kw):
        seen_stashed.append(not key.exists())
        threading.Timer(0.2, lambda: os.kill(os.getpid(), _signal.SIGTERM)).start()
        for _ in range(100):
            if stop.is_set():
                break
            time.sleep(0.1)
        res = td.new_result(case, "s", "2026-01-01T00:00:00Z")
        res.update(aborted=True, exit_path="sigterm", ended_utc="2026-01-01T00:00:01Z")
        return res

    monkeypatch.setattr(td, "drive_case", waiting_drive)
    assert _main(batch, "CASEx1", "CASEx2") == 1
    drv = json.loads((batch["results"] / "CASEx1" / "driver.json").read_text())
    assert drv["aborted"] is True and drv["end_reason"] == "aborted" and drv["terminal"] is True
    assert seen_stashed == [True]  # the lockout was active during the run
    assert (key / "a.txt").exists()  # and restored afterwards
    assert not (batch["results"] / "CASEx2" / "driver.json").exists()  # never started


def test_driver_text_rules() -> None:
    for path in (BENCH / "team_driver.py", TEAM_SH):
        text = path.read_text()
        assert "lucy" not in text.lower()
        assert not re.search(r"\bCASE\d+\b", text)
    drv = (BENCH / "team_driver.py").read_text()
    for banned in ("pkill", "killall", "kill -9 -1", "CLAUDE_CODE_EXIT_AFTER_STOP_DELAY"):
        assert banned not in drv


def test_runner_env_carries_the_database_choice(monkeypatch) -> None:
    monkeypatch.setenv("LUCY_DATABASE", "/db/current.db")
    monkeypatch.setenv("SOME_OTHER_SECRET", "x")
    env = td._env_for_runner("ailsa", 100)
    assert env["LUCY_DATABASE"] == "/db/current.db"
    assert "SOME_OTHER_SECRET" not in env


# --- review findings: liveness, stale attempts, snapshot (WR-01, WR-02, WR-03, WR-05) -----------

from tests.record._fixture_record import HOOK  # noqa: E402


def test_wr01_launcher_run_bound_is_no_harness_evidence(tmp_path: Path) -> None:
    rd = tmp_path / "rd"
    build_fixture_record(rd, hooks=False, declared=False)
    append_event(
        rd, "run.bound", {"session_id": "s", "harness": "h", "via": "launcher"}, actor=TOOL
    )
    assert td.read_state(rd)["first"] is False
    append_event(rd, "run.bound", {"session_id": "s", "harness": "h", "via": "hook"}, actor=HOOK)
    assert td.read_state(rd)["first"] is True


def test_wr01_session_started_counts(tmp_path: Path) -> None:
    rd = tmp_path / "rd"
    build_fixture_record(rd, hooks=False, declared=False)
    assert td.read_state(rd)["first"] is False
    append_event(rd, "session.started", {"source": "startup", "model": "m"}, actor=HOOK)
    assert td.read_state(rd)["first"] is True


def test_wr01_dialogs_still_answered_after_launcher_run_bound(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.screens = ["", "", "Do you trust the files in this folder?"]

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(hooks=False, declared=False)
            append_event(
                w.run_dir, "run.bound",
                {"session_id": "s", "harness": "h", "via": "launcher"}, actor=TOOL,
            )
        if t >= 40 and td.read_state(w.run_dir)["first"] is False:
            append_event(w.run_dir, "session.started", {"source": "startup"}, actor=HOOK)
        if t >= 70:
            w.kill_launcher()

    w.on_tick = tick
    res = _drive(w)
    assert res["trust_dialog_answered"] is True
    assert res["first_event_s"] is not None and res["first_event_s"] >= 40


def test_wr02_failed_ps_makes_no_launcher_decision(tmp_path: Path) -> None:
    w = World(tmp_path)
    fails = {"left": 0}

    def ps():
        if fails["left"] > 0:
            fails["left"] -= 1
            return None
        return dict(w.table)

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(declared=True)
            fails["left"] = 1  # the next poll cannot read the process table

    w.on_tick = tick
    w.on_exit = w.kill_launcher
    res = td.drive_case(
        w.case, _cfg(w), tmux=FakeTmux(w), ps=ps, signal_fn=w.signal_fn,
        clock=FakeClock(w), session_suffix="abc123",
    )
    assert res["error"] is None
    assert res["exit_path"] == "exit_command"
    assert not w.signals


def test_wr02_wait_gone_skips_a_failed_poll(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.start_launcher()
    answers = iter([None, {}])
    state = {"pid": LPID, "case_dir": w.case_dir}
    gone = td._wait_gone(_cfg(w), state, lambda: next(answers), FakeClock(w), 60)
    assert gone is True
    assert w.t >= 1  # it waited a round instead of deciding on the failed one


def test_wr02_end_sequence_never_signals_on_failed_ps(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.start_launcher()
    result = td.new_result("caseA", "s", "t")
    state = {"pid": LPID, "case_dir": w.case_dir}
    td._end_sequence(
        _cfg(w), "s", result, state, FakeTmux(w), lambda: None, w.signal_fn, FakeClock(w),
        term_only=True,
    )
    assert w.signals == []
    assert result["exit_path"] is None


def test_wr02_sweep_makes_no_decision_on_failed_ps(tmp_path: Path) -> None:
    w = World(tmp_path)
    left, killed = td.sweep_run(
        w.run_dir, {300: "/v/bin/ailsa x"}, None, ps=lambda: None, signal_fn=w.signal_fn,
        clock=FakeClock(w),
    )
    assert left == [] and killed == [] and w.signals == []


def test_wr03_launcher_match_is_an_exact_token() -> None:
    args = (
        "/v/bin/python3 /v/bin/ailsa run start /data/X10 --skill ailsa --interactive --blind "
        "--model m"
    )
    table = {5: (1, args)}
    assert td._launcher_alive(table, 5, Path("/data/X10")) is True
    assert td._launcher_alive(table, 5, Path("/data/X1")) is False


def test_wr03_stale_attempt_is_set_aside(tmp_path: Path) -> None:
    w = World(tmp_path)
    cr = w.results / w.case
    cr.mkdir(parents=True)
    (cr / "launcher.pid").write_text("999\n")
    stale_run = cr / "ailsa-runs" / "run-0"
    build_fixture_record(stale_run, declared=True)

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(declared=True)
            future = time.time() + 1000
            os.utime(stale_run, (future, future))  # the old folder looks newest

    w.on_tick = tick
    w.on_exit = w.kill_launcher
    res = _drive(w)
    assert res["run_dir"] == str(w.run_dir)
    moved = list(cr.glob("stale-*/launcher.pid"))
    assert len(moved) == 1 and moved[0].read_text().strip() == "999"
    assert res["exit_path"] == "exit_command"


def test_wr03_live_stale_launcher_refuses_the_start(tmp_path: Path) -> None:
    w = World(tmp_path)
    cr = w.results / w.case
    cr.mkdir(parents=True)
    (cr / "launcher.pid").write_text("999\n")
    w.table[999] = (1, w.launcher_args())
    res = _drive(w)
    assert res["exit_path"] == "no_start"
    assert str(res["error"]).startswith("stale_attempt")
    assert not [c for c in w.calls if c[0] == "new"]
    assert w.signals == []


def test_wr05_snapshot_drops_dead_pids_so_a_late_solver_enters(tmp_path: Path) -> None:
    w = World(tmp_path)

    def tick(t: float) -> None:
        if t >= 5 and not w.run_dir.exists():
            w.make_run(declared=False)
            for i in range(td.SNAPSHOT_CAP):
                w.table[10_000 + i] = (LPID, f"/v/bin/ailsa pick {i}")
        if t >= 10 and (10_000 in w.table):
            for i in range(td.SNAPSHOT_CAP):
                w.table.pop(10_000 + i, None)
            w.table[5000] = (LPID, "/opt/lsd/LSD late.lsd")
        if t >= 20 and not (w.run_dir / "finished.json").exists():
            (w.run_dir / "finished.json").write_text("{}")

    w.on_tick = tick
    w.on_exit = w.kill_launcher
    res = _drive(w)
    assert [e["pid"] for e in res["leftover"]] == [5000]


# --- review findings: names, private socket, environment file, stop wait (WR-04, WR-06) ---------


def test_wr04_dotted_case_keeps_its_session(tmp_path: Path) -> None:
    w = World(tmp_path, case="X.y-1")
    w.on_tick = lambda t: w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    w.on_exit = w.kill_launcher
    res = _drive(w)
    assert res["case"] == "X.y-1"
    assert res["session"] == "ailsa-team-X_y-1-abc123"
    assert res["error"] is None and res["exit_path"] == "exit_command"
    assert ("new", "ailsa-team-X_y-1-abc123") == w.calls[0][:2]


def test_wr06_env_file_is_private_and_sourceable(tmp_path: Path) -> None:
    env = {"CLAUDE_X": "se cret'q $HOME", "ANTHROPIC_API_KEY": "k-1"}
    target = td._write_env_file(tmp_path, env)
    assert target.parent == tmp_path
    assert (target.stat().st_mode & 0o777) == 0o600
    out = subprocess.run(
        ["bash", "-c", f". {target}; printf %s \"$CLAUDE_X|$ANTHROPIC_API_KEY\""],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, check=True,
    ).stdout
    assert out == "se cret'q $HOME|k-1"


def test_wr06_secrets_never_travel_in_the_tmux_command(tmp_path: Path) -> None:
    w = World(tmp_path)
    modes: list[int] = []

    class Spy(FakeTmux):
        def new_session(self, name, command, env=None):
            assert not env  # nothing travels as -e KEY=VALUE
            modes.append((w.results / w.case / td.ENV_FILE).stat().st_mode & 0o777)
            super().new_session(name, command, env)

    w.on_tick = lambda t: w.make_run(declared=True) if t >= 5 and not w.run_dir.exists() else None
    w.on_exit = w.kill_launcher
    cfg = _cfg(w, env={"CLAUDE_X": "topsecret", "ANTHROPIC_API_KEY": "topsecret2"})
    td.drive_case(
        w.case, cfg, tmux=Spy(w), ps=w.ps, signal_fn=w.signal_fn, clock=FakeClock(w),
        session_suffix="abc123",
    )
    command = w.calls[0][2]
    assert "topsecret" not in command and td.ENV_FILE in command and "exec bash" in command
    assert modes == [0o600]
    assert not (w.results / w.case / td.ENV_FILE).exists()  # removed at the end of the case


def test_stop_event_ends_the_drive_within_one_poll(tmp_path: Path) -> None:
    w = World(tmp_path)

    class Stop:
        def __init__(self) -> None:
            self.flag = False
            self.waits: list[float] = []

        def is_set(self) -> bool:
            return self.flag

        def wait(self, seconds: float) -> bool:
            self.waits.append(seconds)
            w.t += seconds
            self.flag = True  # the abort arrives during the first poll wait
            return True

    stop = Stop()
    res = _drive(w, stop=stop)
    assert res["aborted"] is True
    assert stop.waits == [5]  # one poll, not a sleep


def test_fence_names_gate_refusals() -> None:
    assert (
        "A refused ailsa command is a normal result: do the step it names and retry."
        in TEAM_SH.read_text()
    )


def test_nudge_keeps_steps_with_the_specialists() -> None:
    text = td.TEAM_NUDGE
    assert text.startswith(td.DRIVER_NUDGE_PREFIX)
    assert "message the specialist whose step is pending" in text
    assert "the step yourself" not in text
    assert "LSD engineer" in text
    assert "ailsa run finalize" in text and "ailsa run close" in text


def test_wr04_launcher_found_under_another_spelling(tmp_path: Path) -> None:
    case = tmp_path / "data" / "X10"
    case.mkdir(parents=True)
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "data")

    def table_for(path: str) -> dict:
        args = f"/v/bin/ailsa run start {path} --skill ailsa --interactive --blind --model m"
        return {5: (1, args)}

    assert td._launcher_alive(table_for(f"{case}/"), 5, case) is True
    assert td._launcher_alive(table_for(f"{link}/X10"), 5, case) is True
    assert td._launcher_alive(table_for(str(tmp_path / "data" / "X1")), 5, case) is False


def test_wr04_whitespace_paths_are_refused(batch, monkeypatch) -> None:
    spaced = batch["tmp"] / "da ta"
    spaced.mkdir()
    monkeypatch.setenv("CASE_DATA_DIR", str(spaced))
    with pytest.raises(SystemExit) as e:
        _main(batch, "CASEx1")
    assert "whitespace" in str(e.value)
    monkeypatch.setenv("CASE_DATA_DIR", str(batch["tmp"] / "data"))
    with pytest.raises(SystemExit) as e:
        td.main(["CASEx1", "--results", str(batch["tmp"] / "res ults")])
    assert "whitespace" in str(e.value)
