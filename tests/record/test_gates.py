"""Gate readers and writers: synthetic records only, every read fails open."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from ailsa.record import gates
from ailsa.record.log import append_event, read_events

HOOK = {"kind": "hook", "name": "claude-code"}
TOOL = {"kind": "tool", "name": "ailsa"}
DA_ID = "adevils-advocate-0004"
LSD_ID = "alsd-engineer-0002"
HASH_A = "a" * 64
HASH_B = "b" * 64


def add(run: Path, type_: str, payload: dict[str, Any], actor: dict[str, Any] = HOOK) -> None:
    append_event(run, type_, payload, actor=actor, host="testhost")


def created(run: Path, skill: str | None = "ailsa") -> None:
    request: dict[str, Any] = {} if skill is None else {"skill": skill}
    add(
        run,
        "run.created",
        {
            "dataset": {"label": "example"},
            "class": "case",
            "request": request,
            "prior_runs": [],
            "writer_host": "testhost",
        },
        TOOL,
    )


def team(run: Path) -> None:
    add(run, "agent.spawned", {"agent_id": DA_ID, "agent_type": "ailsa-devils-advocate"})
    add(run, "agent.spawned", {"agent_id": LSD_ID, "agent_type": "ailsa-lsd-engineer"})
    add(
        run,
        "agent.message",
        {"from": "main", "to": "devil", "kind": "task", "text": "t", "name": "devil",
         "agent_id": DA_ID},
    )


def msg(run: Path, sender: str, to: str, text: str = "t") -> None:
    add(run, "agent.message", {"from": sender, "to": to, "kind": "message", "text": text})


def decide(run: Path, gate: str, verdict: str, agent: str | None = None, **extra: Any) -> None:
    actor: dict[str, Any] = {"kind": "tool", "name": "ailsa gate"}
    if agent:
        actor["agent_id"] = agent
    add(run, "gate.result", {"gate": gate, "verdict": verdict, **extra}, actor)


@pytest.fixture
def run(new_run: tuple[str, Path]) -> Path:
    _, run_dir = new_run
    created(run_dir)
    team(run_dir)
    return run_dir


def test_frontier_run(new_run: tuple[str, Path]) -> None:
    _, run_dir = new_run
    assert gates.frontier_run(run_dir) is False  # no run.created
    created(run_dir, "ailsa")
    assert gates.frontier_run(run_dir) is True


def test_frontier_run_other_skills(tmp_path: Path) -> None:
    from ailsa.record.workspace import create_run_dir

    for label, skill in (("lite", "ailsa-lite"), ("none", None)):
        _, run_dir = create_run_dir(tmp_path / label, "x")
        created(run_dir, skill)
        assert gates.frontier_run(run_dir) is False


def test_caller_role(run: Path) -> None:
    assert gates.caller_role(run, {"AILSA_AGENT_ID": "main"}) == "coordinator"
    assert gates.caller_role(run, {"AILSA_AGENT_ID": DA_ID}) == "devils-advocate"
    assert gates.caller_role(run, {"AILSA_AGENT_ID": LSD_ID}) == "lsd-engineer"
    assert gates.caller_role(run, {"AILSA_AGENT_ID": "stranger-9"}) is None
    assert gates.caller_role(run, {}) is None


def test_approval_for(run: Path) -> None:
    decide(run, gates.GATE_SOLVER_INPUT, "approved", DA_ID, lsd_sha256=HASH_A)
    found = gates.approval_for(run, HASH_A)
    assert found is not None and found["lsd_sha256"] == HASH_A
    assert gates.approval_for(run, HASH_B) is None
    assert gates.approval_for(run, HASH_A) is not None


def test_approval_survives_passed(run: Path) -> None:
    decide(run, gates.GATE_SOLVER_INPUT, "approved", DA_ID, lsd_sha256=HASH_A)
    decide(run, gates.GATE_SOLVER_INPUT, "passed", None, lsd_sha256=HASH_A)
    found = gates.approval_for(run, HASH_A)
    assert found is not None and found["verdict"] == "approved"


def test_approval_survives_refused(run: Path) -> None:
    decide(run, gates.GATE_SOLVER_INPUT, "approved", DA_ID, lsd_sha256=HASH_A)
    decide(run, gates.GATE_SOLVER_INPUT, "refused", None, lsd_sha256=HASH_A)
    assert gates.approval_for(run, HASH_A) is not None
    assert gates.approval_for(run, HASH_B) is None


def test_canonical_smiles() -> None:
    assert gates.canonical_smiles("OCC") == gates.canonical_smiles("CCO")
    assert gates.canonical_smiles("  not a smiles ") == "not a smiles"


def test_identity_verdict_for(run: Path) -> None:
    decide(run, gates.GATE_IDENTITY, "flagged", DA_ID, smiles="CCO")
    decide(run, gates.GATE_IDENTITY, "passed", DA_ID, smiles="CCN")
    got = gates.identity_verdict_for(run, "OCC")
    assert got is not None and got["verdict"] == "flagged"
    assert got["actor_role"] == "devils-advocate"
    decide(run, gates.GATE_IDENTITY, "passed", None, smiles="OCC")
    latest = gates.identity_verdict_for(run, "CCO")
    assert latest is not None and latest["verdict"] == "passed"
    assert gates.identity_verdict_for(run, "CCCC") is None


def test_identity_refused_not_counted(run: Path) -> None:
    decide(run, gates.GATE_IDENTITY, "refused", "main", smiles="CCO", missing="x")
    assert gates.identity_verdict_for(run, "CCO") is None


def test_identity_refused_after_passed_keeps_passed(run: Path) -> None:
    decide(run, gates.GATE_IDENTITY, "passed", DA_ID, smiles="CCO")
    decide(run, gates.GATE_IDENTITY, "refused", "main", smiles="CCO", missing="x")
    got = gates.identity_verdict_for(run, "CCO")
    assert got is not None and got["verdict"] == "passed"


def test_identity_wrong_writer_role_not_counted(run: Path) -> None:
    decide(run, gates.GATE_IDENTITY, "passed", LSD_ID, smiles="CCO")
    assert gates.identity_verdict_for(run, "CCO") is None
    decide(run, gates.GATE_IDENTITY, "unavailable", DA_ID, smiles="CCN")
    assert gates.identity_verdict_for(run, "CCN") is None


def test_unavailable_reply_to_other_agent_is_no_reply(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, LSD_ID, "question about the file")
    flag, _ = gates.unavailable_evidence(run)
    assert flag is True


def test_unavailable_copy_is_no_reply(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "  [COPY] [G-IDENT-PASSED] fine")
    flag, _ = gates.unavailable_evidence(run)
    assert flag is True


def test_unavailable_real_reply_counts(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "[G-IDENT-PASSED] fine")
    flag, _ = gates.unavailable_evidence(run)
    assert flag is False


def test_unavailable_verdict_for_other_structure_ignored(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "reply one")
    decide(run, gates.GATE_IDENTITY, "passed", DA_ID, smiles="CCN")
    msg(run, "main", "devil", "[BEGIN] G-IDENT again")
    msg(run, DA_ID, "main", "reply two")
    flag, _ = gates.unavailable_evidence(run, "CCO")
    assert flag is True
    flag, _ = gates.unavailable_evidence(run, "NCC")
    assert flag is False


def test_unavailable_no_request(run: Path) -> None:
    flag, why = gates.unavailable_evidence(run)
    assert flag is False
    assert why == "no G-IDENT request to the devil's advocate on record"


def test_unavailable_request_unanswered(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    flag, _ = gates.unavailable_evidence(run)
    assert flag is True


def test_unavailable_answered(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "done")
    flag, why = gates.unavailable_evidence(run)
    assert flag is False
    assert "devil's advocate" in why


def test_unavailable_newer_request_unanswered(run: Path) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "done")
    msg(run, "main", "devil", "[BEGIN] G-IDENT again")
    flag, _ = gates.unavailable_evidence(run)
    assert flag is True


def _two_requests_two_replies(run: Path, record_between: bool) -> None:
    msg(run, "main", "devil", "[BEGIN] G-IDENT check")
    msg(run, DA_ID, "main", "reply one")
    if record_between:
        decide(run, gates.GATE_IDENTITY, "passed", DA_ID, smiles="CCO")
    msg(run, "main", "devil", "[BEGIN] G-IDENT name the command")
    msg(run, DA_ID, "main", "reply two")


def test_unavailable_two_replies_without_record(run: Path) -> None:
    _two_requests_two_replies(run, record_between=False)
    flag, why = gates.unavailable_evidence(run)
    assert flag is True
    assert "without recording" in why


def test_unavailable_two_replies_with_record(run: Path) -> None:
    _two_requests_two_replies(run, record_between=True)
    flag, _ = gates.unavailable_evidence(run)
    assert flag is False


def test_coverage_required_and_latest(run: Path) -> None:
    assert gates.coverage_required(run) is False
    assert gates.latest_coverage(run) is None
    msg(run, "main", "devil", "something [MULTIPLICITY-AMBIGUOUS] here")
    assert gates.coverage_required(run) is True
    decide(run, gates.GATE_COVERAGE, "fail", None, searched=1)
    decide(run, gates.GATE_COVERAGE, "pass", None, searched=2)
    latest = gates.latest_coverage(run)
    assert latest is not None and latest["verdict"] == "pass"


def test_coverage_refused_after_pass_keeps_pass(run: Path) -> None:
    decide(run, gates.GATE_COVERAGE, "pass", "main", searched=2)
    decide(run, gates.GATE_COVERAGE, "refused", "main", missing="x")
    latest = gates.latest_coverage(run)
    assert latest is not None and latest["verdict"] == "pass"


def test_coverage_specialist_pass_not_counted(run: Path) -> None:
    decide(run, gates.GATE_COVERAGE, "pass", LSD_ID, searched=2)
    assert gates.latest_coverage(run) is None


def test_coverage_required_by_note(run: Path) -> None:
    add(run, "note.added", {"text": "Multiplicity coverage: 2 of 3", "sender": "main"})
    assert gates.coverage_required(run) is True


def test_record_decision_and_refuse(run: Path, capsys: pytest.CaptureFixture[str]) -> None:
    gates.record_decision(run, "demo", "approved", note="x")
    ev = [e for e in read_events(run)["events"] if e["type"] == "gate.result"][-1]
    assert ev["actor"]["kind"] == "tool"
    assert ev["payload"] == {"gate": "demo", "verdict": "approved", "note": "x"}
    with pytest.raises(SystemExit) as exc:
        gates.refuse(run, "demo", "the thing is missing", lsd_sha256=HASH_A)
    assert exc.value.code == gates.GATE_REFUSED_EXIT == 3
    assert "demo refused: the thing is missing" in capsys.readouterr().err
    ev = [e for e in read_events(run)["events"] if e["type"] == "gate.result"][-1]
    assert ev["payload"]["verdict"] == "refused"
    assert ev["payload"]["missing"] == "the thing is missing"


def test_gate_refused_exception() -> None:
    exc = gates.GateRefused("final-checks", "identity check")
    assert exc.gate == "final-checks" and exc.missing == "identity check"


def test_reader_fails_open_on_broken_log(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(_run_dir: Any) -> Any:
        raise OSError("unreadable")

    monkeypatch.setattr(gates, "read_events", boom)
    assert gates.approval_for(run, HASH_A) is None
    assert gates.identity_verdict_for(run, "CCO") is None
    assert gates.coverage_required(run) is False
    assert gates.caller_role(run, {"AILSA_AGENT_ID": DA_ID}) is None
    flag, _ = gates.unavailable_evidence(run)
    assert flag is False


def test_dispatcher_fails_open_with_one_warning(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AILSA_AGENT_ID", "main")

    def boom(_run_dir: Any) -> Any:
        raise OSError("unreadable")

    monkeypatch.setattr(gates, "read_events", boom)
    gates.dispatcher_gate(run, ["lsd", "rank", "x"])
    monkeypatch.undo()
    warnings = [
        e for e in read_events(run)["events"]
        if e["type"] == "warning.raised" and e["payload"]["code"] == "gate_error"
    ]
    assert len(warnings) == 1
