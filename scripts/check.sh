#!/usr/bin/env bash
# The project check: a small LSD example end to end, then the core tests (under a minute): LSD, prediction,
# ranking and skills. Not covered: everything else, e.g. tests/record, tests/nus, tests/readers, the benchmark harness.
#   scripts/check.sh          example + core tests
#   scripts/check.sh --full   example + the whole suite (minutes; run it on a compute host)
# PYTHON=<interpreter> chooses the environment; default: the active one, else ~/.venvs/ailsa-pinned, else .venv here.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"; cd "$root"
[ -d "$HOME/opt/ailsa-bin" ] && export PATH="$HOME/opt/ailsa-bin:$PATH"
if [ -z "${PYTHON:-}" ]; then
  PYTHON=python
  if [ -z "${VIRTUAL_ENV:-}" ]; then
    for candidate in "$HOME/.venvs/ailsa-pinned/bin/python" "$root/.venv/bin/python"; do
      if [ -x "$candidate" ]; then PYTHON="$candidate"; break; fi
    done
  fi
fi
"$PYTHON" -c 'import pytest, rdkit, shiftpred' || {
  echo "check.sh: $PYTHON is no test environment; set it up as in docs/INSTALLATION.md, Option 3" >&2; exit 1; }
export PYTHONPATH="$root/src${PYTHONPATH:+:$PYTHONPATH}"
work="$(mktemp -d)"; trap 'rm -r "$work"' EXIT

echo "== example: 2-butanone from its correlations"
cat > "$work/compound.lsd" <<'LSD'
; 2-butanone, C4H8O (textbook example)
MULT 1 C 2 0 ; 209.3
MULT 2 C 3 2 ; 36.9
MULT 3 C 3 3 ; 29.4
MULT 4 C 3 3 ; 7.9
MULT 5 O 2 0
HSQC 2 2
HSQC 3 3
HSQC 4 4
HMBC 1 2
HMBC 1 3
HMBC 1 4
DUPL 1
EXIT
LSD
ailsa() { "$PYTHON" -c 'from ailsa.cli.main import cli; cli()' "$@"; }
(cd "$work" && ailsa lsd run compound.lsd > /dev/null \
  && ailsa lsd rank solutions.smi --shifts "209.3,36.9,29.4,7.9" --format json > rank.json)
"$PYTHON" - "$work/rank.json" <<'PY'
import json, sys
from rdkit import Chem
top = json.load(open(sys.argv[1]))["solutions"][0]
same = Chem.CanonSmiles(top["smiles"]) == Chem.CanonSmiles("CCC(C)=O")
print(f"rank 1: {top['smiles']}, error {top['mae']} ppm")
sys.exit(0 if same else "example failed: 2-butanone is not at rank 1")
PY

if [ "${1:-}" = --full ]; then
  echo "== whole test suite"; "$PYTHON" -m pytest -q
else
  echo "== core tests"
  "$PYTHON" -m pytest -q tests/test_lsd_runner.py tests/test_lsd_validate.py tests/test_lsd_generator.py \
    tests/test_lsd_form_tolerance.py tests/test_prediction.py tests/test_ranking.py tests/test_skill*.py \
    tests/test_cli_skill.py
fi
echo "== check passed"
