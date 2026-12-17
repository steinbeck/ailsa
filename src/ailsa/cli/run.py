"""ailsa run: the run record (REC-06, REC-09, REC-16, REC-22).

Subcommands here: init, note, status, budget, verify, render, index, mechanics. Plan 17 adds
start and finalize. Nothing heavy is imported at module level; ``note`` loads no pydantic, numpy or
rdkit (REC-04).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import click

from ailsa.record.events import FINAL_OUTCOMES

_FORMAT = click.Choice(["text", "json"])
_RECORD_FILES = frozenset(
    {
        "events.jsonl",
        "events.lock",
        ".counters.json",
        "finished.json",
        "manifest.json",
        "heartbeat.json",
        "hooks.json",
        "hook-errors.log",
        ".ailsa-run",
    }
)
_KNOWN_PATHS = frozenset({"spectra/export.log"})
_FREE_DIRS = frozenset({"agent", "transcript", "renderings"})


@click.group()
def run() -> None:
    """Run record: create, note, finalize, render, verify."""


def _emit(data: Any, fmt: str, lines: list[str] | None = None) -> None:
    if fmt == "json":
        click.echo(json.dumps(data, indent=2, sort_keys=True, default=str))
    else:
        for line in lines or []:
            click.echo(line)


@run.command("init")
@click.argument("dataset", type=click.Path(path_type=Path))
@click.option("--blind", is_flag=True, help="Blind run: refuse when earlier results are readable.")
@click.option(
    "--allow-prior-runs",
    is_flag=True,
    help="Start a blind run despite earlier runs or results; the run is marked not blind.",
)
@click.option(
    "--class",
    "run_class",
    type=click.Choice(["public", "internal", "confidential"]),
    default="internal",
    show_default=True,
    help="Data class of the run.",
)
@click.option("--label", default=None, help="Dataset label (not used or stored in blind mode).")
@click.option("--formula", default=None, help="Molecular formula, if known.")
@click.option("--source", default=None, help="Where the data come from (not stored in blind mode).")
@click.option(
    "--licence",
    default=None,
    help="Licence or acknowledgement of the data (not stored in blind mode).",
)
@click.option("--skill", default=None, help="Skill that runs, for example ailsa-lite.")
@click.option(
    "--mode",
    type=click.Choice(["lean", "team", "headless", "manual"]),
    default="manual",
    show_default=True,
)
@click.option("--no-views", is_flag=True, help="Do not export the spectra view products.")
@click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)
def init_cmd(
    dataset: Path,
    blind: bool,
    allow_prior_runs: bool,
    run_class: str,
    label: str | None,
    formula: str | None,
    source: str | None,
    licence: str | None,
    skill: str | None,
    mode: str,
    no_views: bool,
    fmt: str,
) -> None:
    """Create the run record for DATASET (or reuse the one of this session)."""
    from ailsa.record.env import detect_harness
    from ailsa.record.events import ARGV_ITEM_CAP
    from ailsa.record.runinit import InitRefused, init_run

    try:
        result = init_run(
            dataset,
            blind=blind,
            allow_prior_runs=allow_prior_runs,
            run_class=run_class,
            label=label,
            formula=formula,
            source=source,
            licence=licence,
            skill=skill,
            skill_version=None,
            mode=mode,
            harness=detect_harness(),
            prompt=None,
            args=[a[:ARGV_ITEM_CAP] for a in sys.argv[1:40]],
            context_files=[],
            time_limit_s=None,
            web_tools="unknown",
            views=not no_views,
        )
    except InitRefused as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(2) from None
    for warning in result["warnings"]:
        click.echo(f"ailsa: warning: {warning}", err=True)
    _emit(
        result,
        fmt,
        [f"RUN: {result['run_id']}", f"WORK: {result['work_dir']}"],
    )


@run.command("note")
@click.argument("text")
@click.option("--phase", default=None, help="Name of the phase this note starts or belongs to.")
@click.option("--sender", default=None, help="Who writes the note (default: AILSA_AGENT_ROLE).")
@click.option("--self-reported-model", "model", default=None, help="Model the sender reports.")
@click.option("--run", "run_ref", default=None, help="Run folder path or id.")
@click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)
def note_cmd(
    text: str,
    phase: str | None,
    sender: str | None,
    model: str | None,
    run_ref: str | None,
    fmt: str,
) -> None:
    """Add a note to the run record; never fails a run."""
    import io

    from ailsa.record.events import TEXT_CAP
    from ailsa.record.log import append_event, read_events
    from ailsa.record.resolve import current_run_for_tool, find_active_run

    who = sender or os.environ.get("AILSA_AGENT_ROLE") or "agent"
    actor = {"kind": "agent", "name": who, "role": who}
    try:
        warned = io.StringIO()
        if run_ref:
            ref = find_active_run(run_ref)
            if ref is None:
                # A usage error, never a reason to note into whichever run is active.
                click.echo(f"ailsa: run not found: {run_ref}", err=True)
                raise SystemExit(1)
        else:
            ref = current_run_for_tool("run note", stream=warned)
        if ref is None:
            message = warned.getvalue().strip() or "ailsa: not recorded: no active run"
            click.echo(message, err=True)
            return
        if phase:
            last = None
            for ev in read_events(ref.run_dir)["events"]:
                if ev.get("type") == "phase.started":
                    last = (ev.get("payload") or {}).get("name")
            if last != phase:
                append_event(ref.run_dir, "phase.started", {"name": phase}, actor=actor)
        ev = append_event(
            ref.run_dir,
            "note.added",
            {"text": text[:TEXT_CAP], "sender": who},
            actor=actor,
        )
        if model:
            append_event(
                ref.run_dir,
                "agent.model_reported",
                {"agent": who, "requested": None, "actual": model, "source": "self-report"},
                actor=actor,
            )
        _emit({"recorded": True, "run_id": ref.run_id, "seq": ev.get("seq")}, fmt)
    except Exception as exc:  # noqa: BLE001 - a note never fails a run
        click.echo(f"ailsa: not recorded: {exc}", err=True)


def _resolve_run(run_ref: str | None) -> Path:
    from ailsa.record.resolve import find_active_run

    ref = find_active_run(run_ref)
    if ref is None:
        if run_ref:
            raise click.ClickException(f"run not found: {run_ref}")
        raise click.ClickException("no run given and no active run")
    return ref.run_dir


def _run_option(f: Any) -> Any:
    return click.option("--run", "run_ref", default=None, help="Run folder path or id.")(f)


def _format_option(f: Any) -> Any:
    return click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)(f)


@run.command("status")
@_run_option
@_format_option
def status_cmd(run_ref: str | None, fmt: str) -> None:
    """Rebuild the manifest from the log and show the state of the run."""
    from ailsa.record.fold import rebuild_manifest

    run_dir = _resolve_run(run_ref)
    m = rebuild_manifest(run_dir)
    status = m.get("status") or {}
    final = m.get("final") or {}
    solver = (m.get("spans") or {}).get("solver") or []
    last_outcome = None
    if solver:
        last_outcome = (
            (m.get("iterations") or {}).get(str(solver[-1].get("name")), {}).get("outcome")
        )
    data = {
        "run_id": m.get("run_id"),
        "state": status.get("state"),
        "label": status.get("label"),
        "inferred": status.get("inferred"),
        "integrity": {
            k: (m.get("integrity") or {}).get(k) for k in ("clean", "first_bad_seq", "reason")
        },
        "events": (m.get("integrity") or {}).get("events"),
        "iterations": len(m.get("iterations") or {}),
        "last_solver_outcome": last_outcome,
        "final": {k: final.get(k) for k in ("outcome", "valid", "stale")},
        "hooks_recorded": (m.get("harness") or {}).get("hooks_recorded"),
        "heartbeat_utc": status.get("heartbeat_utc"),
    }
    from ailsa.record.budget import format_budget_line, read_budget

    try:
        budget = read_budget(run_dir)
    except Exception as exc:  # noqa: BLE001 - status survives a budget read error
        budget = {**read_budget(None), "run_id": m.get("run_id"), "budget_error": str(exc)}
    data["budget"] = budget
    lines = [f"{k}: {v}" for k, v in data.items() if k != "budget"]
    lines.append(format_budget_line(budget))
    _emit(data, fmt, lines)


@run.command("budget")
@_run_option
@_format_option
def budget_cmd(run_ref: str | None, fmt: str) -> None:
    """Report the run's time budget: limit, elapsed, remaining, reserve, closing time, stage.

    Read only. Exits 1 with "no active run" when no run can be resolved: that is not the same as
    a run without a limit (which prints "budget: no limit"). A limit exported in
    CASE_RUN_TIME_LIMIT_S counts only for a run, because the elapsed time needs its start.
    """
    from ailsa.record.budget import format_budget_line, read_budget
    from ailsa.record.resolve import find_active_run

    ref = find_active_run(run_ref)
    if ref is None and run_ref:
        click.echo(f"ailsa: run not found: {run_ref}", err=True)
        raise SystemExit(1)
    if ref is None:
        click.echo("ailsa: no active run (no budget can be read)", err=True)
        raise SystemExit(1)
    try:
        result = read_budget(ref.run_dir)
    except Exception as exc:  # noqa: BLE001 - reported honestly
        click.echo(f"ailsa: budget unreadable: {exc}", err=True)
        raise SystemExit(1) from None
    _emit(result, fmt, [format_budget_line(result)])


def _scan_unregistered(run_dir: Path, registered: set[str]) -> list[str]:
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(run_dir, followlinks=False):
        here = Path(dirpath)
        rel_dir = here.relative_to(run_dir)
        if rel_dir == Path("."):
            dirnames[:] = sorted(d for d in dirnames if d not in _FREE_DIRS)
        else:
            dirnames[:] = sorted(dirnames)
        for name in sorted(filenames):
            rel = (rel_dir / name).as_posix()
            if rel_dir == Path(".") and name in _RECORD_FILES:
                continue
            if rel in registered or rel in _KNOWN_PATHS:
                continue
            if name.startswith(".") and name.endswith(".tmp"):
                continue
            found.append(rel)
    return sorted(found)


_NOW_KEYS = ("state", "inferred", "label", "reason", "counts_as_clean")


def _manifest_matches(run_dir: Path, expected: dict[str, Any]) -> tuple[bool, bool]:
    """(matches, present). Keys that depend on the clock are ignored for live runs."""
    try:
        disk = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True, False
    want = json.loads(json.dumps(expected))
    live = {"running", "no_heartbeat"}
    if (disk.get("status") or {}).get("state") in live and (want.get("status") or {}).get(
        "state"
    ) in live:
        for key in _NOW_KEYS:
            (disk.get("status") or {}).pop(key, None)
            want["status"].pop(key, None)
    if (run_dir / "finished.json").is_file():
        # Hook events of the bound session may follow run.finished; they never change the
        # manifest (it ends at run.finished) but move the log's length and head. The head at
        # the close is checked against finished.json and the index below.
        for manifest in (disk, want):
            integrity = manifest.get("integrity")
            if isinstance(integrity, dict):
                integrity.pop("events", None)
                integrity.pop("head", None)
    return disk == want, True


@run.command("verify")
@_run_option
@_format_option
def verify_cmd(run_ref: str | None, fmt: str) -> None:
    """Check the hash chain, the manifest and the artefact hashes of a run."""
    from ailsa.record.artefacts import artefact_index
    from ailsa.record.fold import fold
    from ailsa.record.fsutil import sha256_file
    from ailsa.record.log import read_events
    from ailsa.record.runinit import read_index
    from ailsa.record.workspace import workspace_root

    run_dir = _resolve_run(run_ref)
    result = read_events(run_dir)
    integrity = result["integrity"]
    events = result["events"]
    heartbeat = None
    try:
        heartbeat = json.loads((run_dir / "heartbeat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    expected = fold(events, integrity, heartbeat=heartbeat)
    matches, present = _manifest_matches(run_dir, expected)

    index = artefact_index(events)
    bad: list[dict[str, str]] = []
    for aid, art in sorted(index.items()):
        rel = str(art.get("path"))
        successor = index.get(str(art.get("superseded_by")))
        if successor is not None and successor.get("path") == rel:
            continue  # a tool rewrote this file in place; its successor is checked
        target = run_dir / rel
        if not target.is_file() or target.is_symlink():
            bad.append({"id": aid, "path": rel, "reason": "missing"})
        elif sha256_file(target) != art.get("sha256"):
            bad.append({"id": aid, "path": rel, "reason": "sha256 differs"})
    unregistered = _scan_unregistered(run_dir, {str(a.get("path")) for a in index.values()})

    index_ok = True
    finished = run_dir / "finished.json"
    if finished.is_file():
        try:
            head = json.loads(finished.read_text(encoding="utf-8")).get("head")
            for entry in read_index(workspace_root(create=False)):
                if entry.get("run_id") == expected.get("run_id") and entry.get("head"):
                    index_ok = entry.get("head") == head
        except (OSError, ValueError):
            pass

    ok = bool(integrity["clean"]) and matches and not bad and index_ok
    data = {
        "run_id": expected.get("run_id"),
        "clean": bool(integrity["clean"]),
        "first_bad_seq": integrity.get("first_bad_seq"),
        "reason": integrity.get("reason"),
        "manifest_matches": matches,
        "manifest_present": present,
        "artefacts_ok": not bad,
        "bad_artefacts": bad,
        "index_head_ok": index_ok,
        "unregistered": unregistered,
    }
    lines: list[str] = []
    if ok:
        lines.append("clean")
    else:
        if not integrity["clean"]:
            lines.append(
                f"record changed or incomplete from event {integrity['first_bad_seq']}: "
                f"{integrity['reason']}"
            )
        if not matches:
            lines.append("manifest.json differs from the event log")
        for item in bad:
            lines.append(f"artefact {item['path']}: {item['reason']}")
        if not index_ok:
            lines.append("runs.json head differs from finished.json")
    for rel in unregistered:
        lines.append(f"warning: unregistered file {rel}")
    _emit(data, fmt, lines)
    if not ok:
        raise SystemExit(1)


@run.command("render")
@_run_option
@_format_option
def render_cmd(run_ref: str | None, fmt: str) -> None:
    """Write the Markdown renderings of a run (derived files)."""
    from ailsa.record.render import render_run

    run_dir = _resolve_run(run_ref)
    paths = [str(p) for p in render_run(run_dir)]
    _emit({"files": paths}, fmt, paths)


@run.command("finalize")
@click.option(
    "--outcome", type=click.Choice(list(FINAL_OUTCOMES)), default=None, help="Declared outcome."
)
@click.option(
    "--ranking",
    "ranking_ref",
    default=None,
    help="Ranking id (rkNN) or 'latest'. Default: latest when the outcome needs a ranking.",
)
@click.option("--candidate", type=int, default=None, help="Rank of the chosen candidate.")
@click.option("--confidence", type=click.Choice(["high", "medium", "low"]), default=None)
@click.option("--termination-reason", default="agent finished", show_default=True)
@click.option("--caveat", "caveats", multiple=True, help="A caveat (repeatable).")
@click.option("--open-question", "open_questions", multiple=True, help="Open question.")
@click.option("--next-step", "next_steps", multiple=True, help="Suggested next step.")
@click.option(
    "--alternative", "alternatives", multiple=True, help="RANK:STATUS, for example 2:less_likely."
)
@click.option("--withdraw", is_flag=True, help="Withdraw the current declaration.")
@click.option("--reason", default=None, help="Reason for a withdrawal.")
@_run_option
@_format_option
def finalize_cmd(
    outcome: str | None,
    ranking_ref: str | None,
    candidate: int | None,
    confidence: str | None,
    termination_reason: str,
    caveats: tuple[str, ...],
    open_questions: tuple[str, ...],
    next_steps: tuple[str, ...],
    alternatives: tuple[str, ...],
    withdraw: bool,
    reason: str | None,
    run_ref: str | None,
    fmt: str,
) -> None:
    """Declare the result of the run against a ranking that ailsa lsd rank wrote."""
    from ailsa.record.finalize import NO_RUN_MESSAGE, FinalizeRefused, finalize_run
    from ailsa.record.gates import GATE_REFUSED_EXIT, GateRefused
    from ailsa.record.resolve import SESSION_ENV, find_active_run

    ref = find_active_run(run_ref)
    if ref is None:
        message = f"run not found: {run_ref}" if run_ref else NO_RUN_MESSAGE
        click.echo(f"ailsa: {message}", err=True)
        raise SystemExit(1)
    if not withdraw and outcome is None:
        click.echo("ailsa: --outcome is required (or --withdraw)", err=True)
        raise SystemExit(1)
    try:
        result = finalize_run(
            ref.run_dir,
            outcome=outcome,
            ranking_ref=ranking_ref,
            candidate=candidate,
            confidence=confidence,
            termination_reason=termination_reason,
            caveats=list(caveats),
            open_questions=list(open_questions),
            next_steps=list(next_steps),
            alternatives=list(alternatives),
            withdraw=withdraw,
            reason=reason,
            session_id=os.environ.get(SESSION_ENV),
        )
    except GateRefused as exc:
        click.echo(f"ailsa: {exc.gate} refused: {exc.missing}", err=True)
        raise SystemExit(GATE_REFUSED_EXIT) from None
    except FinalizeRefused as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(1) from None
    lines = ["withdrawn" if result.get("withdrawn") else f"declared: {result.get('outcome')}"]
    lines += list(result["files"])
    for rel in result.get("unverified", []):
        lines.append(f"warning: unverified file {rel}")
    _emit(result, fmt, lines)


@run.group("gate")
def gate_group() -> None:
    """Record the verdicts of the final checks that `ailsa run finalize` requires."""


@gate_group.command("identity")
@click.option(
    "--verdict",
    type=click.Choice(["passed", "flagged", "unavailable"]),
    required=True,
    help="passed/flagged: recorded by the devil's advocate. unavailable: recorded by the "
    "coordinator, only after a G-IDENT request the devil's advocate left unanswered.",
)
@click.option("--ranking", "ranking_ref", required=True, help="Ranking id (rkNN) or 'latest'.")
@click.option("--candidate", type=int, required=True, help="Rank of the reviewed candidate.")
@click.option("--rationale", default=None, help="Why the verdict was given.")
@_run_option
@_format_option
def gate_identity_cmd(
    verdict: str,
    ranking_ref: str,
    candidate: int,
    rationale: str | None,
    run_ref: str | None,
    fmt: str,
) -> None:
    """Record the identity review (G-IDENT) of one candidate structure."""
    from ailsa.record import gates
    from ailsa.record.events import TEXT_CAP
    from ailsa.record.finalize import NO_RUN_MESSAGE, FinalizeRefused, ranking_candidate
    from ailsa.record.resolve import find_active_run

    ref = find_active_run(run_ref)
    if ref is None:
        click.echo(f"ailsa: {f'run not found: {run_ref}' if run_ref else NO_RUN_MESSAGE}", err=True)
        raise SystemExit(1)
    run_dir = ref.run_dir
    try:
        ranking_id, smiles = ranking_candidate(run_dir, ranking_ref, candidate)
    except FinalizeRefused as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(1) from None
    canon = gates.canonical_smiles(smiles)
    extra = {"ranking_id": ranking_id, "candidate": candidate, "smiles": canon}
    if gates.frontier_run(run_dir):
        role = gates.caller_role(run_dir)
        if role is None:
            gates.warn(
                run_dir,
                "gate_unattributed",
                "identity verdict written by a caller without an agent id",
            )
        elif verdict == "unavailable":
            if role != "coordinator":
                gates.refuse(
                    run_dir,
                    gates.GATE_IDENTITY,
                    f"only the coordinator records 'unavailable' (caller: {role})",
                    **extra,
                )
        elif role != gates.DA_ROLE:
            gates.refuse(
                run_dir,
                gates.GATE_IDENTITY,
                f"only the devil's advocate records a passed or flagged identity verdict "
                f"(caller: {role})",
                **extra,
            )
        if verdict == "unavailable":
            ok, reason = gates.unavailable_evidence(run_dir, canon)
            if not ok:
                gates.refuse(
                    run_dir,
                    gates.GATE_IDENTITY,
                    f"identity review unavailable is not on record with evidence: {reason}",
                    **extra,
                )
    gates.record_decision(
        run_dir,
        gates.GATE_IDENTITY,
        verdict,
        rationale=(rationale or "")[:TEXT_CAP],
        **extra,
    )
    _emit(
        {"recorded": True, "gate": "identity", "verdict": verdict, **extra},
        fmt,
        [f"identity verdict recorded: {verdict} for candidate {candidate} of {ranking_id}"],
    )


@gate_group.command("coverage")
@click.option(
    "--verdict",
    type=click.Choice(["pass", "fail"]),
    required=True,
    help="Recorded by the coordinator: pass when every multiplicity family was searched.",
)
@click.option("--missing", "missing", multiple=True, help="What was not covered (repeatable).")
@_run_option
@_format_option
def gate_coverage_cmd(
    verdict: str, missing: tuple[str, ...], run_ref: str | None, fmt: str
) -> None:
    """Record the multiplicity coverage verdict."""
    from ailsa.record import gates
    from ailsa.record.events import TEXT_CAP
    from ailsa.record.finalize import NO_RUN_MESSAGE
    from ailsa.record.resolve import find_active_run

    ref = find_active_run(run_ref)
    if ref is None:
        click.echo(f"ailsa: {f'run not found: {run_ref}' if run_ref else NO_RUN_MESSAGE}", err=True)
        raise SystemExit(1)
    run_dir = ref.run_dir
    items = [m[:TEXT_CAP] for m in missing]
    if gates.frontier_run(run_dir):
        role = gates.caller_role(run_dir)
        if role is None:
            gates.warn(
                run_dir,
                "gate_unattributed",
                "coverage verdict written by a caller without an agent id",
            )
        elif role != "coordinator":
            gates.refuse(
                run_dir,
                gates.GATE_COVERAGE,
                f"only the coordinator records the coverage verdict (caller: {role})",
            )
    gates.record_decision(run_dir, gates.GATE_COVERAGE, verdict, missing=items)
    _emit(
        {"recorded": True, "gate": "coverage", "verdict": verdict, "missing": items},
        fmt,
        [f"coverage verdict recorded: {verdict}"],
    )


@run.command("start", context_settings={"ignore_unknown_options": True})
@click.argument("dataset", type=click.Path(path_type=Path))
@click.option(
    "--harness", type=click.Choice(["claude", "opencode"]), default="claude", show_default=True
)
@click.option("--model", required=True, help="Model the harness is asked to use.")
@click.option(
    "--headless/--interactive",
    default=True,
    show_default=True,
    help="Headless runs treat the run folder as trusted. An interactive launched run shows "
    "Claude Code's workspace-trust dialog once per new folder; hooks only run after it is "
    "accepted.",
)
@click.option("--prompt", default=None, help="Prompt to give the agent (default: the skill).")
@click.option("--time-limit", type=int, default=3600, show_default=True, help="Seconds.")
@click.option(
    "--class",
    "run_class",
    type=click.Choice(["public", "internal", "confidential"]),
    default="internal",
    show_default=True,
    help="Data class. Confidential removes the web tools from Claude Code.",
)
@click.option("--label", default=None, help="Dataset label (not used or stored in blind mode).")
@click.option("--formula", default=None, help="Molecular formula, if known.")
@click.option("--source", default=None, help="Where the data come from (not stored in blind mode).")
@click.option(
    "--licence",
    default=None,
    help="Licence or acknowledgement of the data (not stored in blind mode).",
)
@click.option("--blind", is_flag=True, help="Blind run: refuse when earlier results are readable.")
@click.option("--allow-prior-runs", is_flag=True, help="Start a blind run anyway (marked).")
@click.option(
    "--context-file",
    "context_files",
    multiple=True,
    type=click.Path(path_type=Path),
    help="Copy this file into the agent's context/ folder (repeatable).",
)
@click.option("--no-transcript", is_flag=True, help="Do not copy the harness transcripts.")
@click.option("--no-views", is_flag=True, help="Do not export the spectra view products.")
@click.option(
    "--skill",
    type=click.Choice(["ailsa-lite", "ailsa"]),
    default="ailsa-lite",
    show_default=True,
    help="Skill to run: the lean skill or the frontier skill (/ailsa:case; needs the global "
    "install).",
)
@click.option(
    "--resume-attempts",
    type=int,
    default=1,
    show_default=True,
    help="Resume a headless Claude Code run up to this many attempts in total until it "
    "declares a result.",
)
@click.option("--deadline", type=int, default=None, help="Total time for all attempts, seconds.")
@click.option(
    "--harness-bin",
    type=click.Path(path_type=Path),
    default=None,
    help="Harness executable to run (default: the harness name on PATH). The binary that ran "
    "and its --version are recorded with every attempt.",
)
@click.option(
    "--result-file",
    type=click.Path(path_type=Path),
    default=None,
    help="Also write the result JSON to this file (interactive runs: stdout belongs to the "
    "terminal UI).",
)
@_format_option
@click.argument("extra", nargs=-1, type=click.UNPROCESSED)
def start_cmd(
    dataset: Path,
    harness: str,
    model: str,
    headless: bool,
    prompt: str | None,
    time_limit: int,
    run_class: str,
    label: str | None,
    formula: str | None,
    source: str | None,
    licence: str | None,
    blind: bool,
    allow_prior_runs: bool,
    context_files: tuple[Path, ...],
    no_transcript: bool,
    no_views: bool,
    skill: str,
    resume_attempts: int,
    deadline: int | None,
    harness_bin: Path | None,
    result_file: Path | None,
    fmt: str,
    extra: tuple[str, ...],
) -> None:
    """Create a run for DATASET, start the harness in it and end the run when it exits.

    Arguments after -- go to the harness. The harness runs with permission prompts off
    (--dangerously-skip-permissions) inside the run's own work folder; the dataset is added
    as a readable folder.
    """
    from ailsa.record.fsutil import atomic_write_json
    from ailsa.record.launcher import LauncherError, launch, prepare_run

    if result_file is not None:
        result_file = result_file.absolute()  # the harness may change folders

    def write_result_file(data: dict[str, Any]) -> None:
        # A failed write (missing folder, full disk) must never hide a result that may have
        # taken hours, nor replace the run's exit code: warn and carry on.
        if result_file is None:
            return
        try:
            atomic_write_json(result_file, data)
        except OSError as exc:
            click.echo(f"ailsa: warning: result file {result_file} not written: {exc}", err=True)

    try:
        prepared = prepare_run(
            dataset,
            harness=harness,
            model=model,
            headless=headless,
            time_limit_s=time_limit,
            run_class=run_class,
            label=label,
            formula=formula,
            source=source,
            licence=licence,
            blind=blind,
            allow_prior_runs=allow_prior_runs,
            prompt=prompt,
            context_files=list(context_files),
            views=not no_views,
            transcript=not no_transcript,
            extra_args=list(extra),
            skill=skill,
            resume_attempts=resume_attempts,
            deadline_s=deadline,
            harness_bin=harness_bin,
        )
    except LauncherError as exc:
        click.echo(f"ailsa: {exc}", err=True)
        write_result_file({"error": str(exc), "exit_code": 2})
        raise SystemExit(2) from None
    for warning in prepared["warnings"]:
        click.echo(f"ailsa: warning: {warning}", err=True)
    result = launch(prepared)
    write_result_file(result)
    _emit(
        result,
        fmt,
        [
            f"RUN: {result['run_id']}",
            f"WORK: {result['run_dir']}",
            f"exit code: {result['exit_code']}",
            f"state: {result['state']}",
            f"attempts: {result['attempts']}",
        ],
    )
    if result.get("signal"):
        # Interrupted: the run is closed; exit as the shell expects after that signal.
        raise SystemExit(128 + int(result["signal"]))


@run.command("close")
@click.option("--reason", default="closed by user", show_default=True)
@_run_option
@_format_option
def close_cmd(reason: str, run_ref: str | None, fmt: str) -> None:
    """Close the run: it takes no more material afterwards."""
    from ailsa.record.closing import CloseRefused, close_run

    run_dir = _resolve_run(run_ref)
    try:
        result = close_run(run_dir, reason)
    except CloseRefused as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(1) from None
    _emit(result, fmt, [f"closed: {result['state']}"])


@run.group("hooks")
def hooks_group() -> None:
    """Recording hooks for an open Claude Code session (reversible).

    The hooks are no-ops outside a run. The launcher (ailsa run start) needs no install.
    An interactive session only runs hooks after the folder's workspace trust is accepted.
    """


_SETTINGS_OPTION = click.option(
    "--settings",
    "settings_path",
    type=click.Path(path_type=Path),
    default=None,
    help="Settings file (default: ~/.claude/settings.json).",
)


def _settings_target(settings_path: Path | None) -> Path:
    return settings_path if settings_path is not None else Path.home() / ".claude" / "settings.json"


@hooks_group.command("show")
def hooks_show() -> None:
    """Print the settings block that ailsa run hooks install would merge."""
    from ailsa.record.hooksettings import build_settings

    click.echo(json.dumps(build_settings(sys.executable), indent=2, sort_keys=True))


@hooks_group.command("install")
@_SETTINGS_OPTION
def hooks_install(settings_path: Path | None) -> None:
    """Merge the recording hooks into the settings file (a backup is kept)."""
    from ailsa.record.hooksettings import HOOK_EVENTS, install

    target = _settings_target(settings_path)
    existed = target.exists()
    try:
        backup = install(target)
    except (OSError, ValueError) as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(1) from None
    if existed and backup is None:
        click.echo(f"already installed in {target}")
        return
    if backup is not None:
        click.echo(f"backup: {backup}")
    click.echo(f"installed {len(HOOK_EVENTS)} hook events in {target}")


@hooks_group.command("uninstall")
@_SETTINGS_OPTION
def hooks_uninstall(settings_path: Path | None) -> None:
    """Remove only the ailsa recording hooks from the settings file."""
    from ailsa.record.hooksettings import uninstall

    target = _settings_target(settings_path)
    try:
        removed = uninstall(target)
    except (OSError, ValueError) as exc:
        click.echo(f"ailsa: {exc}", err=True)
        raise SystemExit(1) from None
    click.echo(f"removed {removed} hook handlers from {target}")


@run.command("index")
@click.option("--rebuild", is_flag=True, help="Rescan the workspace first.")
@_format_option
def index_cmd(rebuild: bool, fmt: str) -> None:
    """List the runs of the workspace (inside an active run: only that run)."""
    from ailsa.record.events import FINISHED
    from ailsa.record.resolve import find_active_run
    from ailsa.record.runinit import read_index, rebuild_index
    from ailsa.record.workspace import workspace_root

    root = workspace_root(create=True)
    runs = rebuild_index(root) if rebuild else read_index(root)
    payload: dict[str, Any] = {"workspace": str(root), "runs": runs}
    # An agent inside a run must not learn other runs' names or results from the listing
    # (found 2026-12-17: a blind OpenCode run listed every earlier run of the shared workspace).
    active = find_active_run()
    if active is not None and not (active.run_dir / FINISHED).exists():
        mine = [r for r in runs if r.get("run_id") == active.run_id]
        payload = {"workspace": str(root), "runs": mine, "hidden_runs": len(runs) - len(mine)}
    lines = [
        f"{r.get('run_id')}  {r.get('state')}  {'blind' if r.get('blind') else '-'}"
        for r in payload["runs"]
    ]
    if payload.get("hidden_runs"):
        lines.append(f"({payload['hidden_runs']} other runs hidden while this run is active)")
    _emit(payload, fmt, lines)


_POST_FILES = ("driver.json", "postcheck.json")
# Files that show a case was attempted in a results tree (the runner's or the driver's).
_ATTEMPT_FILES = (*_POST_FILES, "meta.json")
_CASE_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*$")


def _read_cases_file(path: Path) -> list[str]:
    """Case folder names, one per line; blank lines and ``#`` comments are ignored."""
    names: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        name = raw.split("#", 1)[0].strip()
        if not name:
            continue
        if not _CASE_NAME.match(name) or ".." in name:
            raise click.UsageError(f"--cases-file: {name!r} is not a case folder name")
        names.append(name)
    return names


def _safe_stem(*parts: str | None) -> str:
    """A file name stem from folder names: no path separators, no leading dot, no ``..``."""
    cleaned = []
    for part in parts:
        if not part:
            continue
        text = re.sub(r"[^A-Za-z0-9._-]", "_", part).lstrip(".")
        cleaned.append(text.replace("..", "_") or "_")
    return "__".join(cleaned) or "_"


def _no_run_report(case: str, gate: bool, caps: dict[str, int]) -> dict[str, Any]:
    """The report of a case that was expected or attempted but has no run folder."""
    report: dict[str, Any] = {
        "run_id": None,
        "run_folder": None,
        "case": case,
        "errors": {"report": "no run folder"},
    }
    if gate:
        report["gate"] = {"pass": False, "criteria": {}, "missing": ["run"], "caps": caps}
    return report


def _read_post(case_dir: Path) -> dict[str, Any] | None:
    """The post-run evidence of the team driver or the headless runner next to the runs."""
    for name in _POST_FILES:
        try:
            data = json.loads((case_dir / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return None


def _inside_run_folder(target: Path) -> bool:
    here = target.resolve()
    return any(
        (folder / "events.jsonl").exists() or (folder / ".ailsa-run").exists()
        for folder in (here, *here.parents)
    )


@run.command("mechanics")
@_run_option
@click.option(
    "--results",
    type=click.Path(path_type=Path, exists=True, file_okay=False),
    default=None,
    help="Benchmark results tree: <results>/<case>/ailsa-runs/<run>/.",
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=None,
    help="Also write the reports and the table into this folder (never inside a run folder).",
)
@click.option("--gate", is_flag=True, help="Apply the unattended-run criteria; exit 1 on failure.")
@click.option(
    "--flow",
    is_flag=True,
    help="With --gate: also apply the phase-109 workflow criteria (review loop, copies, gate "
    "decisions, no gate stall, no gate errors).",
)
@click.option(
    "--max-nudges",
    type=int,
    default=None,
    help="Driver nudges a gated run may need [default: 0, the strict reading: a nudged run "
    "is a stalled run].",
)
@click.option(
    "--max-resumes",
    type=int,
    default=None,
    help="Automatic resume attempts a gated run may need [default: 0, the strict reading: a "
    "resumed run is a stalled run].",
)
@click.option("--expect-model", default=None, help="Gate: every agent must have run this model.")
@click.option(
    "--cases-file",
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
    default=None,
    help="With --results: the cases that must each have a run (one folder name per line, "
    "# comments). A listed case without a run folder fails the gate.",
)
@_format_option
def mechanics_cmd(
    run_ref: str | None,
    results: Path | None,
    out: Path | None,
    gate: bool,
    flow: bool,
    max_nudges: int | None,
    max_resumes: int | None,
    expect_model: str | None,
    cases_file: Path | None,
    fmt: str,
) -> None:
    """Report how a run executed (team, messages, tool outputs, runtime, tokens) from its record.

    Writes nothing into run folders. Over a results tree, a case that was attempted (driver.json,
    postcheck.json or meta.json) or listed in --cases-file but has no run folder is reported
    and fails the gate, and so does a tree without any run.
    """
    from ailsa.record import mechanics as mech

    if run_ref is None and results is None:
        raise click.UsageError("give --run <run> or --results <results tree>")
    if flow and not gate:
        raise click.UsageError("--flow needs --gate")
    if cases_file is not None and results is None:
        raise click.UsageError("--cases-file needs --results <results tree>")
    expected = _read_cases_file(cases_file) if cases_file is not None else []
    caps = {
        "max_nudges": mech.GATE_MAX_NUDGES if max_nudges is None else max_nudges,
        "max_resumes": mech.GATE_MAX_RESUMES if max_resumes is None else max_resumes,
    }
    if out is not None and _inside_run_folder(out):
        raise click.UsageError(f"--out {out} lies inside a run folder; choose another folder")

    targets: list[tuple[str | None, Path, Path | None]] = []
    no_run: list[str] = []
    if results is not None:
        for events in sorted(results.glob("*/ailsa-runs/*/events.jsonl")):
            found_run = events.parent
            found_case = found_run.parent.parent
            targets.append((found_case.name, found_run, found_case))
        targets.sort(key=lambda t: (t[0] or "", t[1].name))
        attempted = {p.parent.name for n in _ATTEMPT_FILES for p in results.glob(f"*/{n}")}
        no_run = sorted((attempted | set(expected)) - {t[0] for t in targets})
    else:
        one_run = _resolve_run(run_ref)
        one_case = one_run.parent.parent if one_run.parent.name == "ailsa-runs" else None
        targets.append((one_case.name if one_case else None, one_run, one_case))

    reports: list[dict[str, Any]] = []
    for case, run_dir, case_dir in targets:
        try:
            report = mech.mechanics(run_dir, case=case)
        except Exception as exc:  # one broken run never aborts the walk
            report = {
                "run_id": run_dir.name,
                "case": case,
                "errors": {"report": f"{type(exc).__name__}: {exc}"[:300]},
            }
        # The folder name, not the run id from the log, names the --out files.
        report["run_folder"] = run_dir.name
        if gate:
            post = _read_post(case_dir) if case_dir is not None else None
            report["gate"] = mech.team_gate(
                report, post, expect_model=expect_model, flow=flow, **caps
            )
        reports.append(report)
    if results is not None:
        reports += [_no_run_report(case, gate, caps) for case in no_run]
        reports.sort(key=lambda r: (str(r.get("case") or ""), str(r.get("run_id") or "")))
        if not targets:
            click.echo(f"ailsa: no runs found under {results}", err=True)
        if no_run:
            click.echo(f"ailsa: no run folder for: {', '.join(no_run)}", err=True)
    table = mech.sample_table(reports)
    # An empty tree, or a case without a run, is missing evidence: the gate fails.
    failed = gate and (not targets or any(not r["gate"]["pass"] for r in reports))

    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
        for r in reports:
            # Folder names only (the case folder and the run folder found on disk): the run id
            # inside a damaged or tampered record may hold path parts.
            stem = _safe_stem(r.get("case"), r.get("run_folder") or "no-run")
            body = json.dumps(r, indent=2, sort_keys=True, default=str) + "\n"
            (out / f"{stem}.mechanics.json").write_text(body, encoding="utf-8")
            (out / f"{stem}.mechanics.md").write_text(mech.render_markdown(r), encoding="utf-8")
        (out / "table.md").write_text(mech.render_table(table), encoding="utf-8")
        (out / "table.json").write_text(
            json.dumps(table, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8"
        )

    if results is None:
        _emit(reports[0], fmt, mech.render_markdown(reports[0]).splitlines())
    else:
        lines: list[str] = []
        for r in reports:
            lines += mech.render_markdown(r).splitlines() + [""]
        lines += mech.render_table(table).splitlines()
        _emit({"reports": reports, "table": table}, fmt, lines)
    if failed:
        raise SystemExit(1)
