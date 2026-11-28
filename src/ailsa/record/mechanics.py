"""Mechanics report: how a run actually executed, derived from its record alone.

Pure read; never writes into a run folder; no model judging; no structures or names in the
output. Everything comes from the event log, the fold state and the copied transcripts. The
report keeps of a declaration only the outcome enum, its validity, staleness and confidence.
Standard library only (plus the other record modules).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ailsa.record.events import HEARTBEAT, HOOK_ERRORS
from ailsa.record.fold import fold
from ailsa.record.log import read_events

SCHEMA = 1
COORDINATOR_ALIASES = frozenset({"main", "team-lead", "coordinator"})
SPECIALIST_TYPES = frozenset(
    {"nmr-chemist", "lsd-engineer", "solution-analyst", "devils-advocate", "diagnostic"}
)
DRIVER_NUDGE_PREFIX = "[ailsa-driver]"
# The team driver's operational rescue cap (imported by the driver); not a pass criterion.
DRIVER_MAX_NUDGES = 2
# Gate defaults: strict reading of D-07, a nudged or resumed run is a stalled run.
GATE_MAX_NUDGES = 0
GATE_MAX_RESUMES = 0
PERMISSION_WAITS = frozenset({"permission_prompt", "permission_request"})
CLOSE_REASON_CAP = 120

Tables = dict[str, Any]


def _payload(ev: dict[str, Any]) -> dict[str, Any]:
    p = ev.get("payload")
    return p if isinstance(p, dict) else {}


def _actor(ev: dict[str, Any]) -> dict[str, Any]:
    a = ev.get("actor")
    return a if isinstance(a, dict) else {}


def _parse(utc: Any) -> datetime | None:
    if not utc:
        return None
    try:
        dt = datetime.fromisoformat(str(utc).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _seconds(a: Any, b: Any) -> float | None:
    x, y = _parse(a), _parse(b)
    return round((y - x).total_seconds(), 3) if x and y else None


def _strip(agent_type: Any) -> str:
    return str(agent_type or "").removeprefix("ailsa-")


def _cut(events: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Events up to and including the first ``run.finished``, and the count after it."""
    for i, ev in enumerate(events):
        if ev.get("type") == "run.finished":
            return events[: i + 1], len(events) - i - 1
    return events, 0


def _tables(events: list[dict[str, Any]]) -> Tables:
    t: Tables = {"spawned": set(), "types": {}, "name_to_agent": {}, "type_to_agent": {}}
    for ev in events:
        p = _payload(ev)
        if ev.get("type") == "agent.spawned":
            aid = str(p.get("agent_id"))
            t["spawned"].add(aid)
            t["types"][aid] = p.get("agent_type")
            if p.get("agent_type"):
                t["type_to_agent"][str(p["agent_type"])] = aid
        elif ev.get("type") == "agent.message" and p.get("name") and p.get("agent_id"):
            t["name_to_agent"][str(p["name"])] = str(p["agent_id"])
    return t


def _resolve(key: str, t: Tables) -> str | None:
    """The spawned agent id a key stands for (same rules as the fold), else None."""
    if key in t["spawned"]:
        return key
    for table, probe in (
        (t["name_to_agent"], key),
        (t["type_to_agent"], key),
        (t["type_to_agent"], "ailsa-" + key),
        (t["type_to_agent"], key.removeprefix("ailsa-")),
    ):
        if probe in table:
            return str(table[probe])
    return None


def _classify(key: Any, t: Tables) -> tuple[str, str]:
    """("coordinator" | "specialist" | "other" | "unknown", label) for a message endpoint."""
    k = str(key or "")
    if k in COORDINATOR_ALIASES and k not in t["spawned"]:
        return "coordinator", "coordinator"
    aid = _resolve(k, t)
    if aid is not None:
        label = _strip(t["types"].get(aid)) or aid
        return ("specialist" if label in SPECIALIST_TYPES else "other"), label
    if _strip(k) in SPECIALIST_TYPES:
        return "specialist", _strip(k)
    return "unknown", k


def _agent_label(aid: Any, t: Tables) -> str:
    """Label used for per-agent tool and token counts: ``main``, a specialist type or the id."""
    k = str(aid or "")
    if not k or k == "main":
        return "main"
    resolved = _resolve(k, t)
    if resolved is not None:
        return _strip(t["types"].get(resolved)) or resolved
    return k


def _headline(manifest: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any]:
    final = manifest.get("final") or {}
    status = manifest.get("status") or {}
    fin_ev = next((e for e in events if e.get("type") == "run.finished"), None)
    closed_by = close_reason = None
    if fin_ev is not None:
        closed_by = "launcher" if _actor(fin_ev).get("kind") == "launcher" else "agent"
        reason = _payload(fin_ev).get("reason")
        close_reason = str(reason)[:CLOSE_REASON_CAP] if reason is not None else None
    return {
        "state": status.get("state"),
        "outcome": final.get("outcome"),
        "final_valid": bool(final.get("valid")),
        "final_stale": bool(final.get("stale")),
        "confidence": final.get("confidence"),
        "closed": fin_ev is not None,
        "closed_by": closed_by,
        "close_reason": close_reason,
    }


def _harness_version(events: list[dict[str, Any]], first_attempt: dict[str, Any] | None) -> Any:
    if first_attempt and first_attempt.get("harness_version"):
        return first_attempt["harness_version"]
    for ev in events:
        if ev.get("type") == "env.captured":
            h = _payload(ev).get("harness")
            if isinstance(h, dict) and h.get("version"):
                return h["version"]
    return None


def _execution(events: list[dict[str, Any]]) -> dict[str, Any]:
    attempts: dict[int, dict[str, Any]] = {}
    order: list[int] = []
    for ev in events:
        p = _payload(ev)
        if ev.get("type") not in ("run.attempt.started", "run.attempt.ended"):
            continue
        n = p.get("attempt")
        if not isinstance(n, int):
            continue
        if n not in attempts:
            attempts[n] = {
                "attempt": n,
                "reason": None,
                "exit_code": None,
                "elapsed_s": None,
                "harness_version": None,
                "argv": None,
            }
            order.append(n)
        a = attempts[n]
        if ev["type"] == "run.attempt.started":
            a["harness_version"] = p.get("harness_version")
            a["argv"] = p.get("argv")
        else:
            a["reason"] = p.get("reason")
            a["exit_code"] = p.get("exit_code")
            a["elapsed_s"] = p.get("elapsed_s")
    rows = [attempts[n] for n in order]
    first = rows[0] if rows else None
    argv = first.get("argv") if first else None
    if not rows:
        mode = "slash"
    elif isinstance(argv, list) and "-p" in argv:
        mode = "headless"
    else:
        mode = "interactive"
    return {
        "mode": mode,
        "attempts": [{k: v for k, v in r.items() if k != "argv"} for r in rows],
        "resumes": max(0, len(rows) - 1),
        "harness_version": _harness_version(events, first),
    }


def _runtime(events: list[dict[str, Any]], execution: dict[str, Any]) -> dict[str, Any]:
    created = next((e for e in events if e.get("type") == "run.created"), None)
    finished = next((e for e in events if e.get("type") == "run.finished"), None)
    if created is not None and finished is not None:
        seconds = _seconds(created.get("utc"), finished.get("utc"))
        source = "run_events"
    else:
        seconds = _seconds(events[0].get("utc"), events[-1].get("utc")) if events else None
        source = "first_last_event"
    elapsed = [
        a["elapsed_s"] for a in execution["attempts"] if isinstance(a["elapsed_s"], (int, float))
    ]
    attempts_s = round(float(sum(elapsed)), 3) if elapsed else None
    idle = (
        round(seconds - attempts_s, 3) if seconds is not None and attempts_s is not None else None
    )
    return {"seconds": seconds, "source": source, "attempts_s": attempts_s, "idle_s": idle}


def _team(events: list[dict[str, Any]], t: Tables) -> dict[str, Any]:
    specialists = sorted(
        {
            _strip(t["types"].get(a))
            for a in t["spawned"]
            if _strip(t["types"].get(a)) in SPECIALIST_TYPES
        }
    )
    distinct = sum(1 for a in t["spawned"] if _strip(t["types"].get(a)) in SPECIALIST_TYPES)
    return {
        "formed": distinct >= 2,
        "distinct_specialists": distinct,
        "specialists": specialists,
        "spawn_events": sum(1 for e in events if e.get("type") == "agent.spawned"),
        "named_spawns": len(t["name_to_agent"]),
    }


def _messages(events: list[dict[str, Any]], t: Tables) -> dict[str, Any]:
    matrix: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    c2s = s2c = s2s = unresolved = total = 0
    for ev in events:
        if ev.get("type") != "agent.message":
            continue
        p = _payload(ev)
        total += 1
        by_kind[str(p.get("kind"))] = by_kind.get(str(p.get("kind")), 0) + 1
        sk, sl = _classify(p.get("from"), t)
        rk, rl = _classify(p.get("to"), t)
        if sk == "unknown" or rk == "unknown":
            unresolved += 1
            continue
        key = f"{sl} -> {rl}"
        matrix[key] = matrix.get(key, 0) + 1
        if sk == "coordinator" and rk == "specialist":
            c2s += 1
        elif sk == "specialist" and rk == "coordinator":
            s2c += 1
        elif sk == "specialist" and rk == "specialist" and sl != rl:
            s2s += 1
        elif sk == "specialist" and rk == "specialist":
            # same type: a specialist writing to itself is not a direct hand-over
            pass
    return {
        "total": total,
        "by_kind": dict(sorted(by_kind.items())),
        "matrix": dict(sorted(matrix.items())),
        "coordinator_to_specialist": c2s,
        "specialist_to_coordinator": s2c,
        "specialist_to_specialist": s2s,
        "unresolved": unresolved,
    }


def _input(events: list[dict[str, Any]]) -> dict[str, Any]:
    nudges = humans = prompts = 0
    waits = {"permission_waits": 0, "idle_waits": 0, "other_waits": 0}
    for ev in events:
        typ = ev.get("type")
        p = _payload(ev)
        if typ == "prompt.submitted":
            prompts += 1
            if prompts == 1:
                continue
            if str(p.get("text") or "").startswith(DRIVER_NUDGE_PREFIX):
                nudges += 1
            elif not p.get("auto"):
                humans += 1
        elif typ == "human.waiting":
            nt = p.get("notification_type")
            if nt in PERMISSION_WAITS:
                waits["permission_waits"] += 1
            elif nt == "idle_prompt":
                waits["idle_waits"] += 1
            else:
                waits["other_waits"] += 1
    return {"prompts": prompts, "human_messages": humans, "driver_nudges": nudges, **waits}


def _models(manifest: dict[str, Any], t: Tables) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, entry in sorted((manifest.get("agents") or {}).items()):
        if not isinstance(entry, dict):
            continue
        label = "main" if key == "main" else _agent_label(key, t)
        out.setdefault(
            label,
            {
                "requested": entry.get("requested"),
                "actual": entry.get("actual"),
                "source": entry.get("source"),
            },
        )
    return out


def _hooks(run_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    errors = 0
    try:
        with open(run_dir / HOOK_ERRORS, encoding="utf-8", errors="replace") as fh:
            errors = sum(1 for line in fh if line.strip())
    except OSError:
        errors = 0
    harness = manifest.get("harness") or {}
    return {"recorded": bool(harness.get("hooks_recorded")), "hook_errors": errors}


def _read_heartbeat(run_dir: Path) -> dict[str, Any] | None:
    try:
        data = json.loads((run_dir / HEARTBEAT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _soft(report: dict[str, Any], section: str, fn: Callable[[], Any]) -> Any:
    try:
        return fn()
    except Exception as exc:  # one failing section never hides the others
        report["errors"][section] = f"{type(exc).__name__}: {exc}"[:300]
        return None


def mechanics(run_dir: str | Path, *, case: str | None = None) -> dict[str, Any]:
    """The mechanics report of one run folder (read only)."""
    path = Path(run_dir)
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "run_id": path.name,
        "case": case,
        "state": None,
        "outcome": None,
        "final_valid": False,
        "final_stale": False,
        "confidence": None,
        "closed": False,
        "closed_by": None,
        "close_reason": None,
        "execution": {"mode": None, "attempts": [], "resumes": 0, "harness_version": None},
        "runtime": {"seconds": None, "source": None, "attempts_s": None, "idle_s": None},
        "team": {},
        "messages": {},
        "input": {},
        "models": {},
        "hooks": {},
        "errors": {},
    }
    result = _soft(report, "events", lambda: read_events(path))
    if result is None:
        return report
    events_all = [e for e in result["events"] if isinstance(e, dict)]
    integrity = result["integrity"]
    if not events_all:
        report["errors"]["events"] = "no readable events"
    elif not integrity.get("clean", True):
        report["errors"]["integrity"] = f"event log not clean: {integrity.get('reason')}"
    events, after_finish = _cut(events_all)
    report["after_finish_events"] = after_finish
    if events:
        report["run_id"] = events[0].get("run_id") or path.name
    manifest = (
        _soft(
            report,
            "fold",
            lambda: fold(events_all, integrity, heartbeat=_read_heartbeat(path)),
        )
        or {}
    )
    tables = _tables(events)
    head = _soft(report, "headline", lambda: _headline(manifest, events))
    if head:
        report.update(head)
    execution = _soft(report, "execution", lambda: _execution(events))
    if execution:
        report["execution"] = execution
        runtime = _soft(report, "runtime", lambda: _runtime(events, execution))
        if runtime:
            report["runtime"] = runtime
    for name, fn in (
        ("team", lambda: _team(events, tables)),
        ("messages", lambda: _messages(events, tables)),
        ("input", lambda: _input(events)),
        ("models", lambda: _models(manifest, tables)),
        ("hooks", lambda: _hooks(path, manifest)),
    ):
        value = _soft(report, name, fn)
        if value is not None:
            report[name] = value
    return report
