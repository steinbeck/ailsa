"""Gate 3 and the alternate solver entries, through the real dispatcher with stand-in commands."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import click
import pytest
from click.testing import CliRunner

from ailsa.cli.main import cli
from ailsa.record import resolve
from ailsa.record.log import read_events
from ailsa.record.render import render_progress

from .test_gates import DA_ID, LSD_ID, created, team

RAN: list[str] = []


def _group(name: str, subs: tuple[str, ...]) -> click.Group:
    @click.group(name)
    def grp() -> None:
        pass

    for sub in subs:

        def body(_n: str = f"{name} {sub}") -> None:
            RAN.append(_n)
            click.echo("ran")

        grp.add_command(click.Command(sub, callback=body), sub)
    return grp


STANDINS = {
    "lsd": ("run", "rank", "validate"),
    "pick": ("1d", "2d", "hsqc", "hmbc"),
    "case": ("solve", "setup", "rank"),
    "pylsd": ("run",),
    "detect": ("hybridisation",),
}


@pytest.fixture(autouse=True)
def _standins() -> Iterator[None]:
    resolve._warned = False
    RAN.clear()
    saved: dict[str, Any] = {k: cli._loaded.get(k) for k in STANDINS}
    for name, subs in STANDINS.items():
        cli._loaded[name] = _group(name, subs)
    yield
    for name, old in saved.items():
        if old is None:
            cli._loaded.pop(name, None)
        else:
            cli._loaded[name] = old


def _run_dir(new_run: tuple[str, Path], skill: str | None) -> Path:
    _, run_dir = new_run
    created(run_dir, skill)
    team(run_dir)
    return run_dir


def _go(run_dir: Path, monkeypatch: pytest.MonkeyPatch, agent: str | None, args: list[str]) -> Any:
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    if agent is None:
        monkeypatch.delenv("AILSA_AGENT_ID", raising=False)
    else:
        monkeypatch.setenv("AILSA_AGENT_ID", agent)
    return CliRunner().invoke(cli, args)


def _events(run_dir: Path, type_: str) -> list[dict[str, Any]]:
    return [e for e in read_events(run_dir)["events"] if e["type"] == type_]


@pytest.mark.parametrize(
    "args",
    [["lsd", "rank"], ["pick", "1d"], ["lsd", "run"], ["case", "solve"], ["pick", "hmbc"]],
)
def test_coordinator_refused(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    result = _go(run_dir, monkeypatch, "main", args)
    assert result.exit_code == 3
    assert RAN == []
    if args != ["case", "solve"]:
        assert "coordinator refused" in result.stderr
    gate = _events(run_dir, "gate.result")[-1]["payload"]
    assert gate["verdict"] == "refused"
    assert _events(run_dir, "tool.invoked")[-1]["payload"]["exit_code"] == 3


def test_coordinator_gate_event(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    _go(run_dir, monkeypatch, "main", ["lsd", "rank"])
    payload = _events(run_dir, "gate.result")[-1]["payload"]
    assert payload["gate"] == "coordinator" and payload["verdict"] == "refused"
    assert "specialist" in payload["missing"]


@pytest.mark.parametrize("args", [["lsd", "validate"], ["detect", "hybridisation"]])
def test_coordinator_other_commands_pass(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    result = _go(run_dir, monkeypatch, "main", args)
    assert result.exit_code == 0 and RAN == [" ".join(args)]
    assert _events(run_dir, "gate.result") == []


def test_specialist_passes_dispatcher(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    assert _go(run_dir, monkeypatch, LSD_ID, ["lsd", "run"]).exit_code == 0
    assert _go(run_dir, monkeypatch, LSD_ID, ["pick", "2d"]).exit_code == 0
    assert RAN == ["lsd run", "pick 2d"]
    assert _events(run_dir, "gate.result") == []


@pytest.mark.parametrize("agent", [LSD_ID, DA_ID, "main", None])
@pytest.mark.parametrize("args", [["pylsd", "run"], ["case", "solve"]])
def test_alternate_solver_entries_refused_for_everyone(
    workspace: Path,
    new_run: tuple[str, Path],
    monkeypatch: pytest.MonkeyPatch,
    agent: str | None,
    args: list[str],
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    result = _go(run_dir, monkeypatch, agent, args)
    assert result.exit_code == 3 and RAN == []
    assert "solver-input refused" in result.stderr
    assert _events(run_dir, "gate.result")[-1]["payload"]["gate"] == "solver-input"


def test_unattributed_passes(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = _run_dir(new_run, "ailsa")
    result = _go(run_dir, monkeypatch, None, ["lsd", "rank"])
    assert result.exit_code == 0 and RAN == ["lsd rank"]
    assert _events(run_dir, "gate.result") == []


@pytest.mark.parametrize("args", [["lsd", "rank"], ["pylsd", "run"], ["case", "solve"]])
def test_non_frontier_run_unchanged(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    run_dir = _run_dir(new_run, "ailsa-lite")
    result = _go(run_dir, monkeypatch, "main", args)
    assert result.exit_code == 0 and RAN == [" ".join(args)]
    assert _events(run_dir, "gate.result") == []


def test_outside_a_run_nothing_changes(
    workspace: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AILSA_RUN_DIR", raising=False)
    monkeypatch.setenv("AILSA_AGENT_ID", "main")
    result = CliRunner().invoke(cli, ["lsd", "rank"])
    assert result.exit_code == 0 and RAN == ["lsd rank"]
    assert not list(workspace.glob("*/events.jsonl"))


def test_gate_lines_render(workspace: Path, new_run: tuple[str, Path]) -> None:
    from ailsa.record.log import append_event

    _, run_dir = new_run
    tool = {"kind": "tool", "name": "ailsa gate"}
    append_event(
        run_dir, "gate.result", {"gate": "coordinator", "verdict": "refused"}, actor=tool
    )
    append_event(
        run_dir,
        "validation.result",
        {
            "validator": "ailsa lsd validate",
            "verdict": "critical",
            "checks": [],
            "check_ids": "C3,C5",
        },
        actor=tool,
    )
    text = render_progress({}, read_events(run_dir)["events"])
    assert "Gate coordinator: refused" in text
    assert "Validation by ailsa lsd validate: critical (C3,C5)" in text


def test_gated_groups_take_no_group_level_options() -> None:
    """The dispatcher reads the first two non-dash argv items as the command words.

    That holds only while no gated group takes a group-level option; a future option here must
    force a click-based derivation of the command words.
    """
    from ailsa.cli.case import case
    from ailsa.cli.lsd import lsd
    from ailsa.cli.pick import pick
    from ailsa.cli.pylsd import pylsd

    for grp in (pick, lsd, pylsd, case):
        assert isinstance(grp, click.Group)
        assert grp.params == [], grp.name


def test_option_before_subcommand_is_a_usage_error(
    workspace: Path, new_run: tuple[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    from ailsa.cli.pick import pick

    cli._loaded["pick"] = pick  # the fixture restores the stand-in afterwards
    run_dir = _run_dir(new_run, "ailsa")
    result = _go(run_dir, monkeypatch, "main", ["pick", "--x", "value", "1d"])
    assert result.exit_code == 2
    assert _events(run_dir, "peaks.picked") == []
