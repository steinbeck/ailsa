"""Process gates for runs of the frontier skill: readers, decision writers, dispatcher gate.

Gates enforce process order only (who may run what, and in which order), never chemical
judgement: the agents judge, the tools report honestly. They are active only in runs whose
``run.created`` request names the frontier skill ``ailsa``; plain CLI use, the lean skill and
manual runs behave exactly as before.

Every read fails open. A wrong refusal could stall an unattended run, so an unreadable log or an
unexpected payload yields the "no evidence" default plus one ``warning.raised`` event with the
code ``gate_error``, and never blocks a command. Gate 3 (the coordinator does not compute) is a
process guard, not a security boundary: an agent can overwrite its own ``AILSA_AGENT_ID``, and
the mechanics report shows that after the fact.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NoReturn

from ailsa.record.log import agent_id_from_env, append_event, first_event, read_events

GATE_REFUSED_EXIT = 3

GATE_SOLVER_INPUT = "solver-input"
GATE_FINAL = "final-checks"
GATE_COORDINATOR = "coordinator"
GATE_IDENTITY = "identity"
GATE_COVERAGE = "coverage"

FRONTIER_SKILL = "ailsa"
COORDINATOR_ALIASES = frozenset({"main", "team-lead", "coordinator"})
DA_ROLE = "devils-advocate"
IDENT_REQUEST = "[BEGIN] G-IDENT"

COORDINATOR_DENIED: tuple[tuple[str, str], ...] = (
    ("pick", "1d"),
    ("pick", "2d"),
    ("pick", "hsqc"),
    ("pick", "hmbc"),
    ("lsd", "run"),
    ("lsd", "rank"),
    ("pylsd", "run"),
    ("case", "setup"),
    ("case", "solve"),
    ("case", "rank"),
)
ALT_SOLVER_ENTRIES: tuple[tuple[str, str], ...] = (("pylsd", "run"), ("case", "solve"))

_GATE_ACTOR = {"kind": "tool", "name": "ailsa gate"}
_ALT_MISSING = (
    "in an ailsa team run the solver starts only through `ailsa lsd run`, "
    "after the devil's advocate approved the file"
)
_COORD_MISSING = (
    "the coordinator does not pick peaks, run the solver or rank: "
    "send the task to the specialist"
)


class GateRefused(Exception):
    """A gate refusal raised for library callers (for example finalize_run)."""

    def __init__(self, gate: str, missing: str) -> None:
        super().__init__(f"{gate} refused: {missing}")
        self.gate = gate
        self.missing = missing


def _payload(ev: dict[str, Any]) -> dict[str, Any]:
    p = ev.get("payload")
    return p if isinstance(p, dict) else {}


def _actor(ev: dict[str, Any]) -> dict[str, Any]:
    a = ev.get("actor")
    return a if isinstance(a, dict) else {}


def _strip(agent_type: Any) -> str:
    return str(agent_type or "").removeprefix("ailsa-")


def _write(run_dir: Path | str, type_: str, payload: dict[str, Any]) -> None:
    try:
        append_event(run_dir, type_, payload, actor=dict(_GATE_ACTOR))
    except Exception as exc:
        print(f"ailsa: record write failed: {exc}", file=sys.stderr)


def warn(run_dir: Path | str, code: str, message: str) -> None:
    """Append one ``warning.raised`` event; never raises."""
    _write(run_dir, "warning.raised", {"code": code, "message": message})


def _events(run_dir: Path | str) -> list[dict[str, Any]]:
    try:
        events = read_events(run_dir)["events"]
        return [e for e in events if isinstance(e, dict)]
    except Exception as exc:
        warn(run_dir, "gate_error", f"event log not readable: {type(exc).__name__}")
        return []


def frontier_run(run_dir: Path | str) -> bool:
    """True only if the first ``run.created`` payload names the frontier skill."""
    try:
        ev = first_event(run_dir)
        if not ev or ev.get("type") != "run.created":
            return False
        request = _payload(ev).get("request")
        return isinstance(request, dict) and request.get("skill") == FRONTIER_SKILL
    except Exception:
        return False


def spawn_table(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Spawned ids, their types and the name tables (same rules as the mechanics report)."""
    t: dict[str, Any] = {"spawned": set(), "types": {}, "name_to_agent": {}, "type_to_agent": {}}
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


def _resolve(key: str, t: dict[str, Any]) -> str | None:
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


def _label(key: Any, t: dict[str, Any]) -> str | None:
    """"coordinator", a stripped specialist type, or None for a message endpoint or agent id."""
    k = str(key or "")
    if not k:
        return None
    if k in COORDINATOR_ALIASES and k not in t["spawned"]:
        return "coordinator"
    aid = _resolve(k, t)
    if aid is not None:
        return _strip(t["types"].get(aid)) or None
    return None


def caller_role(run_dir: Path | str, env: Mapping[str, str] | None = None) -> str | None:
    """Role of the calling agent: "coordinator", a specialist type, or None (unattributed)."""
    aid = agent_id_from_env(env)
    if aid is None:
        return None
    return _label(aid, spawn_table(_events(run_dir)))


def _gate_events(
    events: list[dict[str, Any]], gate: str, verdicts: frozenset[str] | None = None
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [
        (ev, _payload(ev))
        for ev in events
        if ev.get("type") == "gate.result"
        and _payload(ev).get("gate") == gate
        and (verdicts is None or _payload(ev).get("verdict") in verdicts)
    ]


IDENTITY_VERDICTS = frozenset({"passed", "flagged", "unavailable"})
COVERAGE_VERDICTS = frozenset({"pass", "fail"})


def _writer_fits(
    ev: dict[str, Any], table: dict[str, Any], roles: frozenset[str]
) -> bool:
    """The writer holds one of the roles, or is unattributed (that write raised its own warning)."""
    aid = _actor(ev).get("agent_id")
    if not aid:
        return True
    return _label(aid, table) in roles


def approval_for(run_dir: Path | str, sha256: str) -> dict[str, Any] | None:
    """The latest approval of this exact file content.

    Only ``approved`` decisions count. The gate's own ``passed`` and every ``refused`` decision
    for the same hash leave the approval in force; an edited file has another hash and so needs
    a new approval.
    """
    latest: dict[str, Any] | None = None
    for _ev, p in _gate_events(_events(run_dir), GATE_SOLVER_INPUT, frozenset({"approved"})):
        if p.get("lsd_sha256") == sha256:
            latest = p
    return latest


def canonical_smiles(smiles: str) -> str:
    """RDKit canonical SMILES; the stripped input when RDKit cannot read it."""
    text = str(smiles).strip()
    try:
        from rdkit import Chem, RDLogger

        RDLogger.DisableLog("rdApp.*")  # type: ignore[attr-defined]
        return str(Chem.CanonSmiles(text))  # type: ignore[no-untyped-call]
    except Exception:
        return text


_IDENTITY_WRITERS = {
    "passed": frozenset({DA_ROLE}),
    "flagged": frozenset({DA_ROLE}),
    "unavailable": frozenset({"coordinator"}),
}


def identity_verdict_for(run_dir: Path | str, smiles: str) -> dict[str, Any] | None:
    """Latest identity review of this structure (canonical SMILES), with the writer's role.

    Counts ``passed`` and ``flagged`` written by the devil's advocate and ``unavailable`` written
    by the coordinator (an unattributed writer also counts). A ``refused`` attempt, or a verdict
    written by the wrong role, is never a review.
    """
    events = _events(run_dir)
    table = spawn_table(events)
    want = canonical_smiles(smiles)
    found: dict[str, Any] | None = None
    for ev, p in _gate_events(events, GATE_IDENTITY, IDENTITY_VERDICTS):
        if canonical_smiles(str(p.get("smiles", ""))) != want:
            continue
        if not _writer_fits(ev, table, _IDENTITY_WRITERS[str(p.get("verdict"))]):
            continue
        found = {**p, "actor_role": _label(_actor(ev).get("agent_id"), table)}
    return found


def unavailable_evidence(run_dir: Path | str, smiles: str | None = None) -> tuple[bool, str]:
    """Evidence that the identity review could not happen because the devil's advocate is silent.

    A reply is a devil's-advocate message to the coordinator that is not a ``[COPY]`` of a review
    result. A verdict is a ``passed`` or ``flagged`` identity decision by the devil's advocate,
    for the structure ``smiles`` when it is given.
    """
    events = _events(run_dir)
    table = spawn_table(events)
    want = canonical_smiles(smiles) if smiles is not None else None
    requests: list[int] = []
    replies: list[int] = []
    verdicts: list[int] = []
    for i, ev in enumerate(events):
        p = _payload(ev)
        if ev.get("type") == "agent.message":
            sender = _label(p.get("from"), table)
            text = str(p.get("text", ""))
            if (
                sender == "coordinator"
                and _label(p.get("to"), table) == DA_ROLE
                and IDENT_REQUEST in text
            ):
                requests.append(i)
            elif (
                sender == DA_ROLE
                and _label(p.get("to"), table) == "coordinator"
                and not text.lstrip().startswith("[COPY]")
            ):
                replies.append(i)
        elif (
            ev.get("type") == "gate.result"
            and p.get("gate") == GATE_IDENTITY
            and p.get("verdict") in ("passed", "flagged")
            and _label(_actor(ev).get("agent_id"), table) == DA_ROLE
            and (want is None or canonical_smiles(str(p.get("smiles", ""))) == want)
        ):
            verdicts.append(i)
    if not requests:
        return False, "no G-IDENT request to the devil's advocate on record"
    last = requests[-1]
    if not any(r > last for r in replies):
        return True, "the G-IDENT request to the devil's advocate has no reply after it"
    if len(requests) >= 2:
        first = requests[-2]
        answered_first = any(first < r < last for r in replies)
        if answered_first and not any(v > first for v in verdicts):
            return True, (
                "the devil's advocate answered two G-IDENT requests without recording "
                "an identity verdict"
            )
    return False, "the devil's advocate replied after the G-IDENT request"


def coverage_required(run_dir: Path | str) -> bool:
    """A multiplicity-ambiguous message or a coverage note is on record."""
    for ev in _events(run_dir):
        text = str(_payload(ev).get("text", ""))
        if ev.get("type") == "agent.message" and "[MULTIPLICITY-AMBIGUOUS]" in text:
            return True
        if ev.get("type") == "note.added" and text.startswith("Multiplicity coverage:"):
            return True
    return False


def latest_coverage(run_dir: Path | str) -> dict[str, Any] | None:
    """Latest coverage ``pass``/``fail`` written by the coordinator (or unattributed).

    A ``refused`` attempt never hides an earlier verdict.
    """
    events = _events(run_dir)
    table = spawn_table(events)
    found: dict[str, Any] | None = None
    for ev, p in _gate_events(events, GATE_COVERAGE, COVERAGE_VERDICTS):
        if _writer_fits(ev, table, frozenset({"coordinator"})):
            found = p
    return found


def record_decision(run_dir: Path | str, gate: str, verdict: str, **payload: Any) -> None:
    """Append one ``gate.result``; a write error is reported on stderr and never raised."""
    _write(run_dir, "gate.result", {"gate": gate, "verdict": verdict, **payload})


def record_refusal(run_dir: Path | str, gate: str, missing: str, **payload: Any) -> None:
    record_decision(run_dir, gate, "refused", missing=missing, **payload)


def refuse(run_dir: Path | str, gate: str, missing: str, **payload: Any) -> NoReturn:
    """Record the refusal, name what is missing on stderr, exit with code 3."""
    import click

    record_refusal(run_dir, gate, missing, **payload)
    click.echo(f"ailsa: {gate} refused: {missing}", err=True)
    raise SystemExit(GATE_REFUSED_EXIT)


def dispatcher_gate(
    run_dir: Path | str, argv: list[str], env: Mapping[str, str] | None = None
) -> None:
    """Refuse alternate solver entries and coordinator computation in frontier runs."""
    try:
        if not frontier_run(run_dir):
            return
        words = tuple([a for a in argv if not a.startswith("-")][:2])
        if words in ALT_SOLVER_ENTRIES:
            refuse(run_dir, GATE_SOLVER_INPUT, _ALT_MISSING, command=" ".join(words))
        if words in COORDINATOR_DENIED:
            read_events(run_dir)  # strict read: a broken log fails open below
            if caller_role(run_dir, env) == "coordinator":
                refuse(run_dir, GATE_COORDINATOR, _COORD_MISSING, command=" ".join(words))
    except SystemExit:
        raise
    except Exception as exc:
        warn(run_dir, "gate_error", f"dispatcher gate skipped: {type(exc).__name__}")
