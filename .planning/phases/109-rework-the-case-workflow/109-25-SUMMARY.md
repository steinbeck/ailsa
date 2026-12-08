---
phase: 109-rework-the-case-workflow
plan: 25
subsystem: record
tags: [lsd, solver, wait, run-record]
requires: [109-22]
provides:
  - "ailsa lsd wait: bounded read-only wait for solver rounds"
  - "solver pid in the solver.started event; start line of ailsa lsd run"
affects: [lsd-engineer agent text (plan using the wait)]
key-files:
  created: [src/ailsa/record/solverwait.py, tests/test_lsd_wait.py]
  modified: [src/ailsa/record/lsdrec.py, src/ailsa/cli/lsd.py]
key-decisions:
  - "A round already ended without solver.finished at call time is reported once (ended-unrecorded) instead of being ignored"
  - "run_event.json needs no change: it does not constrain the solver.started payload"
requirements-completed: [FLOW-01]
duration: 20min
completed: 2026-12-08
---

# Phase 109 Plan 25: Solver wait command Summary

`ailsa lsd wait` blocks up to `--max-wait` (default 100 s, 1..570) until running solver rounds have a `solver.finished` event, and reports per round elapsed time, the round's own limit, whether past it, process liveness on this host, and outcome and count on finish. It judges nothing and writes nothing.

## Tasks
1. Wait core (`wait_for_solver`, injectable clock/sleep/liveness) and `pid` in `solver.started` — 3e0345c2
2. `ailsa lsd wait` CLI (text/json, exit 1 for no run, unknown iteration or unreadable record) and the `Solver round itNN started (...)` stderr line in `ailsa lsd run` — 004bec8c

## Verification
tests/test_lsd_wait.py (19 tests, about 6 s, including a background-solve integration with the fake LSD that exercises the grace path), tests/record/test_iterations.py, test_schemas.py, tests/test_lsd_run_gate.py, tests/record/test_gate_coordinator.py all pass. Ruff is clean on the new and changed lines (14 pre-existing findings elsewhere in cli/lsd.py left alone). `solverwait.py` has no append_event/log_session. Gate 3 deny list unchanged (test asserts `("lsd","wait")` is not in it). mypy not run (cannot on vitus).

## Deviations from Plan
- Implementation was written before the tests in task 1 (TDD order not followed strictly); tests were then run and a real defect found and fixed (a round already dead at call time was not reported).
- run_event.json: no change needed for the pid field.

## Self-Check: PASSED
