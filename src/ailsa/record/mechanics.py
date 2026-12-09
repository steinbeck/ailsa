"""Mechanics report: how a run actually executed, derived from its record alone.

Pure read; never writes into a run folder; no model judging; no structures or names in the
output. Everything comes from the event log, the fold state and the copied transcripts. The
report keeps of a declaration only the outcome enum, its validity, staleness and confidence.
Standard library only (plus the other record modules).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ailsa.record.budget import budget_from_events
from ailsa.record.events import HEARTBEAT, HOOK_ERRORS
from ailsa.record.fold import fold
from ailsa.record.gates import GATE_REFUSED_EXIT
from ailsa.record.launcher import RESUME_NUDGE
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
# Phase 109 flow criteria: refusals of one gate in a row beyond this count as a stall.
FLOW_MAX_CONSECUTIVE_REFUSALS = 3
# The direct specialist-to-specialist directions the workflow allows (labels, from -> to).
DIRECT_ROUTES = frozenset(
    {
        ("lsd-engineer", "devils-advocate"),
        ("devils-advocate", "lsd-engineer"),
        ("lsd-engineer", "nmr-chemist"),
        ("devils-advocate", "nmr-chemist"),
        ("nmr-chemist", "lsd-engineer"),
        ("nmr-chemist", "devils-advocate"),
    }
)
VALIDATION_TAGS = ("[VALIDATION-PASSED]", "[VALIDATION-BLOCKED]")
COPY_TAG = "[COPY]"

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


def _valid_declaration(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The last ``final.declared`` event that no later ``final.withdrawn`` cancelled."""
    decl: dict[str, Any] | None = None
    for ev in events:
        if ev.get("type") == "final.declared":
            decl = ev
        elif ev.get("type") == "final.withdrawn":
            decl = None
    return decl


def _termination_reason(events: list[dict[str, Any]]) -> str | None:
    decl = _valid_declaration(events)
    if decl is None:
        return None
    reason = _payload(decl).get("termination_reason")
    return str(reason)[:CLOSE_REASON_CAP] if reason is not None else None


def _time_budget(events_all: list[dict[str, Any]]) -> dict[str, Any]:
    """Where the agent settled relative to the launcher's limit (record only, never the env)."""
    events, _ = _cut(events_all)
    decl = _valid_declaration(events)
    fin_ev = next((e for e in events_all if e.get("type") == "run.finished"), None)
    settle_ev: dict[str, Any] | None = None
    settled_by: str | None = None
    if decl is not None:
        settle_ev, settled_by = decl, "declaration"
    elif fin_ev is not None and _actor(fin_ev).get("kind") != "launcher":
        settle_ev, settled_by = fin_ev, "agent close"
    settle = _parse(settle_ev.get("utc")) if settle_ev else None
    finished = _parse(fin_ev.get("utc")) if fin_ev else None
    last = _parse(events_all[-1].get("utc")) if events_all else None
    now = settle or finished or last or datetime.now(timezone.utc)
    b = budget_from_events(events_all, now=now, env={}, at=settle)
    out: dict[str, Any] = {
        "limit_s": b["limit_s"],
        "source": b["source"],
        "settled_by": settled_by,
        "settled_s": None,
        "margin_s": None,
        "closed_s": None,
    }
    start = _parse(b["started_utc"])
    if b["limit_s"] is None or start is None:
        return out
    if settle is not None:
        out["settled_s"] = max(0, int((settle - start).total_seconds()))
        out["margin_s"] = b["limit_s"] - out["settled_s"]
    if finished is not None:
        out["closed_s"] = max(0, int((finished - start).total_seconds()))
    return out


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
    """Specialist types (not spawn ids) and whether they worked as a team.

    In hub-and-spoke mode every Agent call gets a new id, so ids would count one specialist
    several times, and spawns alone show no team. A team is formed when at least two
    specialist types took part and they either were spawned as named teammates (two types or
    more) or messaged each other directly at least once.
    """

    def kind(aid: Any) -> str:
        return _strip(t["types"].get(str(aid)))

    specialists = sorted({kind(a) for a in t["spawned"] if kind(a) in SPECIALIST_TYPES})
    named = {kind(a) for a in t["name_to_agent"].values() if kind(a) in SPECIALIST_TYPES}
    direct = _messages(events, t)["specialist_to_specialist"]
    distinct = len(specialists)
    return {
        "formed": distinct >= 2 and (len(named) >= 2 or direct >= 1),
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


def _channels(events: list[dict[str, Any]], t: Tables) -> dict[str, Any]:
    """The two direct channels of the workflow, from agent.message events.

    Review loop: lsd-engineer <-> devils-advocate. A copy of the devil's advocate's result to the
    coordinator (``[COPY]``) is counted, but the record decides (D-14): each review cycle (one
    engineer review request to the next) with a tagged result must hold the devil's advocate's
    validation result and, for a PASSED reply, the solver-input approval. Chemist channel:
    lsd-engineer or devils-advocate ask the nmr-chemist directly. Any other
    specialist-to-specialist direction is reported as off-route (a warning only).
    """
    out: dict[str, Any] = {
        "review_requests": 0,
        "review_replies": 0,
        "copies": 0,
        "chemist_requests": 0,
        "chemist_replies": 0,
    }
    off_route: dict[str, int] = {}
    uncopied = 0
    pending = False  # a validation result sent to the engineer and not yet copied
    for ev in events:
        if ev.get("type") != "agent.message":
            continue
        p = _payload(ev)
        sk, sl = _classify(p.get("from"), t)
        rk, rl = _classify(p.get("to"), t)
        text = str(p.get("text") or "")
        if sk == "specialist" and rk == "coordinator":
            if sl == "devils-advocate" and text.lstrip().startswith(COPY_TAG):
                out["copies"] += 1
                pending = False
            continue
        if sk != "specialist" or rk != "specialist" or sl == rl:
            continue
        route = (sl, rl)
        if route not in DIRECT_ROUTES:
            key = f"{sl} -> {rl}"
            off_route[key] = off_route.get(key, 0) + 1
        elif route == ("lsd-engineer", "devils-advocate"):
            out["review_requests"] += 1
        elif route == ("devils-advocate", "lsd-engineer"):
            out["review_replies"] += 1
            if any(tag in text for tag in VALIDATION_TAGS):
                if pending:
                    uncopied += 1
                pending = True
        elif rl == "nmr-chemist":
            out["chemist_requests"] += 1
        else:
            out["chemist_replies"] += 1
    out["off_route"] = dict(sorted(off_route.items()))
    out["uncopied_results"] = uncopied + (1 if pending else 0)
    out.update(_review_cycles(events, t))
    return out


def _review_cycles(events: list[dict[str, Any]], t: Tables) -> dict[str, int]:
    """Review cycles with a tagged reply, and how many of them hold their recorded result."""
    cycles: list[dict[str, bool]] = []
    cur = {"tagged": False, "passed": False, "validated": False, "approved": False}

    carry = {"validated": False, "approved": False}  # the advocate's records of untagged cycles

    def close() -> None:
        if cur["tagged"]:
            # the engineer may ask again before the advocate replies: the advocate's record of the
            # earlier request then stands before the reply that belongs to it (used once)
            cur["validated"] = cur["validated"] or carry["validated"]
            cur["approved"] = cur["approved"] or carry["approved"]
            cycles.append(dict(cur))
            carry["validated"] = carry["approved"] = False
        else:
            # hand over the previous cycle only: a record does not survive a record-less cycle
            carry["validated"] = cur["validated"]
            carry["approved"] = cur["approved"]
        for k in cur:
            cur[k] = False

    for ev in events:
        typ = ev.get("type")
        p = _payload(ev)
        if typ == "agent.message":
            sk, sl = _classify(p.get("from"), t)
            rk, rl = _classify(p.get("to"), t)
            if (sk, rk) != ("specialist", "specialist"):
                continue
            if (sl, rl) == ("lsd-engineer", "devils-advocate"):
                close()
            elif (sl, rl) == ("devils-advocate", "lsd-engineer"):
                text = str(p.get("text") or "")
                if any(tag in text for tag in VALIDATION_TAGS):
                    cur["tagged"] = True
                    if VALIDATION_TAGS[0] in text:
                        cur["passed"] = True
        elif typ in ("validation.result", "gate.result"):
            aid = _actor(ev).get("agent_id")
            by_da = bool(aid) and _classify(aid, t)[1] == "devils-advocate"
            if typ == "validation.result" and by_da:
                cur["validated"] = True
            elif (
                typ == "gate.result"
                and p.get("gate") == "solver-input"
                and p.get("verdict") == "approved"
                and (by_da or not aid)
            ):
                cur["approved"] = True
    close()
    recorded = sum(
        1 for c in cycles if c["validated"] and (c["approved"] or not c["passed"])
    )
    return {
        "review_results": len(cycles),
        "recorded_results": recorded,
        "unrecorded_results": len(cycles) - recorded,
    }


GATES_WITH_RETRY = ("solver-input", "final-checks")


def _gates(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Gate decisions from gate.result events and the gate warnings."""
    decisions: dict[str, dict[str, int]] = {}
    refusals: dict[str, int] = {}
    run_len: dict[str, int] = {}
    longest: dict[str, int] = {}
    last: dict[str, str] = {}
    solver_starts = solver_passes = 0
    final_passed = False
    warn = {"gate_unattributed": 0, "gate_error": 0, "identity_review_unavailable": 0}
    for ev in events:
        typ = ev.get("type")
        p = _payload(ev)
        if typ == "solver.started":
            solver_starts += 1
        elif typ == "warning.raised":
            code = str(p.get("code"))
            if code in warn:
                warn[code] += 1
        elif typ == "gate.result":
            gate, verdict = str(p.get("gate")), str(p.get("verdict"))
            row = decisions.setdefault(gate, {})
            row[verdict] = row.get(verdict, 0) + 1
            last[gate] = verdict
            if verdict == "refused":
                refusals[gate] = refusals.get(gate, 0) + 1
                run_len[gate] = run_len.get(gate, 0) + 1
                longest[gate] = max(longest.get(gate, 0), run_len[gate])
            else:
                run_len[gate] = 0
            if gate == "solver-input" and verdict == "passed":
                solver_passes += 1
            if gate == "final-checks" and verdict == "passed":
                final_passed = True
    return {
        "decisions": {g: dict(sorted(v.items())) for g, v in sorted(decisions.items())},
        "refusals": dict(sorted(refusals.items())),
        "max_consecutive_refusals": dict(sorted(longest.items())),
        "unresolved_refusals": [g for g in GATES_WITH_RETRY if last.get(g) == "refused"],
        "solver_starts": solver_starts,
        "solver_passes": solver_passes,
        "final_passed": final_passed,
        "unattributed": warn["gate_unattributed"],
        "errors": warn["gate_error"],
        "identity_unavailable": warn["identity_review_unavailable"],
    }


def _input(events: list[dict[str, Any]]) -> dict[str, Any]:
    nudges = humans = prompts = resumes = 0
    waits = {"permission_waits": 0, "idle_waits": 0, "other_waits": 0}
    resume_text = RESUME_NUDGE.strip()
    for ev in events:
        typ = ev.get("type")
        p = _payload(ev)
        if typ == "prompt.submitted":
            prompts += 1
            if prompts == 1:
                continue
            text = str(p.get("text") or "")
            if text.startswith(DRIVER_NUDGE_PREFIX):
                nudges += 1
            elif text.strip() == resume_text:
                # The launcher's own prompt of a resumed headless attempt, not human input
                # (the resume itself is counted, and capped, under execution.resumes).
                resumes += 1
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
    return {
        "prompts": prompts,
        "human_messages": humans,
        "driver_nudges": nudges,
        "launcher_resumes": resumes,
        **waits,
    }


def _models(manifest: dict[str, Any], t: Tables) -> dict[str, Any]:
    """Model per agent label; ``all_actual`` keeps the model of every agent under that label
    (several spawns of one specialist type), None for an agent that reported none."""
    out: dict[str, Any] = {}
    for key, entry in sorted((manifest.get("agents") or {}).items()):
        if not isinstance(entry, dict):
            continue
        label = "main" if key == "main" else _agent_label(key, t)
        row = out.setdefault(
            label,
            {
                "requested": entry.get("requested"),
                "actual": entry.get("actual"),
                "source": entry.get("source"),
                "all_actual": [],
            },
        )
        row["all_actual"].append(entry.get("actual"))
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


# Tools whose successful call always prints something: empty output means nothing usable.
MUST_PRINT = frozenset(
    {
        "read",
        "pick",
        "analyze",
        "dereplicate",
        "identify",
        "predict",
        "detect",
        "lsd",
        "fragment",
        "case",
    }
)
SOLVER_UNUSABLE = ("error", "timeout", "blocked", "not_run")
SOLVER_NEGATIVE = ("no_solution", "limit_reached")
USABILITY_RULES: tuple[tuple[str, str], ...] = (
    ("exit_code", "A tool call that exits with a non-zero code is unusable."),
    (
        "empty_output",
        "A tool call that exits with 0 but prints nothing, where the tool always prints "
        f"({', '.join(sorted(MUST_PRINT))}), is unusable.",
    ),
    ("solver_error", "A solver run that ends with outcome error is unusable."),
    ("solver_timeout", "A solver run that ends with outcome timeout is unusable."),
    ("solver_blocked", "A solver run that ends with outcome blocked is unusable."),
    ("solver_not_run", "A solver run that ends with outcome not_run is unusable."),
    (
        "negative",
        "A solver run with no_solution or limit_reached is a usable negative result, counted "
        "separately.",
    ),
    (
        "one_unit",
        "Each tool call counts once: a solver run is judged together with the ailsa lsd call "
        "of the same agent that ran it (a non-zero exit wins, then solutions, then the "
        "unusable outcomes, then the negative ones); a solver run without such a call counts "
        "as its own unit (solver_only).",
    ),
    (
        "harness_errors",
        "A tool result the harness marked as an error in a transcript (any tool, ailsa or "
        "not) is reported separately as harness_errors and is not counted as an unusable "
        "tool output: a failing ailsa call already counts under exit_code.",
    ),
)
USAGE_FIELDS = (
    ("input", "input_tokens"),
    ("output", "output_tokens"),
    ("cache_creation", "cache_creation_input_tokens"),
    ("cache_read", "cache_read_input_tokens"),
)
INFER_WINDOW = 3
# A shell command that sets the agent id itself (the hook's own line is stripped from the record).
AGENT_ID_ASSIGNMENT = "AILSA_AGENT_ID="


def _words(argv: Any) -> list[str]:
    if not isinstance(argv, list):
        return []
    return [a for a in argv if isinstance(a, str) and not a.startswith("-")][:2]


def _infer_agent(events: list[dict[str, Any]], i: int, words: list[str], t: Tables) -> str | None:
    """Agent of the nearest tool.shell within three events that contains the tool's words."""
    if not words:
        return None
    near = [i + k for k in range(1, INFER_WINDOW + 1)] + [i - k for k in range(1, INFER_WINDOW + 1)]
    for j in near:
        if not 0 <= j < len(events) or events[j].get("type") != "tool.shell":
            continue
        cmd = str(_payload(events[j]).get("command") or "")
        if all(w in cmd for w in words):
            return _agent_label(_actor(events[j]).get("agent_id"), t)
    return None


def _tools(
    events: list[dict[str, Any]], t: Tables, harness_errors: dict[str, int]
) -> dict[str, Any]:
    by_agent: dict[str, dict[str, int]] = {}

    def row(label: str) -> dict[str, int]:
        return by_agent.setdefault(label, {"shell": 0, "tool": 0, "unusable": 0})

    unusable: dict[str, int] = {}
    warnings: dict[str, int] = {}
    invoked = usable = negative = solver_only = 0
    recorded = inferred = unattributed = 0
    overrides = 0
    gate_refusals = 0
    # Solver outcomes not yet tied to a call, per agent id ("" when none was stamped). The
    # solver writes solver.finished during the call; tool.invoked follows when the call ends.
    pending: dict[str, list[tuple[str, str]]] = {}

    def bad(label: str, reason: str) -> None:
        unusable[reason] = unusable.get(reason, 0) + 1
        row(label)["unusable"] += 1

    def judge_solver(label: str, outcomes: list[str]) -> None:
        """One unit for a call (or a lone solver run) from its solver outcomes."""
        nonlocal usable, negative
        if "solutions" in outcomes:
            usable += 1
        elif any(o in SOLVER_UNUSABLE for o in outcomes):
            bad(label, "solver_" + next(o for o in outcomes if o in SOLVER_UNUSABLE))
        elif any(o in SOLVER_NEGATIVE for o in outcomes):
            negative += 1
        else:
            usable += 1

    for i, ev in enumerate(events):
        typ = ev.get("type")
        p = _payload(ev)
        if typ == "warning.raised":
            code = str(p.get("code"))
            warnings[code] = warnings.get(code, 0) + 1
        elif typ == "tool.shell":
            row(_agent_label(_actor(ev).get("agent_id"), t))["shell"] += 1
            if AGENT_ID_ASSIGNMENT in str(p.get("command") or ""):
                overrides += 1
        elif typ == "tool.invoked":
            invoked += 1
            words = _words(p.get("argv"))
            aid = _actor(ev).get("agent_id")
            if aid:
                label = _agent_label(aid, t)
                recorded += 1
            else:
                guess = _infer_agent(events, i, words, t)
                if guess is not None:
                    label = guess
                    inferred += 1
                else:
                    label = "unattributed"
                    unattributed += 1
            row(label)["tool"] += 1
            outcomes = (
                [o for o, _ in pending.pop(str(aid or ""), [])]
                if words and words[0] == "lsd"
                else []
            )
            code_ = p.get("exit_code")
            if code_ == GATE_REFUSED_EXIT:
                # A gate refusal is a normal tool result: the agent completes the step and retries.
                gate_refusals += 1
                row(label)["refused"] = row(label).get("refused", 0) + 1
            elif code_ != 0:
                bad(label, "exit_code")
            elif outcomes:
                judge_solver(label, outcomes)
            elif p.get("stdout_bytes") == 0 and words and words[0] in MUST_PRINT:
                bad(label, "empty_output")
            else:
                usable += 1
        elif typ == "solver.finished":
            aid = _actor(ev).get("agent_id")
            label = _agent_label(aid, t) if aid else "unattributed"
            pending.setdefault(str(aid or ""), []).append((str(p.get("outcome")), label))
    for runs in pending.values():
        for outcome, label in runs:
            solver_only += 1
            judge_solver(label, [outcome])
    harness_total = sum(harness_errors.values())
    kinds = [n for n in (recorded, inferred, unattributed) if n]
    if not invoked or (unattributed and not recorded and not inferred):
        attribution = "none"
    elif recorded and not inferred and not unattributed:
        attribution = "recorded"
    elif inferred and not recorded and not unattributed:
        attribution = "inferred"
    else:
        attribution = "mixed" if kinds else "none"
    if overrides and recorded:
        # An agent set its own id at least once: a recorded id may be one it asserted.
        attribution = "self_asserted"
    return {
        "invoked": invoked,
        "usable": usable,
        "negative": negative,
        "unusable": sum(unusable.values()),
        "unusable_by_reason": dict(sorted(unusable.items())),
        "solver_only": solver_only,
        "harness_errors": harness_total,
        "harness_errors_by_agent": dict(sorted(harness_errors.items())),
        "by_agent": dict(sorted(by_agent.items())),
        "attribution": attribution,
        "recorded_count": recorded,
        "inferred_count": inferred,
        "unattributed_count": unattributed,
        "agent_id_overrides": overrides,
        "gate_refusals": gate_refusals,
        "warnings_by_code": dict(sorted(warnings.items())),
    }


def _transcript_files(run_dir: Path) -> list[tuple[Path, str | None]] | None:
    root = run_dir / "transcript"
    if root.is_symlink() or not root.is_dir():
        return None
    files: list[tuple[Path, str | None]] = []
    for p in sorted(root.rglob("*.jsonl")):
        if p.is_symlink() or not p.is_file():
            continue
        hint = None
        if p.parent.name == "subagents" and p.name.startswith("agent-"):
            hint = p.stem[len("agent-") :]
        files.append((p, hint))
    return files


def _blank_usage() -> dict[str, int]:
    return {"input": 0, "output": 0, "cache_creation": 0, "cache_read": 0, "total": 0}


def _scan_transcripts(run_dir: Path, events: list[dict[str, Any]], t: Tables) -> dict[str, Any]:
    """One streaming pass: token usage (each API message once) and harness tool errors."""
    files = _transcript_files(run_dir)
    total = _blank_usage()
    per_agent: dict[str, dict[str, int]] = {}
    harness_errors: dict[str, int] = {}
    seen: set[str] = set()
    seen_agents: set[str] = set()
    messages = no_id = 0
    for path, hint in files or []:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                try:
                    line = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(line, dict):
                    continue
                aid = line.get("agentId") or hint
                if aid:
                    seen_agents.add(str(aid))
                label = _agent_label(aid, t)
                msg = line.get("message")
                if not isinstance(msg, dict):
                    continue
                if line.get("type") == "assistant":
                    mid = msg.get("id")
                    if isinstance(mid, str) and mid:
                        if mid in seen:
                            continue
                        seen.add(mid)
                    else:
                        no_id += 1
                    usage = msg.get("usage")
                    if not isinstance(usage, dict):
                        continue
                    messages += 1
                    row = per_agent.setdefault(label, _blank_usage())
                    for key, field in USAGE_FIELDS:
                        n = usage.get(field)
                        n = n if isinstance(n, int) and not isinstance(n, bool) else 0
                        row[key] += n
                        row["total"] += n
                        total[key] += n
                        total["total"] += n
                elif line.get("type") == "user" and isinstance(msg.get("content"), list):
                    for item in msg["content"]:
                        if (
                            isinstance(item, dict)
                            and item.get("type") == "tool_result"
                            and item.get("is_error") is True
                        ):
                            harness_errors[label] = harness_errors.get(label, 0) + 1
    reasons: list[str] = []
    if files is None:
        reasons.append("no transcript folder in the run")
    for ev in events:
        if ev.get("type") == "warning.raised":
            code = _payload(ev).get("code")
            if code in ("transcript_size_cap", "transcript_path_refused"):
                reasons.append(f"warning {code}")
    if files is not None:
        for aid in sorted(t["spawned"]):
            label = _strip(t["types"].get(aid))
            if label in SPECIALIST_TYPES and aid not in seen_agents:
                reasons.append(f"no transcript for {label}")
    tokens = {
        **total,
        "per_agent": dict(sorted(per_agent.items())),
        "messages": messages,
        "lines_without_id": no_id,
        "incomplete": bool(reasons),
        "incomplete_reasons": sorted(set(reasons)),
    }
    return {"tokens": tokens, "harness_errors": harness_errors}


def _models_as_requested(report: dict[str, Any], expect_model: str) -> bool | None:
    """Every agent ran exactly ``expect_model`` (a bracket suffix such as ``[1m]`` allowed).

    No prefix match: ``claude-opus-5`` must not accept ``claude-opus-5-5``. False when any
    agent ran another model; None when there is no model evidence or any agent reported none.
    """
    pattern = re.compile(re.escape(expect_model) + r"(\[[^\]]*\])?")
    values: list[Any] = []
    for m in (report.get("models") or {}).values():
        if not isinstance(m, dict):
            continue
        every = m.get("all_actual")
        values += list(every) if isinstance(every, list) else [m.get("actual")]
    if any(v and not pattern.fullmatch(str(v)) for v in values):
        return False
    if not values or any(not v for v in values):
        return None
    return True


def _flow_criteria(
    report: dict[str, Any], errors: dict[str, Any], declared: bool
) -> dict[str, bool | None]:
    """The phase-109 workflow criteria; None when the section they read failed."""
    ch = report.get("channels") or {}
    ga = report.get("gates") or {}
    ch_ok = bool(ch) and "channels" not in errors
    ga_ok = bool(ga) and "gates" not in errors
    proposal = declared and report.get("outcome") == "proposal"
    longest = max((ga.get("max_consecutive_refusals") or {}).values(), default=0)
    return {
        "review_loop_both_directions": (
            (int(ch.get("review_requests") or 0) >= 1 and int(ch.get("review_replies") or 0) >= 1)
            if ch_ok
            else None
        ),
        "da_results_copied": (
            (
                int(ch.get("review_results") or 0) >= 1
                and int(ch.get("unrecorded_results") or 0) == 0
            )
            if ch_ok
            else None
        ),
        "gate_decisions_recorded": (
            (
                int(ga.get("solver_passes") or 0) >= int(ga.get("solver_starts") or 0)
                and (not proposal or ga.get("final_passed") is True)
            )
            if ga_ok
            else None
        ),
        "no_gate_stall": (
            (longest <= FLOW_MAX_CONSECUTIVE_REFUSALS and not ga.get("unresolved_refusals"))
            if ga_ok
            else None
        ),
        "no_gate_errors": (int(ga.get("errors") or 0) == 0) if ga_ok else None,
    }


def team_gate(
    report: dict[str, Any],
    post: dict[str, Any] | None,
    *,
    max_nudges: int = GATE_MAX_NUDGES,
    max_resumes: int = GATE_MAX_RESUMES,
    expect_model: str | None = None,
    flow: bool = False,
) -> dict[str, Any]:
    """The unattended-run criteria of D-07 for one report plus the driver's post-run evidence.

    A criterion whose evidence is absent is None, listed under ``missing`` and fails the gate.
    A report section that failed is absent evidence, never a zero. ``report_complete`` fails on
    any report error and on any hook event the hook could not write (``hook_errors``), since a
    lost PermissionRequest would otherwise read as "no permission waits".
    """
    post = post if isinstance(post, dict) else {}
    errors = report.get("errors") or {}
    hooks = report.get("hooks") or {}
    ex = report.get("execution") or {}
    ex_ok = "execution" not in errors and "events" not in errors
    attempts = ex.get("attempts") or []
    resumes = int(ex.get("resumes") or 0)
    inp = report.get("input") or {}
    inp_ok = bool(inp) and "input" not in errors
    msgs = report.get("messages") or {}
    msgs_ok = bool(msgs) and "messages" not in errors
    declared = bool(report.get("final_valid")) and not report.get("final_stale")
    reasons = [str(a.get("reason") or "") for a in attempts]
    close_reason = str(report.get("close_reason") or "").lower()
    nudges = int(inp.get("driver_nudges") or 0)
    if isinstance(post.get("nudge_count"), int):
        nudges = max(nudges, post["nudge_count"])

    def counted(ok: bool, value: bool) -> bool | None:
        return value if ok else None

    exit_path = post.get("exit_path")
    clean_exit: bool | None
    if exit_path in ("exit_command", "self"):
        # The driver also reports exit_command on its hard-limit path: the launcher must
        # have ended cleanly too (None: the driver could not read meta.json).
        clean_exit = post.get("launcher_rc") in (0, None)
    elif exit_path in ("sigterm", "sigkill", "no_start"):
        clean_exit = False
    elif exit_path == "launcher_ended":
        # An agent that closes the run itself seals the record before the launcher can append
        # its attempt-ended event; the runner's own launcher result then stands in for it.
        last_reason = reasons[-1] if reasons else ""
        if not last_reason and post.get("launcher_reason") == "exited" and post.get(
            "launcher_rc"
        ) == 0:
            last_reason = "exited"
        clean_exit = (
            last_reason == "exited"
            and (bool(report.get("closed")) or declared)
            and resumes <= max_resumes
        )
    else:
        clean_exit = None

    leftover = post.get("leftover")
    verify = post.get("verify_clean")
    criteria: dict[str, bool | None] = {
        "settled_by_agent": declared or report.get("closed_by") == "agent",
        "no_time_limit": counted(
            ex_ok,
            "time_limit" not in reasons
            and not any(w in close_reason for w in ("time limit", "time_limit", "deadline")),
        ),
        "no_permission_waits": counted(inp_ok, int(inp.get("permission_waits") or 0) == 0),
        "no_human_messages": counted(inp_ok, int(inp.get("human_messages") or 0) == 0),
        "nudges_within_cap": counted(inp_ok, nudges <= max_nudges),
        "resumes_within_cap": counted(ex_ok, resumes <= max_resumes),
        "direct_specialist_messages": counted(
            msgs_ok, int(msgs.get("specialist_to_specialist") or 0) >= 1
        ),
        "verify_clean": verify if isinstance(verify, bool) else None,
        "clean_exit": clean_exit,
        "no_leftovers": (len(leftover) == 0) if isinstance(leftover, list) else None,
        "report_complete": not errors and hooks.get("hook_errors") == 0,
        "hooks_recorded": (hooks.get("recorded") is True) if hooks else None,
    }
    if expect_model:
        criteria["models_as_requested"] = _models_as_requested(report, expect_model)
    if flow:
        criteria.update(_flow_criteria(report, errors, declared))
    missing = [k for k, v in criteria.items() if v is None]
    return {
        "pass": all(v is True for v in criteria.values()),
        "criteria": criteria,
        "missing": missing,
        "caps": {"max_nudges": max_nudges, "max_resumes": max_resumes},
    }


def _cell(value: Any) -> str:
    return "-" if value is None else str(value).replace("|", "/")


def _kv_table(rows: list[tuple[str, Any]], head: tuple[str, str] = ("item", "value")) -> list[str]:
    out = [f"| {head[0]} | {head[1]} |", "| --- | --- |"]
    out += [f"| {_cell(k)} | {_cell(v)} |" for k, v in rows]
    return out


def _budget_cell(tb: Any) -> str:
    if not isinstance(tb, dict) or tb.get("limit_s") is None:
        return "-"
    if tb.get("settled_by") is None or tb.get("settled_s") is None:
        return (
            f"limit {tb['limit_s']} s; not settled by the agent; closed at {tb.get('closed_s')} s"
        )
    return (
        f"limit {tb['limit_s']} s; settled by {tb['settled_by']} at {tb['settled_s']} s; "
        f"margin {tb['margin_s']} s"
    )


def render_markdown(report: dict[str, Any]) -> str:
    """Markdown rendering of one report (sections: team, messages, tools, tokens, ...)."""
    r = report
    ex = r.get("execution") or {}
    rt = r.get("runtime") or {}
    team = r.get("team") or {}
    msgs = r.get("messages") or {}
    tools = r.get("tools") or {}
    tok = r.get("tokens") or {}
    inp = r.get("input") or {}
    lines = [
        f"# Mechanics report: {r.get('case') or r.get('run_id')}",
        "",
        f"Run `{r.get('run_id')}`; state {_cell(r.get('state'))}; outcome {_cell(r.get('outcome'))}"
        f" (valid {r.get('final_valid')}, stale {r.get('final_stale')}, "
        f"confidence {_cell(r.get('confidence'))}).",
        "Derived from the run record only; no model judged anything. Usability rules:",
        "",
    ]
    lines += [f"- `{rid}`: {text}" for rid, text in USABILITY_RULES]
    lines += ["", "## Team", ""]
    lines += _kv_table(
        [
            ("formed", team.get("formed")),
            ("distinct specialists", team.get("distinct_specialists")),
            ("specialists", ", ".join(team.get("specialists") or [])),
            ("spawn events", team.get("spawn_events")),
            ("named spawns", team.get("named_spawns")),
        ]
    )
    lines += ["", "## Messages", ""]
    lines += _kv_table(
        [
            ("total", msgs.get("total")),
            ("coordinator to specialist", msgs.get("coordinator_to_specialist")),
            ("specialist to coordinator", msgs.get("specialist_to_coordinator")),
            ("specialist to specialist", msgs.get("specialist_to_specialist")),
            ("unresolved", msgs.get("unresolved")),
        ]
    )
    lines += [""]
    lines += _kv_table(sorted((msgs.get("matrix") or {}).items()), ("sender -> receiver", "count"))
    ch = r.get("channels") or {}
    lines += ["", "## Channels", ""]
    lines += _kv_table(
        [
            ("review requests (lsd-engineer -> devils-advocate)", ch.get("review_requests")),
            ("review replies (devils-advocate -> lsd-engineer)", ch.get("review_replies")),
            ("copies to the coordinator", ch.get("copies")),
            ("devils-advocate results without a copy", ch.get("uncopied_results")),
            ("review results recorded by the devil's advocate", ch.get("recorded_results")),
            ("review results without a record", ch.get("unrecorded_results")),
            ("requests to the nmr-chemist", ch.get("chemist_requests")),
            ("replies from the nmr-chemist", ch.get("chemist_replies")),
        ]
    )
    lines += [""]
    lines += _kv_table(
        sorted((ch.get("off_route") or {}).items()), ("off-route direction", "count")
    )
    ga = r.get("gates") or {}
    lines += ["", "## Gates", ""]
    lines += _kv_table(
        [
            ("decisions", json.dumps(ga.get("decisions") or {})),
            ("refusals by gate", json.dumps(ga.get("refusals") or {})),
            ("longest run of refusals", json.dumps(ga.get("max_consecutive_refusals") or {})),
            ("unresolved refusals", ", ".join(ga.get("unresolved_refusals") or []) or "none"),
            (
                "solver starts / solver-input passes",
                f"{ga.get('solver_starts')} / {ga.get('solver_passes')}",
            ),
            ("final checks passed", ga.get("final_passed")),
            ("unattributed gate calls", ga.get("unattributed")),
            ("gate errors", ga.get("errors")),
            ("results on an unavailable identity review (warning)", ga.get("identity_unavailable")),
        ]
    )
    lines += ["", "## Tools", ""]
    lines += _kv_table(
        [
            ("invoked", tools.get("invoked")),
            ("usable", tools.get("usable")),
            ("negative (usable)", tools.get("negative")),
            ("unusable", tools.get("unusable")),
            ("unusable by reason", json.dumps(tools.get("unusable_by_reason") or {})),
            ("gate refusals (exit 3)", tools.get("gate_refusals")),
            ("solver runs without a recorded call", tools.get("solver_only")),
            ("harness errors (any tool, not counted above)", tools.get("harness_errors")),
            ("attribution", tools.get("attribution")),
            (
                "recorded / inferred / unattributed",
                f"{tools.get('recorded_count')} / {tools.get('inferred_count')} / "
                f"{tools.get('unattributed_count')}",
            ),
            ("agent ids set by the agent itself", tools.get("agent_id_overrides")),
            ("warnings by code", json.dumps(tools.get("warnings_by_code") or {})),
        ]
    )
    lines += ["", "| agent | shell | tool | unusable |", "| --- | --- | --- | --- |"]
    for label, c in (tools.get("by_agent") or {}).items():
        lines.append(f"| {label} | {c['shell']} | {c['tool']} | {c['unusable']} |")
    lines += ["", "## Tokens", ""]
    lines += _kv_table(
        [
            ("input", tok.get("input")),
            ("output", tok.get("output")),
            ("cache creation", tok.get("cache_creation")),
            ("cache read", tok.get("cache_read")),
            ("total", tok.get("total")),
            (
                "incomplete",
                f"{tok.get('incomplete')} {tok.get('incomplete_reasons') or ''}".strip(),
            ),
        ]
    )
    lines += [
        "",
        "| agent | input | output | cache read | total |",
        "| --- | --- | --- | --- | --- |",
    ]
    for label, c in (tok.get("per_agent") or {}).items():
        lines.append(
            f"| {label} | {c['input']} | {c['output']} | {c['cache_read']} | {c['total']} |"
        )
    lines += ["", "## Input and waits", ""]
    lines += _kv_table(sorted(inp.items()))
    lines += ["", "## Runtime and attempts", ""]
    lines += _kv_table(
        [
            ("mode", ex.get("mode")),
            ("runtime seconds", rt.get("seconds")),
            ("runtime source", rt.get("source")),
            ("attempts seconds", rt.get("attempts_s")),
            ("idle seconds", rt.get("idle_s")),
            ("resumes", ex.get("resumes")),
            ("harness version", ex.get("harness_version")),
            ("closed by", r.get("closed_by")),
            ("close reason", r.get("close_reason")),
            ("termination reason", r.get("termination_reason")),
            ("time budget", _budget_cell(r.get("time_budget"))),
        ]
    )
    for a in ex.get("attempts") or []:
        lines.append(
            f"- attempt {a.get('attempt')}: {_cell(a.get('reason'))}, "
            f"exit {_cell(a.get('exit_code'))}, {_cell(a.get('elapsed_s'))} s"
        )
    lines += ["", "## Models", ""]
    lines += [
        f"- {k}: requested {_cell(m.get('requested'))}, actual {_cell(m.get('actual'))} "
        f"({_cell(m.get('source'))})"
        for k, m in (r.get("models") or {}).items()
    ]
    lines += ["", "## Hooks", ""]
    lines += _kv_table(sorted((r.get("hooks") or {}).items()))
    lines += ["", "## Errors", ""]
    errs = r.get("errors") or {}
    lines += [f"- {k}: {v}" for k, v in sorted(errs.items())] or ["none"]
    gate = r.get("gate")
    if gate:
        lines += ["", "## Gate", "", f"Result: {'PASS' if gate.get('pass') else 'FAIL'}", ""]
        lines += _kv_table(sorted((gate.get("criteria") or {}).items()), ("criterion", "result"))
        if gate.get("missing"):
            lines += ["", "No evidence for: " + ", ".join(gate["missing"])]
    return "\n".join(lines) + "\n"


TABLE_COLUMNS = (
    "case",
    "state",
    "outcome",
    "runtime_s",
    "tokens_in",
    "tokens_out",
    "tokens_cache_read",
    "attempts",
    "nudges",
    "specialists",
    "direct_messages",
    "unusable_tools",
    "permission_waits",
    "review_loop",
    "copies",
    "unrecorded_results",
    "gate_refusals",
    "identity_unavailable",
    "claude_code",
    "models",
)


def sample_table(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per report with the headline mechanics."""
    rows = []
    for r in reports:
        tok = r.get("tokens") or {}
        models = sorted(
            {str(m["actual"]) for m in (r.get("models") or {}).values() if m.get("actual")}
        )
        rows.append(
            {
                "case": r.get("case") or r.get("run_id"),
                "state": r.get("state"),
                "outcome": r.get("outcome"),
                "runtime_s": (r.get("runtime") or {}).get("seconds"),
                "tokens_in": tok.get("input"),
                "tokens_out": tok.get("output"),
                "tokens_cache_read": tok.get("cache_read"),
                "attempts": len((r.get("execution") or {}).get("attempts") or []),
                "nudges": (r.get("input") or {}).get("driver_nudges"),
                "specialists": (r.get("team") or {}).get("distinct_specialists"),
                "direct_messages": (r.get("messages") or {}).get("specialist_to_specialist"),
                "unusable_tools": (r.get("tools") or {}).get("unusable"),
                "permission_waits": (r.get("input") or {}).get("permission_waits"),
                "review_loop": (
                    f"{(r.get('channels') or {}).get('review_requests')}/"
                    f"{(r.get('channels') or {}).get('review_replies')}"
                ),
                "copies": (r.get("channels") or {}).get("copies"),
                "unrecorded_results": (r.get("channels") or {}).get("unrecorded_results"),
                "gate_refusals": (r.get("tools") or {}).get("gate_refusals"),
                "identity_unavailable": (r.get("gates") or {}).get("identity_unavailable"),
                "claude_code": (r.get("execution") or {}).get("harness_version"),
                "models": ", ".join(models),
            }
        )
    return rows


def render_table(rows: list[dict[str, Any]]) -> str:
    """Markdown table of ``sample_table`` rows."""
    lines = [
        "| " + " | ".join(TABLE_COLUMNS) + " |",
        "| " + " | ".join("---" for _ in TABLE_COLUMNS) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(_cell(row.get(c)) for c in TABLE_COLUMNS) + " |")
    return "\n".join(lines) + "\n"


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
        "termination_reason": None,
        "time_budget": {},
        "execution": {"mode": None, "attempts": [], "resumes": 0, "harness_version": None},
        "runtime": {"seconds": None, "source": None, "attempts_s": None, "idle_s": None},
        "team": {},
        "messages": {},
        "input": {},
        "models": {},
        "hooks": {},
        "tools": {},
        "channels": {},
        "gates": {},
        "tokens": {},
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
    report["termination_reason"] = _soft(
        report, "termination_reason", lambda: _termination_reason(events)
    )
    budget = _soft(report, "time_budget", lambda: _time_budget(events_all))
    if budget is not None:
        report["time_budget"] = budget
    execution = _soft(report, "execution", lambda: _execution(events))
    if execution:
        report["execution"] = execution
        runtime = _soft(report, "runtime", lambda: _runtime(events, execution))
        if runtime:
            report["runtime"] = runtime
    scan = _soft(report, "tokens", lambda: _scan_transcripts(path, events, tables))
    if scan is not None:
        report["tokens"] = scan["tokens"]
    harness_errors = scan["harness_errors"] if scan else {}
    for name, fn in (
        ("tools", lambda: _tools(events, tables, harness_errors)),
        ("team", lambda: _team(events, tables)),
        ("messages", lambda: _messages(events, tables)),
        ("channels", lambda: _channels(events, tables)),
        ("gates", lambda: _gates(events)),
        ("input", lambda: _input(events)),
        ("models", lambda: _models(manifest, tables)),
        ("hooks", lambda: _hooks(path, manifest)),
    ):
        value = _soft(report, name, fn)
        if value is not None:
            report[name] = value
    return report
