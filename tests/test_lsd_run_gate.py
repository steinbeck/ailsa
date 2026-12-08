"""Gate 1: in a frontier run the solver starts only on a file the devil's advocate approved."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from ailsa.cli.lsd import lsd
from ailsa.record import gates, lsdrec
from ailsa.record.fsutil import sha256_bytes
from ailsa.record.log import read_events
from ailsa.record.workspace import create_run_dir

from .record._fake_lsd import install_fake_lsd
from .record._fake_ssh import install_fake_ssh
from .record.test_gates import created, decide, team

LSD_TEXT = """; tiny generic input
MULT 1 C 3 3
MULT 2 C 3 2
MULT 3 O 3 1
"""


def _make(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, skill: str | None = "ailsa"
) -> tuple[Path, Path]:
    ws = tmp_path / "ws"
    monkeypatch.setenv("AILSA_WORKSPACE", str(ws))
    monkeypatch.setenv("AILSA_CONFIG", str(tmp_path / "config.json"))
    for name in ("AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID", "AILSA_AGENT_ID"):
        monkeypatch.delenv(name, raising=False)
    _, run_dir = create_run_dir(ws, "fixture")
    created(run_dir, skill)
    team(run_dir)
    bin_dir = install_fake_lsd(tmp_path / "bin", "solutions", count=3)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    it = run_dir / "agent" / "iteration_01"
    it.mkdir(parents=True)
    (it / "compound.lsd").write_text(LSD_TEXT)
    monkeypatch.chdir(it)
    return run_dir, it


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    return _make(tmp_path, monkeypatch)


def _run(*args: str) -> Any:
    return CliRunner().invoke(lsd, ["run", *args])


def _events(run_dir: Path, type_: str) -> list[dict[str, Any]]:
    return [e["payload"] for e in read_events(run_dir)["events"] if e["type"] == type_]


def _approve(run_dir: Path, text: str = LSD_TEXT) -> str:
    sha = sha256_bytes(text.encode())
    decide(run_dir, "solver-input", "approved", lsd_sha256=sha, path="x")
    return sha


def test_refused_without_approval(env: tuple[Path, Path]) -> None:
    run_dir, _ = env
    res = _run("compound.lsd")
    assert res.exit_code == 3
    sha = sha256_bytes(LSD_TEXT.encode())
    assert "solver-input refused" in res.output and sha[:12] in res.output
    assert "devils-advocate" in res.output
    (g,) = _events(run_dir, "gate.result")
    assert g["verdict"] == "refused" and g["lsd_sha256"] == sha
    assert _events(run_dir, "lsd.input.registered") == []
    assert _events(run_dir, "solver.started") == []


def test_refused_after_edit(env: tuple[Path, Path]) -> None:
    run_dir, it = env
    _approve(run_dir)
    (it / "compound.lsd").write_text(LSD_TEXT + "MULT 4 C 3 0\n")
    res = _run("compound.lsd")
    assert res.exit_code == 3
    assert _events(run_dir, "solver.started") == []


def test_passes_with_approval(env: tuple[Path, Path]) -> None:
    run_dir, _ = env
    sha = _approve(run_dir)
    res = _run("compound.lsd", "--format", "json")
    assert res.exit_code == 0, res.output
    passed = [g for g in _events(run_dir, "gate.result") if g["verdict"] == "passed"]
    assert len(passed) == 1
    g = passed[0]
    assert g["lsd_sha256"] == sha and g["purpose"] == "main" and g["iteration"] == "it01"
    assert g["path"].endswith("compound.lsd")
    assert len(_events(run_dir, "solver.started")) == 1


@pytest.mark.parametrize("purpose", ["control", "diagnostic", "family"])
def test_every_purpose_needs_approval(env: tuple[Path, Path], purpose: str) -> None:
    run_dir, _ = env
    assert _run("compound.lsd", "--purpose", purpose).exit_code == 3
    _approve(run_dir)
    res = _run("compound.lsd", "--purpose", purpose)
    assert res.exit_code == 0, res.output


def test_hash_race_refused(env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    run_dir, it = env
    _approve(run_dir)
    real = lsdrec.begin_solver_run

    def racing(run: Any, **kw: Any) -> Any:
        (it / "compound.lsd").write_text(LSD_TEXT + "MULT 4 C 3 0\n")
        return real(run, **kw)

    monkeypatch.setattr(lsdrec, "begin_solver_run", racing)
    res = _run("compound.lsd")
    assert res.exit_code == 3
    assert "the file changed after the approval check" in res.output
    # the record opens before the check; the solver process itself never ran
    assert _events(run_dir, "solver.finished") == []
    assert not (it / "compound.sol").exists()


def test_host_path_refused_before_ssh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_dir, _ = _make(tmp_path, monkeypatch)
    root = tmp_path / "remote"
    ssh_bin = install_fake_ssh(tmp_path / "sshbin", root)
    monkeypatch.setenv("PATH", f"{ssh_bin}:/usr/bin:/bin")
    res = _run("compound.lsd", "--host", "fakehost")
    assert res.exit_code == 3
    assert not (root / "ssh-calls.log").exists()


def test_non_frontier_run_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_dir, _ = _make(tmp_path, monkeypatch, skill="ailsa-lite")
    res = _run("compound.lsd", "--format", "json")
    assert res.exit_code == 0, res.output
    assert json.loads(res.stdout)["iteration"] == "it01"
    assert _events(run_dir, "gate.result") == []


def test_outside_a_run_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AILSA_WORKSPACE", str(tmp_path / "ws"))
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    bin_dir = install_fake_lsd(tmp_path / "bin", "solutions", count=2)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    work = tmp_path / "work"
    work.mkdir()
    (work / "compound.lsd").write_text(LSD_TEXT)
    monkeypatch.chdir(work)
    res = _run("compound.lsd")
    assert res.exit_code == 0, res.output
    assert "LSD completed successfully" in res.output


def test_gate_read_error_fails_open(
    env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir, _ = env

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("unreadable")

    monkeypatch.setattr(gates, "approval_for", boom)
    res = _run("compound.lsd")
    assert res.exit_code == 0, res.output
    assert "gate_error" in [w["code"] for w in _events(run_dir, "warning.raised")]


def test_rerun_on_unchanged_approved_file(env: tuple[Path, Path]) -> None:
    run_dir, _ = env
    _approve(run_dir)
    assert _run("compound.lsd").exit_code == 0
    res = _run("compound.lsd")
    assert res.exit_code == 0, res.output
    verdicts = [g["verdict"] for g in _events(run_dir, "gate.result")]
    assert verdicts.count("passed") == 2 and "refused" not in verdicts


def _no_record_with_edit(
    monkeypatch: pytest.MonkeyPatch, it: Path, edit: bool
) -> None:
    from ailsa.cli import lsd as lsd_module

    def fake(*_a: Any, **_k: Any) -> tuple[None, None]:
        if edit:
            (it / "compound.lsd").write_text(LSD_TEXT + "MULT 4 C 3 0\n")
        return None, None

    monkeypatch.setattr(lsd_module, "_begin_record", fake)


def test_record_missing_and_file_edited_is_refused(
    env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir, it = env
    _approve(run_dir)
    _no_record_with_edit(monkeypatch, it, edit=True)
    res = _run("compound.lsd")
    assert res.exit_code == 3
    assert "the file changed after the approval check" in res.output
    assert [g for g in _events(run_dir, "gate.result") if g["verdict"] == "passed"] == []


def test_record_missing_and_file_unchanged_passes(
    env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir, it = env
    _approve(run_dir)
    _no_record_with_edit(monkeypatch, it, edit=False)
    res = _run("compound.lsd")
    assert res.exit_code == 0, res.output
    assert len([g for g in _events(run_dir, "gate.result") if g["verdict"] == "passed"]) == 1
