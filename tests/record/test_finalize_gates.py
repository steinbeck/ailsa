"""Gate 2: `ailsa run finalize` only after the identity review and, where needed, coverage PASS."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from ailsa.cli.run import run
from ailsa.record.log import read_events

from .test_finalize import _rank, _solve
from .test_gates import DA_ID, created, decide, msg, team

IDENT = "[BEGIN] G-IDENT: review candidate 1"
CAVEAT = "Identity review unavailable: the devil's advocate did not answer the G-IDENT request."


def _args(outcome: str = "proposal", candidate: int = 1) -> list[str]:
    args = ["finalize", "--outcome", outcome, "--termination-reason", "done"]
    if outcome in ("proposal", "proposal_under_determined"):
        args += ["--ranking", "latest", "--candidate", str(candidate), "--confidence", "medium"]
    return args


@pytest.fixture
def frontier(new_run, monkeypatch) -> Path:  # type: ignore[no-untyped-def]
    _, run_dir = new_run
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    created(run_dir, "ailsa")
    team(run_dir)
    _solve(run_dir)
    _rank(run_dir)
    return run_dir


def _fin(*args: str) -> Any:
    return CliRunner().invoke(run, list(args))


def _of(run_dir: Path, type_: str) -> list[dict[str, Any]]:
    return [e["payload"] for e in read_events(run_dir)["events"] if e["type"] == type_]


def _types(run_dir: Path) -> list[str]:
    return [e["type"] for e in read_events(run_dir)["events"]]


def _verdict(run_dir: Path, verdict: str, smiles: str = "CCO", ranking: str = "rk01") -> None:
    decide(
        run_dir,
        "identity",
        verdict,
        agent=DA_ID,
        smiles=smiles,
        ranking_id=ranking,
        candidate=1,
    )


def test_passed_declares_and_records_gate(frontier: Path) -> None:
    _verdict(frontier, "passed")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output
    types = _types(frontier)
    assert types.index("final.declared") > max(
        i for i, e in enumerate(read_events(frontier)["events"])
        if e["type"] == "gate.result" and e["payload"]["gate"] == "final-checks"
    )
    final = [g for g in _of(frontier, "gate.result") if g["gate"] == "final-checks"]
    assert final[-1]["verdict"] == "passed" and final[-1]["identity"] == "passed"


def test_flagged_is_advisory(frontier: Path) -> None:
    _verdict(frontier, "flagged")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output
    assert "final.declared" in _types(frontier)


def test_no_verdict_refused(frontier: Path) -> None:
    res = _fin(*_args())
    assert res.exit_code == 3
    assert "final-checks refused: no identity review recorded for candidate 1" in res.output
    assert "final.declared" not in _types(frontier)
    last = _of(frontier, "gate.result")[-1]
    assert last["gate"] == "final-checks" and last["verdict"] == "refused"


def test_verdict_for_another_structure_refused(frontier: Path) -> None:
    _verdict(frontier, "passed", smiles="CC(C)O")
    res = _fin(*_args(candidate=1))
    assert res.exit_code == 3
    assert "final.declared" not in _types(frontier)


def test_verdict_on_earlier_ranking_accepted(frontier: Path) -> None:
    _verdict(frontier, "passed", ranking="rk00")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output


def test_unavailable_with_evidence_declares_with_caveat(frontier: Path) -> None:
    msg(frontier, "main", "devil", IDENT)
    decide(frontier, "identity", "unavailable", agent="main", smiles="CCO", ranking_id="rk01")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output
    decl = json.loads((frontier / "final" / "declaration.1.json").read_text())
    assert CAVEAT in decl["caveats"]
    assert "identity_review_unavailable" in [w["code"] for w in _of(frontier, "warning.raised")]


def test_unavailable_refused_when_da_replied(frontier: Path) -> None:
    msg(frontier, "main", "devil", IDENT)
    decide(frontier, "identity", "unavailable", agent="main", smiles="CCO", ranking_id="rk01")
    msg(frontier, "devil", "main", "working on it")
    res = _fin(*_args())
    assert res.exit_code == 3
    assert "not on record with evidence" in res.output
    assert "final.declared" not in _types(frontier)


def test_multiplicity_ambiguous_needs_coverage(frontier: Path) -> None:
    _verdict(frontier, "passed")
    msg(frontier, "lsd-engineer", "main", "[MULTIPLICITY-AMBIGUOUS] carbon 12")
    res = _fin(*_args())
    assert res.exit_code == 3
    assert "coverage" in res.output
    assert "final.declared" not in _types(frontier)


def test_coverage_fail_refused_then_pass_declares(frontier: Path) -> None:
    _verdict(frontier, "passed")
    msg(frontier, "lsd-engineer", "main", "[MULTIPLICITY-AMBIGUOUS] carbon 12")
    decide(frontier, "coverage", "fail", agent="main", missing=["family B"])
    assert _fin(*_args()).exit_code == 3
    decide(frontier, "coverage", "pass", agent="main", missing=[])
    res = _fin(*_args())
    assert res.exit_code == 0, res.output


@pytest.mark.parametrize("outcome", ["inconclusive", "handed_to_human", "no_structure_fits"])
def test_other_outcomes_unaffected(frontier: Path, outcome: str) -> None:
    res = _fin(*_args(outcome))
    assert res.exit_code == 0, res.output


def test_non_frontier_run_unaffected(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _, run_dir = new_run
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    created(run_dir, None)
    _solve(run_dir)
    _rank(run_dir)
    res = _fin(*_args())
    assert res.exit_code == 0, res.output


def test_withdraw_unaffected(frontier: Path) -> None:
    _verdict(frontier, "passed")
    assert _fin(*_args()).exit_code == 0
    decide(frontier, "identity", "refused", agent=DA_ID, smiles="CCO")  # noise
    res = _fin("finalize", "--withdraw", "--reason", "changed my mind")
    assert res.exit_code == 0, res.output


def test_other_errors_keep_exit_one(frontier: Path) -> None:
    res = _fin("finalize", "--outcome", "proposal", "--ranking", "latest", "--candidate", "9")
    assert res.exit_code == 1


def test_refused_identity_attempt_is_no_review(frontier: Path) -> None:
    decide(frontier, "identity", "refused", agent="main", smiles="CCO", missing="not the DA")
    res = _fin(*_args())
    assert res.exit_code == 3
    assert "no identity review recorded" in res.output
    assert "final.declared" not in _types(frontier)


def test_refused_identity_attempt_after_pass_keeps_pass(frontier: Path) -> None:
    _verdict(frontier, "passed")
    decide(frontier, "identity", "refused", agent="main", smiles="CCO", missing="not the DA")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output


def test_stray_refused_coverage_after_pass_does_not_block(frontier: Path) -> None:
    _verdict(frontier, "passed")
    msg(frontier, "main", "devil", "x [MULTIPLICITY-AMBIGUOUS]")
    decide(frontier, "coverage", "pass", agent="main", missing=[])
    decide(frontier, "coverage", "refused", agent="main", missing="stray")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output


def test_unavailable_holds_when_da_only_copied(frontier: Path) -> None:
    msg(frontier, "main", "devil", IDENT)
    decide(frontier, "identity", "unavailable", agent="main", smiles="CCO", ranking_id="rk01")
    msg(frontier, "devil", "main", "[COPY] [G-IDENT-PASSED] fine")
    res = _fin(*_args())
    assert res.exit_code == 0, res.output
