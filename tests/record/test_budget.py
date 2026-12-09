"""Time-budget reader: sources, stages, invalid values, closed run, read-only."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from ailsa.record.budget import (
    CLOSING_S,
    RESERVE_S,
    budget_from_events,
    format_budget_line,
    read_budget,
)
from ailsa.record.log import append_event, read_events

from ._fixture_record import build_fixture_record

T0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
LAUNCHER = {"kind": "launcher", "name": "ailsa run start"}
OTHER = {"kind": "agent", "name": "x"}


def _utc(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _record(tmp_path: Path, name: str = "r") -> Path:
    return build_fixture_record(tmp_path / name, declared=False, base_utc=_utc(T0))


def _attempt(
    run: Path,
    limit: Any,
    at: datetime,
    actor: dict[str, Any] = LAUNCHER,
    attempt: int = 1,
) -> None:
    append_event(
        run,
        "run.attempt.started",
        {"attempt": attempt, "harness": "claude-code", "time_limit_s": limit},
        actor=actor,
        utc=_utc(at),
    )


def _read(run: Path, now: datetime, env: dict[str, str] | None = None, **kw: Any) -> dict[str, Any]:
    events = read_events(run)["events"]
    return budget_from_events(events, now=now, env=env or {}, **kw)


def test_constants() -> None:
    assert RESERVE_S == 1260 and CLOSING_S == 720


def test_launcher_attempt_reserve_stage(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    res = _read(run, t + timedelta(seconds=700))
    assert res["limit_s"] == 1800 and res["source"] == "record"
    assert res["started_utc"] == _utc(t)
    assert res["elapsed_s"] == 700 and res["remaining_s"] == 1100
    assert res["stage"] == "reserve" and res["solver_timeout_max_s"] == 380
    assert res["finished"] is False
    assert res["reserve_s"] == 1260 and res["closing_s"] == 720


@pytest.mark.parametrize(
    ("elapsed", "stage", "remaining", "solver"),
    [
        (539, "work", 1261, 541),
        (540, "reserve", 1260, 540),
        (1080, "closing", 720, 0),
        (1800, "over", 0, 0),
        (1900, "over", 0, 0),
    ],
)
def test_stage_boundaries(
    tmp_path: Path, elapsed: int, stage: str, remaining: int, solver: int
) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    res = _read(run, t + timedelta(seconds=elapsed))
    assert res["stage"] == stage
    assert res["remaining_s"] == remaining
    assert res["solver_timeout_max_s"] == solver


def test_latest_attempt_counts(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t1 = T0 + timedelta(minutes=10)
    t2 = T0 + timedelta(minutes=40)
    _attempt(run, 1800, t1, attempt=1)
    _attempt(run, 900, t2, attempt=2)
    res = _read(run, t2 + timedelta(seconds=100))
    assert res["limit_s"] == 900 and res["started_utc"] == _utc(t2) and res["elapsed_s"] == 100


def test_non_launcher_attempt_ignored(tmp_path: Path) -> None:
    run = _record(tmp_path)
    _attempt(run, 1800, T0 + timedelta(minutes=10), actor=OTHER)
    res = _read(run, T0 + timedelta(minutes=20))
    assert res["stage"] == "no_limit" and res["limit_s"] is None


def test_env_source_counts_from_created(tmp_path: Path) -> None:
    run = _record(tmp_path)
    res = _read(run, T0 + timedelta(seconds=300), env={"CASE_RUN_TIME_LIMIT_S": "1800"})
    assert res["source"] == "env" and res["limit_s"] == 1800
    assert res["started_utc"] == _utc(T0) and res["elapsed_s"] == 300


def test_record_wins_over_env(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    res = _read(run, t + timedelta(seconds=10), env={"CASE_RUN_TIME_LIMIT_S": "99"})
    assert res["source"] == "record" and res["limit_s"] == 1800


@pytest.mark.parametrize("bad", [0, -5, "abc", 12.5, True])
def test_invalid_record_values_absent(tmp_path: Path, bad: Any) -> None:
    run = _record(tmp_path)
    _attempt(run, bad, T0 + timedelta(minutes=10))
    res = _read(run, T0 + timedelta(minutes=20))
    assert res["stage"] == "no_limit"
    for key in (
        "limit_s",
        "source",
        "started_utc",
        "elapsed_s",
        "remaining_s",
        "solver_timeout_max_s",
    ):
        assert res[key] is None


@pytest.mark.parametrize("bad", ["0", "-5", "abc", "12.5", "", "True"])
def test_invalid_env_values_absent(tmp_path: Path, bad: str) -> None:
    run = _record(tmp_path)
    res = _read(run, T0 + timedelta(minutes=20), env={"CASE_RUN_TIME_LIMIT_S": bad})
    assert res["stage"] == "no_limit" and res["limit_s"] is None


def test_invalid_latest_falls_back_to_earlier_valid(tmp_path: Path) -> None:
    run = _record(tmp_path)
    _attempt(run, 1800, T0 + timedelta(minutes=10), attempt=1)
    _attempt(run, 0, T0 + timedelta(minutes=20), attempt=2)
    res = _read(run, T0 + timedelta(minutes=21))
    assert res["limit_s"] == 1800 and res["source"] == "record"


def test_closed_run_measured_to_finished(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    append_event(
        run,
        "run.finished",
        {"state": "result_declared", "reason": "closed"},
        actor={"kind": "tool", "name": "t"},
        utc=_utc(t + timedelta(seconds=600)),
    )
    res = _read(run, t + timedelta(days=2))
    assert res["finished"] is True and res["elapsed_s"] == 600 and res["remaining_s"] == 1200


def test_at_overrides_now_and_finished(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    append_event(
        run,
        "run.finished",
        {"state": "result_declared", "reason": "closed"},
        actor={"kind": "tool", "name": "t"},
        utc=_utc(t + timedelta(seconds=600)),
    )
    res = _read(run, t + timedelta(days=2), at=t + timedelta(seconds=100))
    assert res["elapsed_s"] == 100


def test_read_only(tmp_path: Path) -> None:
    run = _record(tmp_path)
    _attempt(run, 1800, T0 + timedelta(minutes=30))
    before = (run / "events.jsonl").read_bytes()
    files = sorted(p.name for p in run.iterdir())
    res = read_budget(run, now=T0 + timedelta(hours=1), env={})
    assert res["run_id"] == run.name
    assert (run / "events.jsonl").read_bytes() == before
    assert sorted(p.name for p in run.iterdir()) == files
    import ailsa.record.budget as mod

    source = Path(mod.__file__).read_text(encoding="utf-8")
    assert "append_event" not in source and "log_session" not in source


def test_no_run(tmp_path: Path) -> None:
    res = read_budget(None, env={})
    assert res["run_id"] is None and res["stage"] == "no_limit"


def test_format_line(tmp_path: Path) -> None:
    run = _record(tmp_path)
    t = T0 + timedelta(minutes=30)
    _attempt(run, 1800, t)
    line = format_budget_line(_read(run, t + timedelta(seconds=700)))
    assert "\n" not in line
    assert line.startswith("budget: limit 1800 s, elapsed 700 s, remaining 1100 s, stage reserve")
    assert "1260" in line and "720" in line and "380" in line
    bare = _record(tmp_path, "bare")
    assert format_budget_line(_read(bare, T0 + timedelta(minutes=5))) == "budget: no limit"
