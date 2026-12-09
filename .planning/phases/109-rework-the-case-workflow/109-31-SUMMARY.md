---
phase: 109-rework-the-case-workflow
plan: 31
subsystem: record
tags: [time-budget, run-record, cli, gap-closure]
requires: ["109-30"]
provides:
  - "ailsa run budget (read-only time budget of the run)"
  - "budget key and line in ailsa run status"
affects: [src/ailsa/record/budget.py, src/ailsa/cli/run.py]
key-files:
  created: [src/ailsa/record/budget.py, tests/record/test_budget.py]
  modified: [src/ailsa/cli/run.py, tests/record/test_run_commands.py]
decisions:
  - "Limit from the latest launcher run.attempt.started, else CASE_RUN_TIME_LIMIT_S from run.created; non-positive-integer values count as absent"
  - "RESERVE_S 1260 and CLOSING_S 720 fixed from measured run records (basis in the module docstring)"
metrics:
  tasks: 2
  completed: 2026-12-09
---

# Phase 109 Plan 31: time-budget reader Summary

A read-only reader (`ailsa.record.budget`) and the command `ailsa run budget` report the run's limit, its source, elapsed and remaining time, reserve (1260 s), closing time (720 s), stage and the longest solver timeout that still fits; `ailsa run status` carries the same data.

## Commits

- b4ba7789 test: failing tests for the reader (module missing, collection error)
- 6fd7e875 feat: the reader (28 tests green)
- test commit for the command (7 tests failed first: missing `budget` key, missing command), then feat commit adding `ailsa run budget` and the status budget line

TDD order kept in both tasks.

## Verification

tests/record/test_budget.py and tests/record/test_run_commands.py: 90 passed. File-scoped ruff clean. `ailsa run budget` outside a run prints `budget: no limit`, exit 0. gates.py untouched (no "budget" in it). A failing budget read inside `ailsa run status` yields the no-limit result plus `budget_error` rather than failing status.

## Deviations from Plan

None. Full suite, tree-wide ruff and mypy are left to the compute host (plan 34).

## Known Stubs

None.

## Self-Check: PASSED
