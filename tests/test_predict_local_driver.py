"""Tests for scripts/predict_coconut_local.sh with a stub interpreter (shiftpred never runs)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
DRIVER = SCRIPTS / "predict_coconut_local.sh"

STUB = """#!/bin/bash
# stub interpreter: "-I -c <code> <outfile>" writes the model checksum file; otherwise
# it is the predict_bulk call and is logged.
if [ "$1" = "-I" ]; then
  echo "0000  accurate/model.pt" > "${@: -1}"
  exit 0
fi
echo "$*" >> "$STUB_LOG"
if [ -n "${FAIL_PART:-}" ] && [[ "$*" == *"--part $FAIL_PART "* ]]; then
  exit 3
fi
exit 0
"""


@pytest.fixture
def work(tmp_path):
    sp = tmp_path / "sp"
    (sp / "spenv" / "bin").mkdir(parents=True)
    stub = sp / "spenv" / "bin" / "python"
    stub.write_text(STUB)
    stub.chmod(0o755)
    (sp / "shiftpred-v1.2.0" / "scripts").mkdir(parents=True)
    (sp / "shiftpred-v1.2.0" / "scripts" / "predict_bulk.py").write_text("# stub\n")
    return sp, tmp_path


def _run(work, input_name="in.smi", **env_extra):
    sp, tmp = work
    env = {
        **os.environ,
        "AILSA_SP_DIR": str(sp),
        "INPUT": str(tmp / input_name),
        "OUT_PREFIX": str(tmp / "out" / "pred"),
        "NPARTS": "3",
        "JOBS": "2",
        "STUB_LOG": str(tmp / "stub.log"),
    }
    env.update(env_extra)
    env = {k: v for k, v in env.items() if v is not None}
    (tmp / "out").mkdir(exist_ok=True)
    return subprocess.run(
        ["bash", str(DRIVER)], env=env, capture_output=True, text=True, timeout=30
    )


def _exit_code(tmp, i) -> str:
    """Exit code of part i; the file holds '<code> run=<run id>'."""
    code, run = (tmp / "out" / f"pred.part{i}.exit").read_text().split()
    assert run.startswith("run=")
    return code


def test_driver_runs_every_part(work):
    sp, tmp = work
    res = _run(work)
    assert res.returncode == 0, res.stderr
    for i in range(3):
        assert _exit_code(tmp, i) == "0"
    lines = (sp / "STATUS").read_text().splitlines()
    assert len(lines) == 1 and lines[0].startswith("PREDICT exit=0 parts=3 ")
    assert len((tmp / "stub.log").read_text().splitlines()) == 3


def test_driver_smiles_route_has_no_id_field(work):
    _, tmp = work
    assert _run(work).returncode == 0
    log = (tmp / "stub.log").read_text()
    assert "--id-field" not in log
    for i in range(3):
        assert f"--part {i} --nparts 3" in log
    assert "--tier accurate" in log and "--threads 1" in log


def test_driver_sdf_route_has_id_field(work):
    _, tmp = work
    assert _run(work, input_name="in.sdf").returncode == 0
    assert "--id-field SMILES_ID" in (tmp / "stub.log").read_text()


def test_driver_parts_subset(work):
    _, tmp = work
    assert _run(work, PARTS="1").returncode == 0
    assert (tmp / "out" / "pred.part1.exit").exists()
    assert not (tmp / "out" / "pred.part0.exit").exists()
    assert not (tmp / "out" / "pred.part2.exit").exists()


def test_driver_failure_reported(work):
    sp, tmp = work
    res = _run(work, FAIL_PART="2")
    assert res.returncode != 0
    assert _exit_code(tmp, 2) != "0"
    assert _exit_code(tmp, 0) == "0"
    assert "exit=1" in (sp / "STATUS").read_text()


def test_driver_requires_env(work):
    res = _run(work, NPARTS=None)
    assert res.returncode == 2
    assert "NPARTS" in res.stderr


@pytest.mark.parametrize("env", [{"JOBS": "0"}, {"JOBS": "x"}, {"NPARTS": "-1"},
                                 {"PARTS": "1 a"}])
def test_driver_validates_numbers(work, env):
    res = _run(work, **env)
    assert res.returncode == 2
    assert not (work[1] / "stub.log").exists()


def test_driver_refuses_to_overwrite_earlier_output(work):
    sp, tmp = work
    assert _run(work).returncode == 0
    res = _run(work)
    assert res.returncode == 3
    assert "refusing to overwrite" in res.stderr
    assert len((tmp / "stub.log").read_text().splitlines()) == 3  # nothing ran again
    # a retry names its parts and may run
    assert _run(work, PARTS="1").returncode == 0


def test_driver_ignores_stale_exit_files(work):
    """A part whose run never wrote its exit file is failed, whatever an earlier run left."""
    sp, tmp = work
    (tmp / "out").mkdir(exist_ok=True)
    (tmp / "out" / "pred.part2.exit").write_text("0 run=earlier\n")
    killer = sp / "killer.sbatch"
    killer.write_text('#!/bin/bash\n[ "$SLURM_ARRAY_TASK_ID" = "2" ] && kill -9 "$PPID"\n'
                      "exit 0\n")
    res = _run(work, PARTS="2", SBATCH_FILE=str(killer))
    assert res.returncode == 1
    assert "failed=2" in (sp / "STATUS").read_text()


def test_scripts_parse():
    for name in ("predict_coconut_local.sh", "draco_predict_coconut.sbatch",
                 "draco_merge_shifts.sbatch"):
        assert subprocess.run(["bash", "-n", str(SCRIPTS / name)]).returncode == 0
