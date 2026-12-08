---
phase: 109-rework-the-case-workflow
plan: 26
subsystem: record
tags: [validate, review-record, docs]
requires: ["109-22", "109-23", "109-25"]
provides:
  - "validation.result carries the reviewer's role and an unreadable verdict"
  - "progress-log line names the reviewer"
  - "RUN-RECORD.md documents corrected gates and ailsa lsd wait"
affects: [skill texts quoting the validation line]
key-files:
  modified:
    - src/ailsa/cli/lsd.py
    - src/ailsa/record/render.py
    - tests/test_lsd_validate.py
    - tests/record/test_render.py
    - docs/RUN-RECORD.md
key-decisions:
  - "Role lookup failure records without role, never changes the exit code"
requirements-completed: [FLOW-01]
completed: 2026-12-08
---

# Phase 109 Plan 26: Reviews recorded with role Summary

Every `ailsa lsd validate` in a run now leaves a `validation.result` with the caller's `role`; an unreadable or non-LSD file records verdict `unreadable` (exit 2 unchanged, no approval). The rendered line reads `Validation by ailsa lsd validate (devils-advocate): critical (<ids>)`; without a role it is unchanged.

## Tasks
1. Role and unreadable verdict, render line - 2afd3c5d
2. docs/RUN-RECORD.md: gate semantics, solver wait, reviewer role - see docs(109-26) commit

## Verification
test_lsd_validate, test_render, test_lsd_run_gate, test_gate_coordinator pass (115 tests); ruff clean on changed test and render files (14 pre-existing findings in cli/lsd.py untouched). Doc greps pass, no dataset numbers.

## Deviations from Plan
Render change was made before the render test was written, so that test did not fail first; the four validate-side tests failed before the change and pass after. mypy not run (vitus).

## Self-Check: PASSED
