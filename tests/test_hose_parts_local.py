"""Tests for scripts/hose_parts_local.sh with a stub ailsa executable (no generator runs)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

DRIVER = Path(__file__).resolve().parents[1] / "scripts" / "hose_parts_local.sh"

STUB = """#!/bin/bash
echo "$*" >> "$STUB_LOG"
while [ $# -gt 0 ]; do
  case "$1" in
    --db) DB="$2"; shift 2;;
    --log-file) LOG="$2"; shift 2;;
    *) shift;;
  esac
done
if [ -n "${FAIL_DB:-}" ] && [ "$DB" = "$FAIL_DB" ]; then
  exit 4
fi
: > "$DB"
echo "Generation complete: compounds=1, failed=0, shifts=1, total_stats=1" > "$LOG"
exit 0
"""


@pytest.fixture
def work(tmp_path: Path):
    stub = tmp_path / "ailsa"
    stub.write_text(STUB)
    stub.chmod(0o755)
    lines = []
    for i, variant in enumerate(["all", "ok", "all"]):
        sdf = tmp_path / f"p{i}.sdf"
        sdf.write_text("$$$$\n")
        lines.append(f"{sdf} {tmp_path / 'out' / f'p{i}.db'} {variant}\n")
    tasks = tmp_path / "tasks.txt"
    tasks.write_text("".join(lines))
    return tmp_path, stub, tasks


def _run(work, **env_extra):
    tmp, stub, tasks = work
    env = {
        **os.environ,
        "TASKS": str(tasks),
        "JOBS": "2",
        "AILSA_BIN": str(stub),
        "STATUS_FILE": str(tmp / "STATUS"),
        "LABEL": "T",
        "STUB_LOG": str(tmp / "stub.log"),
        **env_extra,
    }
    return subprocess.run(["bash", str(DRIVER)], env=env, capture_output=True, text=True,
                          timeout=30)


def test_parts_all_run(work) -> None:
    tmp, _, _ = work
    r = _run(work)
    assert r.returncode == 0, r.stderr
    for i in range(3):
        assert (tmp / "out" / f"p{i}.db").is_file()
        assert (tmp / "out" / f"p{i}.log").is_file()
        assert (tmp / "out" / f"p{i}.exit").read_text().strip() == "0"
    status = (tmp / "STATUS").read_text().strip().splitlines()
    assert len(status) == 1
    assert status[0].startswith("HOSEPARTS-T exit=0 ok=3 failed=0 ")


def test_parts_arguments(work) -> None:
    tmp, _, _ = work
    _run(work)
    seen = (tmp / "stub.log").read_text().splitlines()
    for i, variant in enumerate(["all", "ok", "all"]):
        base = tmp / "out" / f"p{i}"
        expect = (
            f"database generate-hose-stats --db {base}.db --sdf {tmp / f'p{i}.sdf'} "
            f"--shift-source shiftpred --status-filter {variant} --fresh --chunk-size 10000 "
            f"--log-file {base}.log"
        )
        assert expect in seen


def test_parts_refuse_existing_db(work) -> None:
    tmp, _, _ = work
    (tmp / "out").mkdir()
    existing = tmp / "out" / "p1.db"
    existing.write_text("keep")
    r = _run(work)
    assert r.returncode == 1
    assert (tmp / "out" / "p1.exit").read_text().strip() == "3"
    assert existing.read_text() == "keep"
    assert "exit=1" in (tmp / "STATUS").read_text()


def test_parts_failure_surfaces(work) -> None:
    tmp, _, _ = work
    r = _run(work, FAIL_DB=str(tmp / "out" / "p2.db"))
    assert r.returncode != 0
    assert (tmp / "out" / "p2.exit").read_text().strip() == "4"
    assert "exit=1 ok=2 failed=1" in (tmp / "STATUS").read_text()


def test_parts_skip_comments_and_blank_lines(work) -> None:
    tmp, _, tasks = work
    lines = tasks.read_text().splitlines()
    tasks.write_text("# part list\n" + lines[0] + "  \n\n   \n" + "\n".join(lines[1:])
                     + "\n  # trailing comment\n")
    r = _run(work)
    assert r.returncode == 0, r.stderr
    assert "ok=3 failed=0" in (tmp / "STATUS").read_text()
    assert len((tmp / "stub.log").read_text().splitlines()) == 3


def test_parts_refuse_malformed_line(work) -> None:
    tmp, _, tasks = work
    tasks.write_text(tasks.read_text() + f"{tmp / 'p9.sdf'} {tmp / 'out' / 'p9.db'}\n")
    r = _run(work)
    assert r.returncode == 2
    assert "three fields" in r.stderr
    assert not (tmp / "stub.log").exists()  # nothing ran


def test_parts_requires_env(work) -> None:
    tmp, stub, _ = work
    env = {k: v for k, v in os.environ.items() if k != "TASKS"}
    env.update(JOBS="1", AILSA_BIN=str(stub), STATUS_FILE=str(tmp / "S"), LABEL="T")
    r = subprocess.run(["bash", str(DRIVER)], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 2
