"""`ailsa run gate identity|coverage`: who records which verdict (gate 2 inputs, D-12)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from ailsa.cli.run import run
from ailsa.record.log import read_events

from ._fixture_record import RANKING
from .test_finalize import _rank, _solve
from .test_gates import DA_ID, LSD_ID, created, msg, team

IDENT = "[BEGIN] G-IDENT: review candidate 1"


def _setup(
    new_run: tuple[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    *,
    skill: str | None = "ailsa",
    agent: str | None = DA_ID,
) -> Path:
    _, run_dir = new_run
    created(run_dir, skill)
    team(run_dir)
    _solve(run_dir)
    _rank(run_dir)
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    if agent is None:
        monkeypatch.delenv("AILSA_AGENT_ID", raising=False)
    else:
        monkeypatch.setenv("AILSA_AGENT_ID", agent)
    return run_dir


def _gate(*args: str) -> Any:
    return CliRunner().invoke(run, ["gate", *args])


def _of(run_dir: Path, type_: str) -> list[dict[str, Any]]:
    return [e["payload"] for e in read_events(run_dir)["events"] if e["type"] == type_]


def test_da_records_passed(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch)
    res = _gate("identity", "--verdict", "passed", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 0, res.output
    assert "identity verdict recorded: passed for candidate 1 of rk01" in res.output
    (g,) = _of(run_dir, "gate.result")
    assert g["gate"] == "identity" and g["verdict"] == "passed"
    assert g["smiles"] == "CCO" and g["ranking_id"] == "rk01" and g["candidate"] == 1


@pytest.mark.parametrize("verdict", ["passed", "flagged"])
def test_coordinator_cannot_pass(new_run, monkeypatch, verdict) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    res = _gate("identity", "--verdict", verdict, "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 3
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]


def test_specialist_cannot_pass(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent=LSD_ID)
    res = _gate("identity", "--verdict", "passed", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 3
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]


def test_unavailable_with_unanswered_request(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    msg(run_dir, "main", "devil", IDENT)
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 0, res.output
    (g,) = _of(run_dir, "gate.result")
    assert g["verdict"] == "unavailable" and g["smiles"] == "CCO"


def test_unavailable_refused_after_da_reply(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    msg(run_dir, "main", "devil", IDENT)
    msg(run_dir, "devil", "main", "looking at it")
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 3
    assert "replied" in res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]


def test_unavailable_refused_without_request(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 3
    assert "no G-IDENT request" in res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]


def test_da_cannot_record_unavailable(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch)
    msg(run_dir, "main", "devil", IDENT)
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 3


def test_unattributed_warns(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent=None)
    res = _gate("identity", "--verdict", "passed", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 0, res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["passed"]
    assert "gate_unattributed" in [w["code"] for w in _of(run_dir, "warning.raised")]


def test_candidate_not_in_ranking(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch)
    res = _gate("identity", "--verdict", "passed", "--ranking", "rk01", "--candidate", "99")
    assert res.exit_code == 1
    assert _of(run_dir, "gate.result") == []


def test_coverage_by_coordinator(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    res = _gate("coverage", "--verdict", "fail", "--missing", "family B not searched")
    assert res.exit_code == 0, res.output
    (g,) = _of(run_dir, "gate.result")
    assert g["gate"] == "coverage" and g["verdict"] == "fail"
    assert "family B not searched" in str(g["missing"])


def test_coverage_by_specialist_refused(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent=LSD_ID)
    res = _gate("coverage", "--verdict", "pass")
    assert res.exit_code == 3
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]


def test_non_frontier_run_records_without_checks(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, skill=None, agent="main")
    res = _gate("identity", "--verdict", "passed", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 0, res.output
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "2")
    assert res.exit_code == 0, res.output
    res = _gate("coverage", "--verdict", "pass")
    assert res.exit_code == 0, res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["passed", "unavailable", "pass"]
    assert RANKING["candidates"][1]["smiles"]  # fixture sanity


def test_unavailable_holds_when_da_talks_to_others(new_run, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir = _setup(new_run, monkeypatch, agent="main")
    msg(run_dir, "main", "devil", IDENT)
    msg(run_dir, "devil", LSD_ID, "question about the file")
    res = _gate("identity", "--verdict", "unavailable", "--ranking", "rk01", "--candidate", "1")
    assert res.exit_code == 0, res.output
