"""Time budget of a run (read-only; tools report, agents judge).

``read_budget`` reports the run's time limit, where it came from, how much time has passed,
how much is left, the stage the run is in and the longest solver timeout that still fits. It
does time arithmetic only: it takes no writer lock, appends nothing, writes nothing and
decides nothing for the agents.

The limit comes from the latest ``run.attempt.started`` event written by the launcher (actor
kind ``launcher``), counted from that event's time. Only when no such event carries a positive
integer limit does the exported ``CASE_RUN_TIME_LIMIT_S`` count, counted from ``run.created``.
A zero, negative, non-integer or boolean value counts as absent. For a closed run the elapsed
time is measured up to ``run.finished``.

Stages: ``no_limit``; ``work`` (remaining time above the reserve); ``reserve`` (remaining time
at most ``RESERVE_S``); ``closing`` (at most ``CLOSING_S``); ``over`` (limit reached).

Basis of the two constants, fixed from run records and not guessed:

* ``CLOSING_S = 720``: the longest observed time from the end of the last solver round to the
  closed record in 14 completed team runs was 522 s (median about 140 s), plus about 60 s for
  the harness to exit after the close (the driver types the exit command after 30 s without a
  record change, polling every 15 s), plus about two minutes of slack for a small sample.
* ``RESERVE_S = 1260``: the closing time plus one bounded solver wait of 540 s, the cap the
  engineer uses; the longest gap between record events in the second round was 557 s.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ailsa.record.log import read_events

RESERVE_S = 1260
CLOSING_S = 720
LIMIT_ENV = "CASE_RUN_TIME_LIMIT_S"
STAGES = ("no_limit", "work", "reserve", "closing", "over")


def _parse_utc(text: Any) -> datetime | None:
    if not isinstance(text, str) or not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _valid_limit(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str):
        text = value.strip()
        if text.isascii() and text.isdigit() and int(text) > 0:
            return int(text)
    return None


def _empty(finished: bool = False) -> dict[str, Any]:
    return {
        "limit_s": None,
        "source": None,
        "started_utc": None,
        "elapsed_s": None,
        "remaining_s": None,
        "reserve_s": RESERVE_S,
        "closing_s": CLOSING_S,
        "stage": "no_limit",
        "solver_timeout_max_s": None,
        "finished": finished,
    }


def budget_from_events(
    events: list[dict[str, Any]],
    *,
    now: datetime,
    env: Mapping[str, str] | None = None,
    at: datetime | None = None,
) -> dict[str, Any]:
    """Compute the budget from the events of one run."""
    created: datetime | None = None
    finished_at: datetime | None = None
    closed = False
    limit: int | None = None
    start: datetime | None = None
    for ev in events:
        typ = ev.get("type")
        if typ == "run.created" and created is None:
            created = _parse_utc(ev.get("utc"))
        elif typ == "run.finished":
            closed = True
            finished_at = _parse_utc(ev.get("utc"))
        elif typ == "run.attempt.started":
            actor = ev.get("actor") or {}
            if not isinstance(actor, dict) or actor.get("kind") != "launcher":
                continue
            value = _valid_limit((ev.get("payload") or {}).get("time_limit_s"))
            when = _parse_utc(ev.get("utc"))
            if value is not None and when is not None:
                limit, start = value, when
    source = "record"
    if limit is None:
        limit = _valid_limit((env if env is not None else os.environ).get(LIMIT_ENV))
        start = created
        source = "env"
    result = _empty(closed)
    if limit is None or start is None:
        return result
    end = at or (finished_at if closed and finished_at else now)
    elapsed = max(0, int((end - start).total_seconds()))
    remaining = max(0, limit - elapsed)
    if elapsed >= limit:
        stage = "over"
    elif remaining <= CLOSING_S:
        stage = "closing"
    elif remaining <= RESERVE_S:
        stage = "reserve"
    else:
        stage = "work"
    result.update(
        limit_s=limit,
        source=source,
        started_utc=start.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        elapsed_s=elapsed,
        remaining_s=remaining,
        stage=stage,
        solver_timeout_max_s=max(0, remaining - CLOSING_S),
    )
    return result


def read_budget(
    run_dir: Path | None,
    *,
    now: datetime | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Read the budget of the run in ``run_dir`` (``None``: no run, no limit)."""
    if run_dir is None:
        return {"run_id": None, **_empty()}
    events = read_events(run_dir)["events"]
    result = budget_from_events(
        events, now=now or datetime.now(timezone.utc), env=env if env is not None else os.environ
    )
    return {"run_id": Path(run_dir).name, **result}


def format_budget_line(result: Mapping[str, Any]) -> str:
    """One line for text output."""
    if result.get("limit_s") is None:
        return "budget: no limit"
    return (
        f"budget: limit {result['limit_s']} s, elapsed {result['elapsed_s']} s, "
        f"remaining {result['remaining_s']} s, stage {result['stage']}, "
        f"reserve {result['reserve_s']} s, closing {result['closing_s']} s, "
        f"longest solver timeout {result['solver_timeout_max_s']} s"
    )
