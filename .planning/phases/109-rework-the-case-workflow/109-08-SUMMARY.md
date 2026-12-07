---
phase: 109-rework-the-case-workflow
plan: 08
subsystem: lsd-cli
tags: [gates, solver-input, devils-advocate, run-record]
requires: ["109-01", "109-02"]
provides:
  - "gate 1: `ailsa lsd run` refuses (exit 3) in frontier runs unless the devil's advocate approved the exact file content"
  - "`ailsa lsd validate --approve [--override-reason]` records a content-bound approval and always writes validation.result"
affects: [109-09, 109-11]
tech-stack:
  added: []
  patterns: ["approval = gate.result keyed to sha256 of the bytes", "re-check against the registered hash closes the TOCTOU race"]
key-files:
  created:
    - tests/test_lsd_run_gate.py
  modified:
    - src/ailsa/cli/lsd.py
    - tests/test_lsd_validate.py
key-decisions:
  - "validation.result.check_ids lists only failed CRITICAL checks, so a clean file has an empty list"
  - "The gate lives in two helpers (_solver_gate before _begin_record, _solver_gate_after after it) rather than inline in lsd_run"
requirements-completed: []
duration: 25min
completed: 2026-12-07
---

# Phase 109 Plan 08: Solver approval gate and DA approval Summary

In frontier runs the solver now starts only on a file whose sha256 the devil's advocate approved through `ailsa lsd validate --approve`; any edit invalidates the approval, and a file changed between check and registration is refused.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 tests (red) | 4222c189 | 9 failing tests of approval and validation.result |
| 1 impl | 1d1d26e2 | `--approve`, `--override-reason`, role rule, validation.result |
| 2 tests (red) | d7b58f8d | 9 failing gate tests |
| 2 impl | e4e26ac9 | gate 1 in lsd run, race check, fail open |

## Verification

- tests/test_lsd_run_gate.py, tests/test_lsd_validate.py, tests/record/test_iterations.py, tests/record/test_remote.py: 111 passed, 1 skipped
- ruff clean on both test files and on the new code in cli/lsd.py (pre-existing ruff findings elsewhere in lsd.py untouched)

## Deviations from Plan

- The plan's acceptance grep expects `approval_for` inside `lsd_run`; it is called in the helper `_solver_gate`, invoked from `lsd_run`. Behaviour is the same.
- "Solver not started" in the race test means the solver process: `begin_solver_run` already wrote `lsd.input.registered` and `solver.started` before the race check can see the registered hash. The test asserts no `solver.finished` and no solution file.
- mypy cannot run on vitus (broken rdkit stubs); type hints written for strict mode but unchecked.

## Known Stubs

None.

## Threat Flags

None. T-109-31 to T-109-34 are handled as planned (hash binding and re-check, role rule, override reason, fail open).

## Self-Check: PASSED

Files tests/test_lsd_run_gate.py, src/ailsa/cli/lsd.py exist; commits 4222c189, 1d1d26e2, e4e26ac9 exist.
