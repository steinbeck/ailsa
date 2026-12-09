"""`ailsa lsd wait`: bounded, read-only wait for solver rounds (D-13)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from ailsa.cli.lsd import lsd
from ailsa.record import gates, lsdrec
from ailsa.record.log import log_session, read_events
from ailsa.record.solverwait import UnknownIteration, wait_for_solver
from ailsa.record.workspace import create_run_dir, host_alias

from .record._fake_lsd import install_fake_lsd
from .test_lsd_run_gate import LSD_TEXT, _make

ACTOR = {"kind": "tool", "name": "ailsa lsd run"}


@pytest.fixture
def run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ws = tmp_path / "ws"
    monkeypatch.setenv("AILSA_WORKSPACE", str(ws))
    monkeypatch.setenv("AILSA_CONFIG", str(tmp_path / "config.json"))
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    _, rd = create_run_dir(ws, "fixture")
    return rd


def _start(
    rd: Path,
    it: str,
    *,
    timeout: int | None = 60,
    pid: int | None = None,
    host: str | None = None,
) -> None:
    payload: dict[str, Any] = {
        "iteration": it,
        "host": "x",
        "timeout_s": timeout,
        "remote": False,
        "provenance": "run",
    }
    if pid is not None:
        payload["pid"] = pid
    with log_session(rd) as lg:
        lg.append(
            "lsd.input.registered",
            {"iteration": it, "purpose": "main", "path": "c.lsd"},
            actor=ACTOR,
        )
        lg.append("solver.started", payload, actor=ACTOR, host=host)


def _finish(rd: Path, it: str, outcome: str = "success", count: int = 3) -> None:
    with log_session(rd) as lg:
        lg.append(
            "solver.finished",
            {"iteration": it, "outcome": outcome, "count": count, "elapsed_s": 1.0},
            actor=ACTOR,
        )


class Fake:
    """Fake clock and sleep; ``hooks`` maps a sleep number to an action."""

    def __init__(self, hooks: dict[int, Any] | None = None) -> None:
        self.t = 0.0
        self.calls = 0
        self.hooks = hooks or {}

    def clock(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.calls += 1
        self.t += s
        hook = self.hooks.get(self.calls)
        if hook:
            hook()


def _wait(rd: Path, fake: Fake, **kw: Any) -> Any:
    kw.setdefault("alive", lambda pid: True)
    return wait_for_solver(rd, clock=fake.clock, sleep=fake.sleep, poll_s=5.0, **kw)


def test_finishes_during_wait(run_dir: Path) -> None:
    _start(run_dir, "it01")
    fake = Fake({2: lambda: _finish(run_dir, "it01", count=7)})
    res = _wait(run_dir, fake, max_wait_s=100)
    assert res.state == "finished"
    assert res.waited_s < 100
    assert res.rounds[0]["outcome"] == "success"
    assert res.rounds[0]["count"] == 7
    assert res.rounds[0]["purpose"] == "main"
    assert res.rounds[0]["path"] == "c.lsd"


def test_sleep_is_clamped_to_remaining_wait(run_dir: Path) -> None:
    _start(run_dir, "it01")
    fake = Fake()
    res = wait_for_solver(
        run_dir,
        max_wait_s=10,
        poll_s=3600,
        grace_s=0,
        clock=fake.clock,
        sleep=fake.sleep,
        alive=lambda pid: True,
    )
    assert res.state == "pending"
    assert fake.t <= 10.0


def test_sleep_is_clamped_in_grace(run_dir: Path) -> None:
    fake = Fake()
    res = wait_for_solver(
        run_dir,
        max_wait_s=100,
        poll_s=3600,
        grace_s=5,
        clock=fake.clock,
        sleep=fake.sleep,
        alive=lambda pid: True,
    )
    assert res.state == "none"
    assert fake.t <= 5.0


def test_cli_poll_upper_bound(run_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    res = CliRunner().invoke(lsd, ["wait", "--poll", "3600", "--grace", "0", "--max-wait", "1"])
    assert res.exit_code == 2


def test_pending_reports_limit_facts(run_dir: Path) -> None:
    _start(run_dir, "it01", timeout=10)
    started = datetime.now(timezone.utc)
    res = _wait(run_dir, Fake(), max_wait_s=20, now=lambda: started + timedelta(seconds=5))
    assert res.state == "pending"
    assert res.rounds[0]["timeout_s"] == 10
    assert res.rounds[0]["past_time_limit"] is False
    res = _wait(run_dir, Fake(), max_wait_s=20, now=lambda: started + timedelta(seconds=30))
    assert res.rounds[0]["past_time_limit"] is True
    assert res.rounds[0]["status"] == "running"


def test_new_round_within_grace(run_dir: Path) -> None:
    fake = Fake({1: lambda: _start(run_dir, "it01"), 3: lambda: _finish(run_dir, "it01")})
    res = _wait(run_dir, fake, max_wait_s=100, grace_s=30)
    assert res.state == "finished"
    assert res.rounds[0]["iteration"] == "it01"


def test_none_after_grace_lists_latest_finished(run_dir: Path) -> None:
    _start(run_dir, "it01")
    _finish(run_dir, "it01")
    res = _wait(run_dir, Fake(), max_wait_s=100, grace_s=10)
    assert res.state == "none"
    assert [r["iteration"] for r in res.rounds] == ["it01"]
    assert res.rounds[0]["status"] == "finished"


def test_iteration_scope(run_dir: Path) -> None:
    _start(run_dir, "it01")
    _start(run_dir, "it02")
    fake = Fake({1: lambda: _finish(run_dir, "it02")})
    res = _wait(run_dir, fake, iteration="it02", max_wait_s=100)
    assert res.state == "finished"
    assert [r["iteration"] for r in res.rounds] == ["it02"]


def test_unknown_iteration(run_dir: Path) -> None:
    with pytest.raises(UnknownIteration):
        _wait(run_dir, Fake(), iteration="it09", grace_s=10)


def test_dead_process_is_ended_unrecorded(run_dir: Path) -> None:
    _start(run_dir, "it01", pid=4242)
    res = _wait(run_dir, Fake(), alive=lambda pid: False, max_wait_s=50)
    assert res.state == "ended-unrecorded"
    assert res.rounds[0]["status"] == "ended-unrecorded"
    assert res.rounds[0]["process"] == "gone"


def test_round_finished_between_read_and_liveness_check(run_dir: Path) -> None:
    _start(run_dir, "it01", pid=4242)
    calls: list[int] = []

    def alive(pid: int) -> bool:
        # the writer appends solver.finished and exits right after the events were read
        if not calls:
            _finish(run_dir, "it01", count=9)
        calls.append(pid)
        return False

    res = _wait(run_dir, Fake(), alive=alive, iteration="it01", max_wait_s=50)
    assert res.state == "finished"
    assert res.rounds[0]["status"] == "finished"
    assert res.rounds[0]["count"] == 9


def test_unknown_process_counts_as_running(run_dir: Path) -> None:
    _start(run_dir, "it01", pid=4242, host="elsewhere")
    _start(run_dir, "it02")
    res = _wait(run_dir, Fake(), alive=lambda pid: False, max_wait_s=10)
    assert res.state == "pending"
    assert {r["process"] for r in res.rounds} == {"unknown"}
    assert {r["iteration"] for r in res.rounds} == {"it01", "it02"}


def test_alive_process_reported(run_dir: Path) -> None:
    _start(run_dir, "it01", pid=os.getpid(), host=host_alias())
    fake = Fake()
    res = wait_for_solver(
        run_dir, max_wait_s=1, poll_s=0.2, grace_s=0, clock=fake.clock, sleep=fake.sleep
    )
    assert res.rounds[0]["process"] == "alive"


def test_wait_appends_nothing(run_dir: Path) -> None:
    _start(run_dir, "it01")
    before = len(read_events(run_dir)["events"])
    _wait(run_dir, Fake(), max_wait_s=10)
    assert len(read_events(run_dir)["events"]) == before


def test_begin_records_pid(run_dir: Path, tmp_path: Path) -> None:
    from ailsa.record.resolve import RunRef

    src = tmp_path / "c.lsd"
    src.write_text(LSD_TEXT)
    ref = RunRef(run_dir=run_dir, run_id=run_dir.name, via="env")
    lsdrec.begin_solver_run(ref, input_file=src)
    started = [e for e in read_events(run_dir)["events"] if e["type"] == "solver.started"]
    assert started[0]["payload"]["pid"] == os.getpid()


# --- CLI -------------------------------------------------------------------------------


def test_cli_no_run_exits_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.setenv("AILSA_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.delenv("AILSA_RUN_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    res = CliRunner().invoke(lsd, ["wait"])
    assert res.exit_code == 1


def test_cli_max_wait_range(run_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    for bad in ("0", "571"):
        res = CliRunner().invoke(lsd, ["wait", "--max-wait", bad])
        assert res.exit_code == 2


def test_cli_unknown_iteration(run_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    res = CliRunner().invoke(
        lsd, ["wait", "--iteration", "it09", "--grace", "0", "--poll", "0.1", "--max-wait", "1"]
    )
    assert res.exit_code == 1


def test_cli_text_pending(run_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    _start(run_dir, "it01")
    res = CliRunner().invoke(lsd, ["wait", "--max-wait", "1", "--poll", "0.2"])
    assert res.exit_code == 0, res.output
    lines = res.stdout.strip().splitlines()
    assert lines[0] == "state: pending"
    assert any("it01" in ln for ln in lines[1:-1])
    assert lines[-1] == "still running: call ailsa lsd wait again"


def test_cli_json_none(run_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    res = CliRunner().invoke(
        lsd, ["wait", "--max-wait", "1", "--grace", "0", "--poll", "0.1", "--format", "json"]
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.stdout)["state"] == "none"


def test_gate3_does_not_deny_wait() -> None:
    assert ("lsd", "wait") not in gates.COORDINATOR_DENIED


def test_run_prints_start_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _make(tmp_path, monkeypatch, skill=None)
    res = CliRunner().invoke(lsd, ["run", "compound.lsd", "--format", "json"])
    assert "Solver round it01 started" in res.output


def test_background_solve_then_wait(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_dir, it = _make(tmp_path, monkeypatch, skill=None)
    bin_dir = install_fake_lsd(tmp_path / "bin2", "sleep", seconds=3, partial=5)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}:/usr/bin:/bin"
    code = "from ailsa.cli.main import cli; cli()"
    proc = subprocess.Popen(
        [sys.executable, "-c", code, "lsd", "run", "compound.lsd", "--timeout", "20"],
        cwd=it,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        res = subprocess.run(
            [
                sys.executable,
                "-c",
                code,
                "lsd",
                "wait",
                "--max-wait",
                "30",
                "--poll",
                "0.2",
                "--format",
                "json",
            ],
            cwd=it,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    finally:
        rc = proc.wait(timeout=60)
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["state"] == "finished"
    assert data["rounds"][0]["iteration"] == "it01"
    assert data["rounds"][0]["outcome"] is not None
    assert rc == 0
