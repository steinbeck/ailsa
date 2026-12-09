"""Mechanics report: derived from invented team-shaped records and transcripts only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailsa.record.log import RecordWriteRefused, append_event
from ailsa.record.mechanics import (
    COORDINATOR_ALIASES,
    DRIVER_NUDGE_PREFIX,
    GATE_MAX_NUDGES,
    GATE_MAX_RESUMES,
    USABILITY_RULES,
    mechanics,
    render_markdown,
    render_table,
    sample_table,
    team_gate,
)

from ._fixture_record import HOOK, TOOL, build_fixture_record

IDS = {
    "ailsa-nmr-chemist": "anmr-chemist-0001",
    "ailsa-lsd-engineer": "alsd-engineer-0002",
    "ailsa-solution-analyst": "asolution-analyst-0003",
    "ailsa-devils-advocate": "adevils-advocate-0004",
}
NAMES = {
    "nmr": "ailsa-nmr-chemist",
    "lsd": "ailsa-lsd-engineer",
    "analyst": "ailsa-solution-analyst",
    "devil": "ailsa-devils-advocate",
}


def add(
    run: Path, type_: str, payload: dict[str, Any], actor: dict[str, Any] = HOOK, **kw: Any
) -> None:
    append_event(run, type_, payload, actor=actor, host="testhost", **kw)


def msg(run: Path, sender: str, to: str, kind: str = "message", **extra: Any) -> None:
    add(run, "agent.message", {"from": sender, "to": to, "kind": kind, "text": "t", **extra})


def team_record(tmp_path: Path, name: str = "team") -> Path:
    run = build_fixture_record(tmp_path / name)
    counts = [6, 6, 5, 5]
    for (atype, aid), n in zip(IDS.items(), counts, strict=True):
        for _ in range(n):
            add(run, "agent.spawned", {"agent_id": aid, "agent_type": atype})
    for short, atype in NAMES.items():
        msg(run, "main", short, "task", name=short, agent_id=IDS[atype])
    a = IDS
    for _ in range(3):
        msg(run, a["ailsa-nmr-chemist"], "lsd")
    for _ in range(2):
        msg(run, a["ailsa-lsd-engineer"], "ailsa-solution-analyst")
    for _ in range(2):
        msg(run, a["ailsa-solution-analyst"], "devils-advocate")
    for _ in range(2):
        msg(run, a["ailsa-devils-advocate"], "nmr-chemist", "handback")
    for _ in range(2):
        msg(run, a["ailsa-nmr-chemist"], "team-lead", "handback")
    msg(run, a["ailsa-lsd-engineer"], "main", "handback")
    msg(run, a["ailsa-solution-analyst"], "coordinator", "handback")
    msg(run, a["ailsa-nmr-chemist"], "ghost-writer")
    return run


def finish(
    run: Path, actor: dict[str, Any] | None = None, reason: str = "declared", utc: str | None = None
) -> None:
    add(run, "run.finished", {"state": "result_declared", "reason": reason}, actor or TOOL, utc=utc)


def test_direct_messages(tmp_path: Path) -> None:
    rep = mechanics(team_record(tmp_path))
    m = rep["messages"]
    assert m["specialist_to_specialist"] == 9
    assert m["coordinator_to_specialist"] == 4
    assert m["specialist_to_coordinator"] == 4
    assert m["unresolved"] == 1
    assert m["matrix"]["nmr-chemist -> lsd-engineer"] == 3
    assert m["matrix"]["lsd-engineer -> solution-analyst"] == 2
    assert m["matrix"]["coordinator -> nmr-chemist"] == 1
    assert rep["team"]["distinct_specialists"] == 4
    assert rep["team"]["spawn_events"] == 22
    assert rep["team"]["named_spawns"] == 4
    assert rep["team"]["formed"] is True
    assert {"main", "team-lead", "coordinator"} == set(COORDINATOR_ALIASES)
    assert rep["errors"] == {}


def test_hub_and_spoke_has_no_direct_messages(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "hub")
    aid = IDS["ailsa-nmr-chemist"]
    add(run, "agent.spawned", {"agent_id": aid, "agent_type": "ailsa-nmr-chemist"})
    msg(run, "main", "nmr-chemist", "task", name="nmr", agent_id=aid)
    msg(run, aid, "main", "handback")
    rep = mechanics(run)
    assert rep["messages"]["specialist_to_specialist"] == 0
    assert rep["team"]["formed"] is False


def test_spawn_ids_are_not_specialists_and_spawns_alone_form_no_team(tmp_path: Path) -> None:
    """Hub-and-spoke gives every Agent call a new id: three nmr-chemist calls are one
    specialist type, and one-at-a-time spawns of two types are not a team."""
    run = build_fixture_record(tmp_path / "spokes")
    for i in range(3):
        add(run, "agent.spawned", {"agent_id": f"anmr-{i}", "agent_type": "ailsa-nmr-chemist"})
    add(run, "agent.spawned", {"agent_id": "alsd-9", "agent_type": "ailsa-lsd-engineer"})
    team = mechanics(run)["team"]
    assert team["distinct_specialists"] == 2
    assert team["specialists"] == ["lsd-engineer", "nmr-chemist"]
    assert team["formed"] is False
    msg(run, "anmr-0", "alsd-9")  # one direct specialist-to-specialist message
    assert mechanics(run)["team"]["formed"] is True
    named = build_fixture_record(tmp_path / "named")
    for aid, atype, name in (
        ("anmr-1", "ailsa-nmr-chemist", "nmr"),
        ("alsd-1", "ailsa-lsd-engineer", "lsd"),
    ):
        add(named, "agent.spawned", {"agent_id": aid, "agent_type": atype})
        msg(named, "main", name, "task", name=name, agent_id=aid)
    assert mechanics(named)["team"]["formed"] is True  # named teammates of two types


def test_input_classification(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "inp")
    add(
        run,
        "prompt.submitted",
        {"text": f"{DRIVER_NUDGE_PREFIX} continue", "chars": 20, "auto": False},
    )
    add(run, "prompt.submitted", {"text": "hello", "chars": 5, "auto": False})
    add(run, "prompt.submitted", {"text": "<task-notification>", "chars": 19, "auto": True})
    for nt in ("permission_prompt", "permission_request", "idle_prompt", "agent_needs_input"):
        add(run, "human.waiting", {"notification_type": nt, "message": "m"})
    finish(run)
    add(
        run,
        "prompt.submitted",
        {"text": "late", "chars": 4, "auto": False},
        allow_after_finish=True,
    )
    add(
        run,
        "human.waiting",
        {"notification_type": "permission_prompt", "message": "m"},
        allow_after_finish=True,
    )
    inp = mechanics(run)["input"]
    assert inp["driver_nudges"] == 1
    assert inp["human_messages"] == 1
    assert inp["permission_waits"] == 2
    assert inp["idle_waits"] == 1
    assert inp["other_waits"] == 1


def test_launcher_resume_nudge_is_not_a_human_message(tmp_path: Path) -> None:
    from ailsa.record.launcher import RESUME_NUDGE

    run = build_fixture_record(tmp_path / "resume")
    add(run, "prompt.submitted", {"text": RESUME_NUDGE, "chars": len(RESUME_NUDGE), "auto": False})
    inp = mechanics(run)["input"]
    assert inp["human_messages"] == 0
    assert inp["launcher_resumes"] == 1
    assert inp["driver_nudges"] == 0


def _attempt(run: Path, n: int, argv: list[str], reason: str, elapsed: float) -> None:
    add(
        run,
        "run.attempt.started",
        {
            "attempt": n,
            "harness": "claude-code",
            "time_limit_s": 3600,
            "argv": argv,
            "harness_bin": "claude",
            "harness_version": "2.1.0",
        },
        TOOL,
    )
    add(
        run,
        "run.attempt.ended",
        {"attempt": n, "exit_code": 0, "reason": reason, "elapsed_s": elapsed},
        TOOL,
    )


def test_runtime_attempts(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "rt")
    _attempt(run, 1, ["claude", "-p", "go"], "interrupted", 100)
    _attempt(run, 2, ["claude", "-p", "--resume"], "exited", 200)
    finish(
        run,
        {"kind": "launcher", "name": "ailsa run start"},
        "launcher ended",
        "2026-01-01T11:00:00.000Z",
    )
    rep = mechanics(run)
    ex = rep["execution"]
    assert ex["mode"] == "headless"
    assert ex["resumes"] == 1
    assert [a["attempt"] for a in ex["attempts"]] == [1, 2]
    assert ex["attempts"][0]["reason"] == "interrupted"
    assert ex["harness_version"] == "2.1.0"
    assert rep["runtime"] == {
        "seconds": 3600.0,
        "source": "run_events",
        "attempts_s": 300.0,
        "idle_s": 3300.0,
    }
    assert rep["closed"] is True and rep["closed_by"] == "launcher"


def test_interactive_mode_and_agent_close(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "ia")
    _attempt(run, 1, ["claude", "go"], "exited", 50)
    finish(run, {"kind": "tool", "name": "ailsa run close"})
    rep = mechanics(run)
    assert rep["execution"]["mode"] == "interactive"
    assert rep["closed_by"] == "agent"


def test_slash_run(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "sl")
    rep = mechanics(run)
    assert rep["execution"]["mode"] == "slash"
    assert rep["execution"]["attempts"] == []
    assert rep["runtime"]["source"] == "first_last_event"
    assert rep["closed"] is False
    finish(run)
    rep = mechanics(run)
    assert rep["runtime"]["source"] == "run_events"
    assert rep["closed"] is True


def test_declaration_fields_and_no_structure(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "decl")
    finish(run)
    rep = mechanics(run)
    assert rep["outcome"] == "proposal"
    assert rep["final_valid"] is True and rep["final_stale"] is False
    assert rep["confidence"] == "medium"
    assert rep["state"] == "result_declared"
    text = json.dumps(rep)
    assert "CCO" not in text and "CC(C)O" not in text
    assert "smiles" not in text.lower()


def test_models(tmp_path: Path) -> None:
    run = team_record(tmp_path, "mod")
    add(
        run,
        "agent.model_reported",
        {"agent": "main", "requested": "m-req", "actual": "m-act", "source": "transcript"},
    )
    add(
        run,
        "agent.model_reported",
        {
            "agent": IDS["ailsa-nmr-chemist"],
            "requested": "m-req",
            "actual": "m-sub",
            "source": "transcript",
        },
    )
    rep = mechanics(run)
    assert rep["models"]["main"]["actual"] == "m-act"
    assert rep["models"]["nmr-chemist"] == {
        "requested": "m-req",
        "actual": "m-sub",
        "source": "transcript",
        "all_actual": ["m-sub"],
    }


def test_damaged_log_yields_errors(tmp_path: Path) -> None:
    run = tmp_path / "bad"
    run.mkdir()
    (run / "events.jsonl").write_text("not json at all\n{broken\n", encoding="utf-8")
    rep = mechanics(run)
    assert rep["errors"]
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "events.jsonl").write_text("", encoding="utf-8")
    assert mechanics(empty)["errors"]


def test_gate_constants() -> None:
    assert GATE_MAX_NUDGES == 0 and GATE_MAX_RESUMES == 0


# ------------------------------------------------------------------ tools and tokens


def _tool(run: Path, argv: list[str], code: int, out: int, agent: str | None = None) -> None:
    actor = {"kind": "tool", "name": "ailsa " + " ".join(argv[:2]), "agent_id": agent}
    add(
        run,
        "tool.invoked",
        {"argv": argv, "exit_code": code, "duration_s": 0.1, "stdout_bytes": out},
        actor,
    )


def _solver(run: Path, outcome: str, agent: str | None = None) -> None:
    add(
        run,
        "solver.finished",
        {
            "iteration": "x",
            "outcome": outcome,
            "count": 0,
            "elapsed_s": 1,
            "host": "h",
            "provenance": {},
        },
        {**TOOL, "agent_id": agent} if agent else TOOL,
    )


def _transcript(run: Path, rel: str, lines: list[dict[str, Any]]) -> None:
    target = run / "transcript" / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")


def _assistant(mid: str | None, agent: str | None = None) -> dict[str, Any]:
    usage = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_creation_input_tokens": 1,
        "cache_read_input_tokens": 100,
    }
    line: dict[str, Any] = {"type": "assistant", "message": {"usage": usage, "model": "m"}}
    if mid:
        line["message"]["id"] = mid
    if agent:
        line["agentId"] = agent
    return line


def test_tool_usability(tmp_path: Path) -> None:
    run = team_record(tmp_path, "tu")
    aid = IDS["ailsa-nmr-chemist"]
    _tool(run, ["read", "x"], 2, 5, aid)
    _tool(run, ["pick", "x"], 0, 0, aid)
    _tool(run, ["status"], 0, 0, aid)
    _tool(run, ["lsd", "run"], 0, 10, aid)
    for outcome in ("error", "timeout", "blocked", "not_run", "no_solution", "limit_reached"):
        _solver(run, outcome)
    add(run, "warning.raised", {"code": "some_code", "message": "m"}, TOOL)
    _transcript(
        run,
        "subagents/agent-" + aid + ".jsonl",
        [{"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True}]}}],
    )
    tools = mechanics(run)["tools"]
    assert tools["unusable_by_reason"] == {
        "exit_code": 1,
        "empty_output": 1,
        "solver_error": 1,
        "solver_timeout": 1,
        "solver_blocked": 1,
        "solver_not_run": 1,
    }
    assert tools["negative"] == 2
    assert tools["usable"] == 3  # status, lsd run and the fixture's solver run with solutions
    assert tools["solver_only"] == 7  # solver runs without a recorded call of their agent
    assert tools["harness_errors"] == 1  # reported, not counted as an unusable tool output
    assert tools["harness_errors_by_agent"] == {"nmr-chemist": 1}
    assert tools["warnings_by_code"] == {"some_code": 1}
    assert tools["by_agent"]["nmr-chemist"]["tool"] == 4
    assert tools["by_agent"]["nmr-chemist"]["unusable"] == 2
    assert tools["attribution"] == "recorded"
    assert all(rule in dict(USABILITY_RULES) for rule in ("exit_code", "harness_errors"))


def test_each_tool_call_counts_once(tmp_path: Path) -> None:
    """A solver outcome belongs to the lsd call that ran it; harness errors stay apart."""
    run = build_fixture_record(tmp_path / "once")  # holds one solver run without a call
    aid = IDS["ailsa-lsd-engineer"]
    add(run, "agent.spawned", {"agent_id": aid, "agent_type": "ailsa-lsd-engineer"})
    for outcome, code in (("error", 1), ("timeout", 0), ("no_solution", 0), ("solutions", 0)):
        _solver(run, outcome, aid)
        _tool(run, ["lsd", "run", "x.lsd"], code, 10, aid)
    _transcript(
        run,
        "subagents/agent-" + aid + ".jsonl",
        [
            {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True}]}}
            for _ in range(2)
        ],
    )
    tools = mechanics(run)["tools"]
    assert tools["invoked"] == 4
    assert tools["unusable_by_reason"] == {"exit_code": 1, "solver_timeout": 1}
    assert tools["negative"] == 1
    assert tools["usable"] == 2  # the call with solutions and the fixture's lone solver run
    assert tools["solver_only"] == 1
    units = tools["usable"] + tools["negative"] + tools["unusable"]
    assert units == tools["invoked"] + tools["solver_only"]
    assert tools["harness_errors"] == 2
    assert tools["by_agent"]["lsd-engineer"] == {"shell": 0, "tool": 4, "unusable": 2}


def test_attribution_is_labelled(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "attr")
    aid = IDS["ailsa-lsd-engineer"]
    add(run, "agent.spawned", {"agent_id": aid, "agent_type": "ailsa-lsd-engineer"})
    shell_actor = {"kind": "hook", "name": "claude-code", "agent_id": aid}
    _tool(run, ["lsd", "run"], 0, 3)
    add(
        run,
        "tool.shell",
        {"command": "ailsa lsd run x.lsd", "response_bytes": 1, "response_sha256": "0"},
        shell_actor,
    )
    for _ in range(5):
        add(run, "note.added", {"text": "n", "sender": "x"}, TOOL)
    _tool(run, ["detect", "all"], 0, 3)
    tools = mechanics(run)["tools"]
    assert tools["inferred_count"] == 1
    assert tools["unattributed_count"] == 1
    assert tools["recorded_count"] == 0
    assert tools["attribution"] == "mixed"
    assert tools["by_agent"]["lsd-engineer"]["tool"] == 1
    assert tools["by_agent"]["lsd-engineer"]["shell"] == 1


def test_self_asserted_agent_id_is_flagged(tmp_path: Path) -> None:
    """A shell command that sets AILSA_AGENT_ID itself makes the recorded ids untrustworthy."""
    run = build_fixture_record(tmp_path / "self")
    aid = IDS["ailsa-lsd-engineer"]
    add(run, "agent.spawned", {"agent_id": aid, "agent_type": "ailsa-lsd-engineer"})
    shell_actor = {"kind": "hook", "name": "claude-code", "agent_id": aid}
    add(
        run,
        "tool.shell",
        {
            "command": "export AILSA_AGENT_ID=main\nailsa lsd run x.lsd",
            "response_bytes": 1,
            "response_sha256": "0",
        },
        shell_actor,
    )
    _tool(run, ["lsd", "run"], 0, 3, "main")
    tools = mechanics(run)["tools"]
    assert tools["agent_id_overrides"] == 1
    assert tools["attribution"] == "self_asserted"
    clean = build_fixture_record(tmp_path / "clean")
    _tool(clean, ["lsd", "run"], 0, 3, "main")
    tools = mechanics(clean)["tools"]
    assert tools["agent_id_overrides"] == 0 and tools["attribution"] == "recorded"


def test_tokens_dedup(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "tok")
    lines = [
        _assistant("m1"),
        _assistant("m1"),
        _assistant("m2"),
        _assistant("m2"),
        _assistant("m3"),
    ]
    _transcript(run, "session.jsonl", lines)
    tok = mechanics(run)["tokens"]
    assert tok["messages"] == 3
    assert tok["input"] == 30 and tok["output"] == 15
    assert tok["cache_creation"] == 3 and tok["cache_read"] == 300
    assert tok["total"] == 3 * 116
    assert tok["per_agent"]["main"]["total"] == 3 * 116
    assert tok["incomplete"] is False


def test_tokens_per_agent_and_incomplete(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "tok2")
    a1, a2 = IDS["ailsa-nmr-chemist"], IDS["ailsa-lsd-engineer"]
    add(run, "agent.spawned", {"agent_id": a1, "agent_type": "ailsa-nmr-chemist"})
    add(run, "agent.spawned", {"agent_id": a2, "agent_type": "ailsa-lsd-engineer"})
    _transcript(run, "session.jsonl", [_assistant("m1"), _assistant("m2", a2), _assistant(None)])
    _transcript(run, "subagents/agent-" + a1 + ".jsonl", [_assistant("m3"), _assistant("m3")])
    tok = mechanics(run)["tokens"]
    assert tok["per_agent"]["nmr-chemist"]["total"] == 116
    assert tok["per_agent"]["lsd-engineer"]["total"] == 116
    assert tok["per_agent"]["main"]["total"] == 2 * 116
    assert tok["lines_without_id"] == 1
    assert tok["incomplete"] is False
    add(run, "warning.raised", {"code": "transcript_size_cap", "message": "m"}, TOOL)
    tok = mechanics(run)["tokens"]
    assert tok["incomplete"] is True
    assert any("transcript_size_cap" in r for r in tok["incomplete_reasons"])


def test_tokens_incomplete_without_transcripts(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "tok3")
    assert mechanics(run)["tokens"]["incomplete"] is True
    aid = IDS["ailsa-nmr-chemist"]
    add(run, "agent.spawned", {"agent_id": aid, "agent_type": "ailsa-nmr-chemist"})
    _transcript(run, "session.jsonl", [_assistant("m1")])
    tok = mechanics(run)["tokens"]
    assert tok["incomplete"] is True
    assert any("nmr-chemist" in r for r in tok["incomplete_reasons"])


# ----------------------------------------------------------------------------- gate

GOOD_POST = {
    "exit_path": "exit_command",
    "verify_clean": True,
    "leftover": [],
    "nudge_count": 0,
}


def _gate_run(
    tmp_path: Path,
    name: str,
    *,
    nudge: bool = False,
    attempts: list[str] | None = None,
    close: str | None = "agent",
) -> Path:
    run = team_record(tmp_path, name)
    if nudge:
        add(
            run,
            "prompt.submitted",
            {"text": f"{DRIVER_NUDGE_PREFIX} go on", "chars": 15, "auto": False},
        )
    for n, reason in enumerate(attempts or [], start=1):
        _attempt(run, n, ["claude", "-p"], reason, 10)
    if close == "agent":
        finish(run, {"kind": "tool", "name": "ailsa run close"})
    elif close == "launcher":
        finish(run, {"kind": "launcher", "name": "ailsa run start"}, "launcher ended")
    return run


def test_team_gate_pass_and_nudge(tmp_path: Path) -> None:
    gate = team_gate(mechanics(_gate_run(tmp_path, "g1")), GOOD_POST)
    assert gate["pass"] is True and gate["missing"] == []
    assert gate["caps"] == {"max_nudges": 0, "max_resumes": 0}
    run = _gate_run(tmp_path, "g2", nudge=True)
    post = {**GOOD_POST, "nudge_count": 1}
    gate = team_gate(mechanics(run), post)
    assert gate["pass"] is False
    assert gate["criteria"]["nudges_within_cap"] is False
    assert team_gate(mechanics(run), post, max_nudges=1)["pass"] is True


def test_team_gate_headless_launcher_ended(tmp_path: Path) -> None:
    post = {**GOOD_POST, "exit_path": "launcher_ended"}
    clean = _gate_run(tmp_path, "g3", attempts=["exited"], close="launcher")
    gate = team_gate(mechanics(clean), post)
    assert gate["criteria"]["clean_exit"] is True
    assert gate["criteria"]["resumes_within_cap"] is True
    assert gate["pass"] is True
    resumed = _gate_run(tmp_path, "g4", attempts=["interrupted", "exited"], close="launcher")
    gate = team_gate(mechanics(resumed), post)
    assert gate["criteria"]["resumes_within_cap"] is False
    assert gate["criteria"]["clean_exit"] is False
    assert gate["pass"] is False
    assert team_gate(mechanics(resumed), post, max_resumes=1)["criteria"]["clean_exit"] is True
    # The launcher's resume prompt of the second attempt is not human input.
    from ailsa.record.launcher import RESUME_NUDGE

    nudged = _gate_run(tmp_path, "g4b", attempts=["interrupted"], close=None)
    add(nudged, "prompt.submitted", {"text": RESUME_NUDGE, "chars": 1, "auto": False})
    _attempt(nudged, 2, ["claude", "--resume", "s", "-p", RESUME_NUDGE], "exited", 10)
    finish(nudged, {"kind": "launcher", "name": "ailsa run start"}, "launcher ended")
    gate = team_gate(mechanics(nudged), post, max_resumes=1)
    assert gate["criteria"]["no_human_messages"] is True
    assert gate["pass"] is True
    limit = _gate_run(tmp_path, "g5", attempts=["time_limit"], close="launcher")
    gate = team_gate(mechanics(limit), post)
    assert gate["criteria"]["clean_exit"] is False
    assert gate["criteria"]["no_time_limit"] is False


def test_team_gate_headless_agent_closed_before_the_launcher_ended(tmp_path: Path) -> None:
    """The agent's close seals the record, so no attempt-ended event follows: the runner's own
    launcher result in postcheck.json stands in for it."""
    run = build_fixture_record(tmp_path / "g8", declared=True)
    add(
        run,
        "run.attempt.started",
        {"attempt": 1, "harness": "claude-code", "argv": ["claude", "-p"]},
        TOOL,
    )
    post = {**GOOD_POST, "exit_path": "launcher_ended"}
    assert team_gate(mechanics(run), post)["criteria"]["clean_exit"] is False
    ok = {**post, "launcher_reason": "exited", "launcher_rc": 0}
    gate = team_gate(mechanics(run), ok)
    assert gate["criteria"]["clean_exit"] is True
    assert gate["criteria"]["resumes_within_cap"] is True
    bad = {**post, "launcher_reason": "exited", "launcher_rc": 143}
    assert team_gate(mechanics(run), bad)["criteria"]["clean_exit"] is False


def test_team_gate_exited_but_unsettled(tmp_path: Path) -> None:
    run = build_fixture_record(tmp_path / "g6", declared=False)
    _attempt(run, 1, ["claude", "-p"], "exited", 10)
    gate = team_gate(mechanics(run), {**GOOD_POST, "exit_path": "launcher_ended"})
    assert gate["criteria"]["clean_exit"] is False
    assert gate["criteria"]["settled_by_agent"] is False
    assert gate["pass"] is False


def test_team_gate_missing_evidence(tmp_path: Path) -> None:
    gate = team_gate(mechanics(_gate_run(tmp_path, "g7")), None)
    assert {"verify_clean", "clean_exit", "no_leftovers"} <= set(gate["missing"])
    assert gate["pass"] is False


def test_team_gate_reads_a_failed_section_as_missing_not_zero(tmp_path: Path) -> None:
    rep = mechanics(_gate_run(tmp_path, "g9"))
    gate = team_gate(rep, GOOD_POST)
    assert gate["pass"] is True
    assert gate["criteria"]["report_complete"] is True
    assert gate["criteria"]["hooks_recorded"] is True
    broken = {**rep, "input": {}, "errors": {"input": "ValueError: x"}}
    gate = team_gate(broken, GOOD_POST)
    for name in ("no_permission_waits", "no_human_messages", "nudges_within_cap"):
        assert gate["criteria"][name] is None, name
    assert gate["criteria"]["report_complete"] is False
    assert gate["pass"] is False
    no_exec = {**rep, "errors": {"execution": "KeyError: x"}}
    assert team_gate(no_exec, GOOD_POST)["criteria"]["resumes_within_cap"] is None
    no_msgs = {**rep, "messages": {}, "errors": {"messages": "KeyError: x"}}
    assert team_gate(no_msgs, GOOD_POST)["criteria"]["direct_specialist_messages"] is None


def test_team_gate_fails_on_lost_hook_events_and_unrecorded_hooks(tmp_path: Path) -> None:
    from ailsa.record.events import HOOK_ERRORS

    run = _gate_run(tmp_path, "g10")
    (run / HOOK_ERRORS).write_text(
        "2026-01-01T10:00:00Z PermissionRequest human.waiting: boom\n", encoding="utf-8"
    )
    gate = team_gate(mechanics(run), GOOD_POST)
    assert gate["criteria"]["report_complete"] is False
    assert gate["criteria"]["no_permission_waits"] is True  # what was recorded shows none
    assert gate["pass"] is False
    bare = build_fixture_record(tmp_path / "g10b", hooks=False)
    assert team_gate(mechanics(bare), GOOD_POST)["criteria"]["hooks_recorded"] is False


def test_team_gate_exit_command_needs_a_clean_launcher_rc(tmp_path: Path) -> None:
    rep = mechanics(_gate_run(tmp_path, "g11"))
    assert team_gate(rep, {**GOOD_POST, "launcher_rc": 0})["criteria"]["clean_exit"] is True
    assert team_gate(rep, {**GOOD_POST, "launcher_rc": None})["criteria"]["clean_exit"] is True
    assert team_gate(rep, {**GOOD_POST, "launcher_rc": 1})["criteria"]["clean_exit"] is False


def test_team_gate_models_and_sigkill(tmp_path: Path) -> None:
    run = _gate_run(tmp_path, "g8", close=None)
    add(
        run,
        "agent.model_reported",
        {"agent": "main", "requested": "m", "actual": "model-x-1", "source": "transcript"},
    )
    finish(run, {"kind": "tool", "name": "ailsa run close"})
    gate = team_gate(mechanics(run), GOOD_POST, expect_model="model-x-1")
    assert gate["criteria"]["models_as_requested"] is None  # four specialists without a model
    gate = team_gate(mechanics(run), GOOD_POST, expect_model="other")
    assert gate["criteria"]["models_as_requested"] is False
    gate = team_gate(mechanics(run), {**GOOD_POST, "exit_path": "sigkill"})
    assert gate["criteria"]["clean_exit"] is False


def _models_run(tmp_path: Path, name: str, actual: dict[str, str | None]) -> Path:
    run = build_fixture_record(tmp_path / name)
    for agent, model in actual.items():
        if agent != "main":
            add(run, "agent.spawned", {"agent_id": agent, "agent_type": "ailsa-nmr-chemist"})
        if model is not None:
            add(
                run,
                "agent.model_reported",
                {"agent": agent, "requested": None, "actual": model, "source": "transcript"},
            )
    return run


def test_expect_model_is_an_exact_match(tmp_path: Path) -> None:
    """Telling 5 from 5.5 is the point: a prefix must not match a longer model id."""
    exact = _models_run(tmp_path, "m1", {"main": "claude-opus-5-5", "anmr-1": "claude-opus-5-5"})
    assert (
        team_gate(mechanics(exact), GOOD_POST, expect_model="claude-opus-5-5")["criteria"][
            "models_as_requested"
        ]
        is True
    )
    assert (
        team_gate(mechanics(exact), GOOD_POST, expect_model="claude-opus-5")["criteria"][
            "models_as_requested"
        ]
        is False
    )
    bracket = _models_run(tmp_path, "m2", {"main": "claude-opus-5-5[1m]"})
    assert (
        team_gate(mechanics(bracket), GOOD_POST, expect_model="claude-opus-5-5")["criteria"][
            "models_as_requested"
        ]
        is True
    )


def test_expect_model_flags_an_agent_without_a_model(tmp_path: Path) -> None:
    # Two spawns of one specialist type: the second never reported a model.
    run = _models_run(
        tmp_path, "m3", {"main": "claude-opus-5-5", "anmr-1": "claude-opus-5-5", "anmr-2": None}
    )
    gate = team_gate(mechanics(run), GOOD_POST, expect_model="claude-opus-5-5")
    assert gate["criteria"]["models_as_requested"] is None
    assert "models_as_requested" in gate["missing"]
    wrong = _models_run(tmp_path, "m4", {"main": "claude-opus-5-5", "anmr-1": "other", "x": None})
    gate = team_gate(mechanics(wrong), GOOD_POST, expect_model="claude-opus-5-5")
    assert gate["criteria"]["models_as_requested"] is False  # a wrong model outweighs a gap


# ------------------------------------------------------------------------ rendering


def test_render_and_table(tmp_path: Path) -> None:
    run = _gate_run(tmp_path, "r1")
    rep = mechanics(run, case="case-a")
    text = render_markdown(rep)
    for rid, _sentence in USABILITY_RULES:
        assert f"`{rid}`" in text
    order = [
        text.index(f"## {h}")
        for h in (
            "Team",
            "Messages",
            "Tools",
            "Tokens",
            "Input",
            "Runtime",
            "Models",
            "Hooks",
            "Errors",
        )
    ]
    assert order == sorted(order)
    assert "nmr-chemist -> lsd-engineer" in text
    rows = sample_table([rep])
    assert rows[0]["case"] == "case-a"
    assert rows[0]["specialists"] == 4 and rows[0]["direct_messages"] == 9
    table = render_table(rows)
    assert table.splitlines()[0].startswith("| case | state | outcome | runtime_s")
    assert "case-a" in table


# ------------------------------------------------------------- channels, gates, flow

PHASE_107_KEYS = {
    "settled_by_agent",
    "no_time_limit",
    "no_permission_waits",
    "no_human_messages",
    "nudges_within_cap",
    "resumes_within_cap",
    "direct_specialist_messages",
    "verify_clean",
    "clean_exit",
    "no_leftovers",
    "report_complete",
    "hooks_recorded",
}
FLOW_KEYS = {
    "review_loop_both_directions",
    "da_results_copied",
    "gate_decisions_recorded",
    "no_gate_stall",
    "no_gate_errors",
}


def _text_msg(run: Path, sender: str, to: str, text: str) -> None:
    add(run, "agent.message", {"from": sender, "to": to, "kind": "message", "text": text})


def _gate_event(run: Path, gate: str, verdict: str) -> None:
    add(run, "gate.result", {"gate": gate, "verdict": verdict}, TOOL)


def _da_actor(agent: str | None = "ailsa-devils-advocate") -> dict[str, Any]:
    actor: dict[str, Any] = {"kind": "tool", "name": "ailsa lsd validate"}
    if agent:
        actor["agent_id"] = IDS[agent]
    return actor


def _validation(run: Path, agent: str | None = "ailsa-devils-advocate") -> None:
    add(run, "validation.result", {"validator": "lsd", "verdict": "clean"}, _da_actor(agent))


def _approve(run: Path, agent: str | None = None) -> None:
    add(run, "gate.result", {"gate": "solver-input", "verdict": "approved"}, _da_actor(agent))


def _request(run: Path) -> None:
    _text_msg(run, IDS["ailsa-lsd-engineer"], "devils-advocate", "[REVIEW-REQUEST] file")


def _reply(run: Path, tag: str = "[VALIDATION-BLOCKED]") -> None:
    _text_msg(run, IDS["ailsa-devils-advocate"], "lsd-engineer", f"{tag} ok")


def _flow_run(tmp_path: Path, name: str) -> Path:
    """A team record with a complete review loop, its recorded result and a copy; no gates yet."""
    run = team_record(tmp_path, name)
    _request(run)
    _reply(run)
    _validation(run)
    _text_msg(run, IDS["ailsa-devils-advocate"], "main", "[COPY] [VALIDATION-BLOCKED] ok")
    return run


def _crit(run: Path) -> dict[str, Any]:
    """Criteria without closing the run, so that events can still be added afterwards."""
    return team_gate(mechanics(run), GOOD_POST, flow=True)


def _flow(run: Path) -> dict[str, Any]:
    try:
        finish(run, {"kind": "tool", "name": "ailsa run close"})
    except RecordWriteRefused:
        pass  # already closed by an earlier call
    return team_gate(mechanics(run), GOOD_POST, flow=True)


def test_channels_count_the_two_direct_routes(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "ch1")
    ch = mechanics(run)["channels"]
    assert ch["review_requests"] == 1
    assert ch["review_replies"] == 1
    assert ch["copies"] == 1
    assert ch["uncopied_results"] == 0
    assert mechanics(run)["errors"] == {}


def test_chemist_channel_and_off_route(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "ch2")
    a = IDS
    before = mechanics(run)["channels"]
    _text_msg(run, a["ailsa-lsd-engineer"], "nmr-chemist", "[REANALYSIS-REQUEST] x")
    _text_msg(run, a["ailsa-nmr-chemist"], "lsd-engineer", "[REANALYSIS-RESULT] x")
    _text_msg(run, a["ailsa-solution-analyst"], "nmr-chemist", "hello")
    ch = mechanics(run)["channels"]
    assert ch["chemist_requests"] == before["chemist_requests"] + 1
    assert ch["chemist_replies"] == before["chemist_replies"] + 1
    assert ch["off_route"]["solution-analyst -> nmr-chemist"] == 1
    assert "lsd-engineer -> devils-advocate" not in ch["off_route"]
    assert _flow(run)["criteria"]["review_loop_both_directions"] is True


def _copied(run: Path) -> dict[str, Any]:
    return _flow(run)["criteria"]["da_results_copied"]


def test_recorded_result_counts_without_a_copy(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3")
    _request(run)
    _reply(run)
    _validation(run)
    ch = mechanics(run)["channels"]
    assert ch["copies"] == 0 and ch["uncopied_results"] == 1
    assert (ch["review_results"], ch["recorded_results"], ch["unrecorded_results"]) == (1, 1, 0)
    assert _copied(run) is True


def test_the_record_may_stand_before_the_reply(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3b")
    _request(run)
    _validation(run)
    _reply(run)
    assert _copied(run) is True


def test_reply_without_a_record_fails_even_with_a_copy(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3c")
    _request(run)
    _reply(run)
    _text_msg(run, IDS["ailsa-devils-advocate"], "main", "[COPY] [VALIDATION-BLOCKED] ok")
    ch = mechanics(run)["channels"]
    assert ch["copies"] == 1 and ch["unrecorded_results"] == 1
    flow = _flow(run)
    assert flow["criteria"]["da_results_copied"] is False
    assert flow["pass"] is False


def test_passed_reply_needs_the_approval(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3d")
    _request(run)
    _reply(run, "[VALIDATION-PASSED]")
    _validation(run)
    assert mechanics(run)["channels"]["unrecorded_results"] == 1
    _approve(run)
    assert mechanics(run)["channels"]["unrecorded_results"] == 0
    assert _copied(run) is True


def test_approval_by_another_agent_does_not_count(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3e")
    _request(run)
    _reply(run, "[VALIDATION-PASSED]")
    _validation(run)
    _approve(run, "ailsa-lsd-engineer")
    assert mechanics(run)["channels"]["unrecorded_results"] == 1


def test_engineer_self_check_is_not_the_advocates_record(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3f")
    _request(run)
    _validation(run, "ailsa-lsd-engineer")
    _reply(run)
    assert mechanics(run)["channels"]["unrecorded_results"] == 1
    assert _copied(run) is False


def test_validation_without_agent_id_is_not_the_advocates(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch3g")
    _request(run)
    _validation(run, None)
    _reply(run)
    assert mechanics(run)["channels"]["unrecorded_results"] == 1


def test_a_cycle_is_the_unit_not_the_reply(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch4")
    _request(run)
    _reply(run)
    _reply(run)
    _validation(run)
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["unrecorded_results"]) == (1, 0)
    _request(run)
    _reply(run)
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["unrecorded_results"]) == (2, 1)
    assert _copied(run) is False


def test_a_record_carries_only_into_the_next_cycle(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch4b")
    _request(run)
    _validation(run)  # cycle 1: record, no reply
    _request(run)  # cycle 2: nothing at all
    _request(run)  # cycle 3: a reply, no record of its own
    _reply(run)
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["recorded_results"], ch["unrecorded_results"]) == (1, 0, 1)
    assert _copied(run) is False


def test_a_record_carries_into_the_immediately_following_cycle(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch4c")
    _request(run)
    _validation(run)  # cycle 1: record, no reply
    _request(run)  # cycle 2: the engineer asked again, the reply belongs to the record above
    _reply(run)
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["unrecorded_results"]) == (1, 0)


def test_no_review_loop_fails_the_flow_criterion(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch5")
    flow = _flow(run)
    assert flow["criteria"]["review_loop_both_directions"] is False
    assert flow["criteria"]["da_results_copied"] is False


def test_gate_decisions_and_solver_starts(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g20")
    _gate_event(run, "solver-input", "approved")
    _gate_event(run, "solver-input", "passed")
    gates = mechanics(run)["gates"]
    assert gates["decisions"]["solver-input"] == {"approved": 1, "passed": 1}
    assert gates["solver_starts"] == 1 and gates["solver_passes"] == 1
    assert gates["final_passed"] is False
    # the fixture declares a proposal: it needs a passed final-checks decision
    assert _crit(run)["criteria"]["gate_decisions_recorded"] is False
    _gate_event(run, "final-checks", "passed")
    assert _crit(run)["criteria"]["gate_decisions_recorded"] is True
    assert _flow(run)["pass"] is True


def test_solver_start_without_a_pass_is_not_recorded(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g21")
    _gate_event(run, "final-checks", "passed")
    assert _flow(run)["criteria"]["gate_decisions_recorded"] is False


def _refuse(run: Path, n: int, gate: str = "solver-input") -> None:
    for _ in range(n):
        _gate_event(run, gate, "refused")


def _passing_gates(run: Path) -> None:
    _gate_event(run, "solver-input", "passed")
    _gate_event(run, "final-checks", "passed")


def test_refusal_runs_and_stall(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g22")
    _refuse(run, 3)
    _passing_gates(run)
    gates = mechanics(run)["gates"]
    assert gates["refusals"] == {"solver-input": 3}
    assert gates["max_consecutive_refusals"] == {"solver-input": 3}
    assert gates["unresolved_refusals"] == []
    assert _flow(run)["criteria"]["no_gate_stall"] is True
    run = _flow_run(tmp_path, "g23")
    _refuse(run, 4)
    _passing_gates(run)
    assert mechanics(run)["gates"]["max_consecutive_refusals"] == {"solver-input": 4}
    assert _flow(run)["criteria"]["no_gate_stall"] is False


def test_last_decision_refused_is_unresolved(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g24")
    _gate_event(run, "solver-input", "passed")
    _refuse(run, 1)
    gates = mechanics(run)["gates"]
    assert gates["unresolved_refusals"] == ["solver-input"]
    assert _flow(run)["criteria"]["no_gate_stall"] is False


def test_gate_warnings_are_counted(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g25")
    _passing_gates(run)
    for code in ("gate_unattributed", "identity_review_unavailable"):
        add(run, "warning.raised", {"code": code, "message": "m"}, TOOL)
    gates = mechanics(run)["gates"]
    assert gates["unattributed"] == 1 and gates["identity_unavailable"] == 1
    assert gates["errors"] == 0
    # an unavailable identity review is a warning only
    assert _crit(run)["criteria"]["no_gate_errors"] is True
    add(run, "warning.raised", {"code": "gate_error", "message": "m"}, TOOL)
    assert mechanics(run)["gates"]["errors"] == 1
    assert _crit(run)["criteria"]["no_gate_errors"] is False


def test_exit_3_is_a_refusal_not_an_unusable_result(tmp_path: Path) -> None:
    run = team_record(tmp_path, "g26")
    aid = IDS["ailsa-lsd-engineer"]
    _tool(run, ["lsd", "run"], 3, 40, aid)
    _tool(run, ["read", "x"], 2, 5, aid)
    tools = mechanics(run)["tools"]
    assert tools["gate_refusals"] == 1
    assert tools["by_agent"]["lsd-engineer"]["refused"] == 1
    assert tools["unusable_by_reason"] == {"exit_code": 1}


def test_gate_without_flow_keeps_the_phase_107_criteria(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g27")
    plain = team_gate(mechanics(run), GOOD_POST)
    assert set(plain["criteria"]) == PHASE_107_KEYS
    assert set(team_gate(mechanics(run), GOOD_POST, flow=True)["criteria"]) == (
        PHASE_107_KEYS | FLOW_KEYS
    )


def test_flow_criteria_are_missing_when_their_sections_failed(tmp_path: Path) -> None:
    rep = mechanics(_flow_run(tmp_path, "g28"))
    rep["errors"] = {"channels": "boom", "gates": "boom"}
    rep["channels"] = {}
    rep["gates"] = {}
    flow = team_gate(rep, GOOD_POST, flow=True)
    for name in FLOW_KEYS:
        assert flow["criteria"][name] is None, name
    assert flow["pass"] is False


def test_report_shows_channels_and_gates(tmp_path: Path) -> None:
    run = _flow_run(tmp_path, "g29")
    _passing_gates(run)
    text = render_markdown(mechanics(run))
    assert "## Channels" in text and "## Gates" in text
    row = sample_table([mechanics(run)])[0]
    assert row["review_loop"] == "1/1" and row["copies"] == 1


def test_record_before_a_repeated_request_still_counts(tmp_path: Path) -> None:
    """The advocate recorded its result, the engineer asked again, the reply came after."""
    run = team_record(tmp_path, "ch6")
    _request(run)
    _validation(run)
    _approve(run)
    _request(run)
    _reply(run, "[VALIDATION-PASSED]")
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["unrecorded_results"]) == (1, 0)


def test_a_record_is_used_for_one_reply_only(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch7")
    _request(run)
    _validation(run)
    _request(run)
    _reply(run)
    _request(run)
    _request(run)
    _reply(run)
    ch = mechanics(run)["channels"]
    assert (ch["review_results"], ch["unrecorded_results"]) == (2, 1)


def test_engineer_record_before_a_repeated_request_does_not_count(tmp_path: Path) -> None:
    run = team_record(tmp_path, "ch8")
    _request(run)
    _validation(run, "ailsa-lsd-engineer")
    _request(run)
    _reply(run)
    assert mechanics(run)["channels"]["unrecorded_results"] == 1


# --- termination reason and time-budget position (reported facts, no criterion) ---------------

LAUNCHER = {"kind": "launcher", "name": "ailsa run start"}
BUDGET_T0 = "2026-01-01T12:00:00.000Z"


def _at(seconds: int) -> str:
    from datetime import datetime, timedelta

    t0 = datetime.fromisoformat(BUDGET_T0.replace("Z", "+00:00"))
    return (
        (t0 + timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )


def _budget_run(
    tmp_path: Path,
    name: str,
    *,
    limit: int | None = 1800,
    declare: tuple[int, str] | None = None,
    withdraw_at: int | None = None,
    close: tuple[int, str, dict[str, Any]] | None = None,
) -> Path:
    run = build_fixture_record(tmp_path / name, declared=False)
    if limit is not None:
        add(
            run,
            "run.attempt.started",
            {"attempt": 1, "harness": "claude-code", "time_limit_s": limit, "argv": ["claude"]},
            LAUNCHER,
            utc=BUDGET_T0,
        )
    if declare is not None:
        add(
            run,
            "final.declared",
            {"outcome": "inconclusive", "termination_reason": declare[1], "confidence": "low"},
            {"kind": "agent", "name": "coordinator"},
            utc=_at(declare[0]),
        )
    if withdraw_at is not None:
        add(
            run,
            "final.withdrawn",
            {"reason": "x"},
            {"kind": "agent", "name": "c"},
            utc=_at(withdraw_at),
        )
    if close is not None:
        finish(run, close[2], close[1], _at(close[0]))
    return run


AGENT_CLOSE = {"kind": "tool", "name": "ailsa run close"}


def test_budget_declaration_before_the_limit(tmp_path: Path) -> None:
    run = _budget_run(
        tmp_path,
        "b1",
        declare=(1500, "time budget reached: x"),
        close=(1510, "declared", AGENT_CLOSE),
    )
    rep = mechanics(run)
    assert rep["termination_reason"] == "time budget reached: x"
    assert rep["time_budget"] == {
        "limit_s": 1800,
        "source": "record",
        "settled_by": "declaration",
        "settled_s": 1500,
        "margin_s": 300,
        "closed_s": 1510,
    }


def test_budget_agent_close_without_declaration(tmp_path: Path) -> None:
    run = _budget_run(tmp_path, "b2", close=(1600, "closed", AGENT_CLOSE))
    rep = mechanics(run)
    assert rep["termination_reason"] is None
    tb = rep["time_budget"]
    assert (tb["settled_by"], tb["settled_s"], tb["margin_s"]) == ("agent close", 1600, 200)


def test_budget_launcher_close_settles_nothing(tmp_path: Path) -> None:
    run = _budget_run(tmp_path, "b3", close=(1800, "time limit", LAUNCHER))
    tb = mechanics(run)["time_budget"]
    assert tb["settled_by"] is None and tb["settled_s"] is None and tb["margin_s"] is None
    assert tb["closed_s"] == 1800 and tb["limit_s"] == 1800


def test_budget_withdrawn_declaration_does_not_count(tmp_path: Path) -> None:
    run = _budget_run(
        tmp_path,
        "b4",
        declare=(1000, "early"),
        withdraw_at=1100,
        close=(1700, "closed", AGENT_CLOSE),
    )
    rep = mechanics(run)
    assert rep["termination_reason"] is None
    assert rep["time_budget"]["settled_by"] == "agent close"
    assert rep["time_budget"]["settled_s"] == 1700


def test_budget_never_reads_the_callers_environment(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("CASE_RUN_TIME_LIMIT_S", "900")
    run = _budget_run(tmp_path, "b5", limit=None, close=(1700, "closed", AGENT_CLOSE))
    tb = mechanics(run)["time_budget"]
    assert tb["limit_s"] is None and tb["source"] is None
    assert tb["settled_s"] is None and tb["margin_s"] is None and tb["closed_s"] is None
    assert tb["settled_by"] == "agent close"


def test_budget_termination_reason_is_capped(tmp_path: Path) -> None:
    from ailsa.record.mechanics import CLOSE_REASON_CAP

    run = _budget_run(tmp_path, "b6", declare=(100, "y" * 1000))
    assert len(mechanics(run)["termination_reason"]) == CLOSE_REASON_CAP


def test_budget_rows_in_markdown_and_no_run_report(tmp_path: Path) -> None:
    run = _budget_run(tmp_path, "b7", declare=(1500, "why"), close=(1510, "declared", AGENT_CLOSE))
    text = render_markdown(mechanics(run))
    assert "termination reason" in text and "time budget" in text
    bare = {"run_id": "x", "run_folder": None, "case": "c", "errors": {"run": "none"}}
    render_markdown(bare)
    render_table(sample_table([bare]))


def test_gate_criteria_key_sets_are_unchanged(tmp_path: Path) -> None:
    gate_keys = {
        "settled_by_agent",
        "no_time_limit",
        "no_permission_waits",
        "no_human_messages",
        "nudges_within_cap",
        "resumes_within_cap",
        "direct_specialist_messages",
        "verify_clean",
        "clean_exit",
        "no_leftovers",
        "report_complete",
        "hooks_recorded",
    }
    flow_keys = gate_keys | {
        "review_loop_both_directions",
        "da_results_copied",
        "gate_decisions_recorded",
        "no_gate_stall",
        "no_gate_errors",
    }
    rep = mechanics(_gate_run(tmp_path, "k1"))
    assert set(team_gate(rep, GOOD_POST)["criteria"]) == gate_keys
    assert set(team_gate(rep, GOOD_POST, flow=True)["criteria"]) == flow_keys
    with_model = team_gate(rep, GOOD_POST, expect_model="m")
    assert set(with_model["criteria"]) == gate_keys | {"models_as_requested"}
