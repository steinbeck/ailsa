"""Tests of the interactive team runner and its tmux driver (fakes only, no real tmux/claude)."""

from __future__ import annotations

import json
import os
import pty
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "tests" / "case-benchmark"
TEAM_SH = BENCH / "blind_case_team.sh"

needs_bash = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


# --- runner contract -----------------------------------------------------------------------


def test_team_runner_launch_line_and_order() -> None:
    text = TEAM_SH.read_text()
    needles = [
        'run start "$CASE_DIR" --skill ailsa --interactive --blind ',
        '--result-file "$RESULTS_DIR/launch.json"',
        '--harness-bin "$CLAUDE_BIN"',
        '-- --teammate-mode in-process --append-system-prompt "$FENCE"',
        "< /dev/tty &",
    ]
    pos = [text.index(n) for n in needles]
    assert pos == sorted(pos)
    assert 'echo "$LPID" > "$RESULTS_DIR/launcher.pid"' in text
    assert 'wait "$LPID"' in text
    assert os.access(TEAM_SH, os.X_OK)


def test_team_runner_forbidden_text() -> None:
    text = TEAM_SH.read_text()
    for bad in ("--resume-attempts", "--deadline", "HEADLESS EXECUTION", "rm -rf"):
        assert bad not in text
    assert not re.search(r"\bCASE\d+\b", text)
    assert "lucy" not in text.lower()
    assert "UNATTENDED TEAM RUN" in text
    assert "BLIND CASE EVALUATION" in text
    assert '"route":"team"' in text or '"route":"team"' in text.replace("\\", "")


def _run_in_pty(argv: list[str], env: dict[str, str]) -> tuple[int, str]:
    pid, fd = pty.fork()
    if pid == 0:  # child: session leader with a controlling terminal
        try:
            os.execvpe(argv[0], argv, env)
        finally:
            os._exit(127)
    out = b""
    while True:
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    _, status = os.waitpid(pid, 0)
    return os.waitstatus_to_exitcode(status), out.decode(errors="replace")


def _fakes(tmp_path: Path) -> dict[str, Path]:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    claude = bindir / "claude"
    claude.write_text(
        '#!/bin/sh\n[ "$1" = --version ] && { echo "9.9.9 (Claude Code)"; exit 0; }\nexit 1\n'
    )
    claude.chmod(0o755)
    run_dir = tmp_path / "ws" / "run-1"
    (run_dir / "renderings").mkdir(parents=True)
    (run_dir / "renderings" / "final_results.md").write_text("- SMILES: `CCO`\n")
    ailsa = bindir / "ailsa"
    ailsa.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        "a = sys.argv[1:]\n"
        "if a[:2] == ['run', 'start']:\n"
        "    out = a[a.index('--result-file') + 1]\n"
        f"    json.dump({{'run_id': 'r1', 'run_dir': {str(run_dir)!r}, 'exit_code': 0,\n"
        "               'state': 'result_declared', 'attempts': 1, 'reason': None,\n"
        "               'signal': None}, open(out, 'w'))\n"
        "elif a[:2] == ['run', 'status']:\n"
        "    print(json.dumps({'final': {'outcome': 'proposal'}}))\n"
    )
    ailsa.chmod(0o755)
    return {"claude": claude, "ailsa": ailsa}


def _case(tmp_path: Path) -> Path:
    case = tmp_path / "data" / "caseA"
    case.mkdir(parents=True)
    (case / "molecular-formula.txt").write_text("C2H6O\n")
    return case


@needs_bash
def test_team_runner_writes_meta_and_pid(tmp_path: Path) -> None:
    fakes = _fakes(tmp_path)
    case = _case(tmp_path)
    results = tmp_path / "results" / "caseA"
    env = dict(
        os.environ,
        CLAUDE_MODEL="m-test",
        CLAUDE_BIN=str(fakes["claude"]),
        AILSA_BIN=str(fakes["ailsa"]),
        CASE_PROJECT_DIR=str(tmp_path),
    )
    rc, out = _run_in_pty(["bash", str(TEAM_SH), str(case), str(results), "full"], env)
    assert rc == 0, out
    meta = json.loads((results / "meta.json").read_text())
    assert meta["route"] == "team"
    assert meta["model"] == "m-test"
    assert meta["claude_bin"] == str(fakes["claude"])
    assert meta["claude_version"] == "9.9.9 (Claude Code)"
    assert meta["run_id"] == "r1"
    assert meta["run_state"] == "result_declared"
    assert meta["outcome"] == "proposal"
    assert meta["launcher_rc"] == 0
    assert (results / "launcher.pid").read_text().strip().isdigit()
    assert (results / "analysis" / "final_results.md").exists()


@needs_bash
def test_team_runner_refuses_git_worktree(tmp_path: Path) -> None:
    fakes = _fakes(tmp_path)
    case = _case(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, stdin=subprocess.DEVNULL)
    results = repo / "out" / "caseA"
    env = dict(
        os.environ, CLAUDE_MODEL="m-test", CLAUDE_BIN=str(fakes["claude"]),
        AILSA_BIN=str(fakes["ailsa"]),
    )
    rc, _ = _run_in_pty(["bash", str(TEAM_SH), str(case), str(results), "full"], env)
    assert rc == 2
    meta = json.loads((results / "meta.json").read_text())
    assert meta["reason"] == "results_inside_git_worktree"
