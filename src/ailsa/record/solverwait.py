"""Bounded wait for solver rounds of a run (read-only; tools report, agents judge).

``wait_for_solver`` polls the event log for ``solver.started`` events without a matching
``solver.finished`` and returns when they have finished or the bound is reached. It takes no
writer lock, appends nothing and applies no threshold: it reports elapsed time next to the
round's own time limit and whether the recorded process is still alive on this host.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ailsa.record.log import read_events
from ailsa.record.workspace import host_alias

MAX_WAIT_S = 570.0


class UnknownIteration(Exception):
    """The requested solver round did not appear."""


@dataclass
class WaitResult:
    state: str  # finished | pending | none | ended-unrecorded
    waited_s: float
    rounds: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"state": self.state, "waited_s": self.waited_s, "rounds": self.rounds}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _parse_utc(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _rounds(
    events: list[dict[str, Any]],
    now: datetime,
    alive: Callable[[int], bool],
    here: str,
) -> dict[str, dict[str, Any]]:
    registered: dict[str, dict[str, Any]] = {}
    out: dict[str, dict[str, Any]] = {}
    for ev in events:
        typ = ev.get("type")
        payload = ev.get("payload") or {}
        it = payload.get("iteration")
        if not isinstance(it, str):
            continue
        if typ == "lsd.input.registered":
            registered[it] = payload
        elif typ == "solver.started":
            started = _parse_utc(ev.get("utc"))
            elapsed = (now - started).total_seconds() if started else None
            pid = payload.get("pid")
            same_host = ev.get("host") == here
            if isinstance(pid, int) and same_host:
                process = "alive" if alive(pid) else "gone"
            else:
                process = "unknown"
            timeout = payload.get("timeout_s")
            out[it] = {
                "iteration": it,
                "started_utc": ev.get("utc"),
                "elapsed_s": round(elapsed, 1) if elapsed is not None else None,
                "timeout_s": timeout,
                "past_time_limit": bool(
                    elapsed is not None and timeout is not None and elapsed > timeout
                ),
                "process": process,
                "status": "running",
            }
        elif typ == "solver.finished" and it in out:
            out[it]["status"] = "finished"
            out[it]["outcome"] = payload.get("outcome")
            out[it]["count"] = payload.get("count")
            out[it]["solver_elapsed_s"] = payload.get("elapsed_s")
    for it, rnd in out.items():
        reg = registered.get(it) or {}
        rnd["purpose"] = reg.get("purpose")
        rnd["path"] = reg.get("path")
        if rnd["status"] == "running" and rnd["process"] == "gone":
            rnd["status"] = "ended-unrecorded"
    return out


def wait_for_solver(
    run_dir: str | os.PathLike[str],
    *,
    iteration: str | None = None,
    max_wait_s: float = 100.0,
    poll_s: float = 5.0,
    grace_s: float = 30.0,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], datetime] = _utc_now,
    alive: Callable[[int], bool] = pid_alive,
) -> WaitResult:
    """Wait up to ``max_wait_s`` for the running rounds (or ``iteration``) to finish."""
    path = Path(run_dir)
    here = host_alias()
    t0 = clock()

    def snapshot() -> dict[str, dict[str, Any]]:
        rounds = _rounds(read_events(path)["events"], now(), alive, here)
        if any(r["status"] == "ended-unrecorded" for r in rounds.values()):
            # the writer may have appended solver.finished and exited between the read and
            # the liveness check: read once more before calling the round unrecorded
            rounds = _rounds(read_events(path)["events"], now(), alive, here)
        return rounds

    first = snapshot()
    if iteration is not None:
        watched = {iteration}
    else:
        watched = {k for k, r in first.items() if r["status"] != "finished"}
    grace_end = t0 + max(0.0, grace_s)
    current = first

    while True:
        if iteration is not None:
            known = iteration in current
            if known:
                watched = {iteration}
        else:
            for k, r in current.items():
                if k not in first and r["status"] != "finished":
                    watched.add(k)
            known = bool(watched)
        running = [k for k in watched if k in current and current[k]["status"] == "running"]
        elapsed = clock() - t0
        if known and not running:
            ended = any(current[k]["status"] == "ended-unrecorded" for k in watched if k in current)
            state = "ended-unrecorded" if ended else "finished"
            break
        if not known:
            if clock() >= grace_end or elapsed >= max_wait_s:
                if iteration is not None:
                    raise UnknownIteration(f"no solver round {iteration} in this run")
                state = "none"
                break
        elif elapsed >= max_wait_s:
            state = "pending"
            break
        # never sleep past the bound that ends this call (poll can be larger than what is left)
        bound = t0 + max_wait_s if known else min(grace_end, t0 + max_wait_s)
        sleep(max(0.0, min(poll_s, bound - clock())))
        current = snapshot()

    waited = clock() - t0
    if state == "none":
        done = [r for r in current.values() if r["status"] != "running"]
        rounds = done[-1:] if done else []
    else:
        rounds = [current[k] for k in sorted(watched) if k in current]
    return WaitResult(state=state, waited_s=round(waited, 1), rounds=rounds)
