"""Case-insensitive lookup of the molecular-formula file in the benchmark harness.

The compute host compares file names exactly; datasets prepared on macOS often carry
``MolecularFormula.txt``. The tests assert the real name returned by the lookup, so they
also fail with the old code on a case-insensitive file system.
"""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "tests" / "case-benchmark"
START = "# >>> formula-file lookup"
END = "# <<< formula-file lookup"
SCRIPTS = ["blind_case_team.sh", "blind_case_run.sh"]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bcb = _load("blind_case_batch_formula_test", "tests/case-benchmark/blind_case_batch.py")

NAMES = [
    "molecular-formula.txt",
    "molecularformula.txt",
    "MolecularFormula.txt",
    "Molecular-Formula.TXT",
    "molecularFormula.txt",
]


@pytest.mark.parametrize("name", NAMES)
def test_formula_file_returns_real_name(tmp_path, name):
    (tmp_path / name).write_text("C2H6O\n")
    found = bcb.formula_file(tmp_path)
    assert found is not None
    assert found.name == name
    assert bcb.has_dataset(tmp_path) is True


def test_hyphenated_name_has_precedence(tmp_path):
    (tmp_path / "MolecularFormula.txt").write_text("C2H6O\n")
    (tmp_path / "molecular-formula.txt").write_text("C2H6O\n")
    assert bcb.formula_file(tmp_path).name == "molecular-formula.txt"


def _empty(p):
    return p


def _only_notes(p):
    (p / "notes.txt").write_text("x\n")
    return p


def _dir_named(p):
    (p / "molecularformula.txt").mkdir()
    return p


def _missing(p):
    return p / "does-not-exist"


@pytest.mark.parametrize("prep", [_empty, _only_notes, _dir_named, _missing])
def test_not_a_dataset(tmp_path, prep):
    d = prep(tmp_path)
    assert bcb.formula_file(d) is None
    assert bcb.has_dataset(d) is False


def _block(script: str) -> str:
    lines = (BENCH / script).read_text().splitlines()
    assert START in lines, f"{script}: marker '{START}' missing"
    assert END in lines, f"{script}: marker '{END}' missing"
    return "\n".join(lines[lines.index(START) + 1:lines.index(END)])


def test_shell_blocks_identical():
    a, b = (_block(s) for s in SCRIPTS)
    assert a.strip()
    assert a == b


def _run_block(script: str, case_dir: Path) -> str:
    code = f'CASE_DIR="{case_dir}"\n{_block(script)}\nprintf \'%s\' "$MF_FILE"\n'
    out = subprocess.run(["bash", "-c", code], capture_output=True, text=True, check=True)
    return out.stdout


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash missing")
@pytest.mark.parametrize("script", SCRIPTS)
def test_shell_finds_mixed_case(tmp_path, script):
    (tmp_path / "MolecularFormula.txt").write_text("C2H6O\n")
    assert Path(_run_block(script, tmp_path)).name == "MolecularFormula.txt"


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash missing")
@pytest.mark.parametrize("script", SCRIPTS)
def test_shell_precedence_and_empty(tmp_path, script):
    assert _run_block(script, tmp_path) == ""
    (tmp_path / "MolecularFormula.txt").write_text("x\n")
    (tmp_path / "molecular-formula.txt").write_text("x\n")
    assert Path(_run_block(script, tmp_path)).name == "molecular-formula.txt"
