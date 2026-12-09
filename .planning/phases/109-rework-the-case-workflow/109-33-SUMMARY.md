---
phase: 109-rework-the-case-workflow
plan: 33
subsystem: record
tags: [mechanics, time-budget, run-record, gap-closure]
requires: ["109-31"]
provides:
  - "termination_reason and time_budget fields in the mechanics report (reported only, no criterion)"
  - "docs/RUN-RECORD.md: Time budget section and the decision on inconclusive closes"
affects: [src/ailsa/record/mechanics.py, docs/RUN-RECORD.md]
key-files:
  modified: [src/ailsa/record/mechanics.py, tests/record/test_mechanics.py, docs/RUN-RECORD.md]
decisions:
  - "An inconclusive close needs no new gate criterion and no required close reason; the report shows the termination reason and the time-budget position instead"
  - "The report reads the limit from the launcher's record only (empty environment passed to the budget reader)"
metrics:
  tasks: 2
  completed: 2026-12-09
---

# Phase 109 Plan 33: time budget in the mechanics report Summary

The mechanics report now carries `termination_reason` (of the valid declaration, capped like the close reason) and `time_budget` = {limit_s, source, settled_by, settled_s, margin_s, closed_s}, computed with the plan 31 reader from the launcher's record only; two markdown rows show them. No gate or flow criterion changed.

## Commits

- 950f1f8f test: failing tests (7 failed first; the key-set guard passed from the start, as intended)
- 7c2860e2 feat: the two fields and markdown rows
- ce663edc refactor: restored original formatting that ruff format had changed in two unrelated places, one inside `team_gate`
- dbae7e81 docs: Time budget section, command line, report fields, inconclusive paragraph

## Verification

tests/record/test_mechanics.py (62), test_run_commands.py and test_budget.py (90): all passed. File-scoped ruff clean. Net diff of mechanics.py against the pre-task state contains only added lines: no hunk inside `team_gate` or `_flow_criteria`; the key-set guard (gate, flow, expect_model) passes. Test with `CASE_RUN_TIME_LIMIT_S` set confirms the environment is not read.

## Deviations from Plan

None in substance. Formatting noise from `ruff format` in the gate function was reverted in its own commit.

## Known Stubs

None.

## Self-Check: PASSED
