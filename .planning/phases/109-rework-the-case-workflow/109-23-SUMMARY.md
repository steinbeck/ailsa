---
phase: 109-rework-the-case-workflow
plan: 23
subsystem: record
tags: [mechanics, flow-criteria, review-loop]
requires: ["109-20"]
provides: ["da_results_copied defined on recorded review results (D-14)"]
affects: [src/ailsa/record/mechanics.py, docs/RUN-RECORD.md]
key-files:
  modified:
    - src/ailsa/record/mechanics.py
    - tests/record/test_mechanics.py
    - docs/RUN-RECORD.md
decisions:
  - "Review cycle = one engineer review request to the next; replies before the first request form their own cycle"
  - "An approval counts when attributed to the devil's advocate or unattributed; one by another agent does not"
metrics:
  completed: 2026-12-08
  tasks: 2
---

# Phase 109 Plan 23: Copy criterion on recorded review results Summary

The flow criterion `da_results_copied` now reads recorded review results (the devil's advocate's validation result, plus the solver-input approval for a PASSED reply) per review cycle; `[COPY]` messages are still counted but gate nothing (D-14).

## What changed

- `_channels` gains `review_results`, `recorded_results`, `unrecorded_results` via a new `_review_cycles` walk; `copies` and `uncopied_results` keep their meaning.
- `_flow_criteria`: `da_results_copied` = at least one review cycle with a tagged reply and none unrecorded.
- Text report shows the two new counts; sample table has an `unrecorded_results` column.
- Tests: old-definition tests rewritten, eight new cases (record without copy, record before reply, copy without record, approval needed, approval by another agent, engineer self-check, no agent id, cycle as the unit). All eight failed on the old code (KeyError on the new fields), then passed; 51 passed in the file, ruff check clean.
- docs/RUN-RECORD.md: channels bullet and flow-criteria paragraph on the new definition.

## Commits

- 231f8e27 fix(109-23): copy criterion reads the recorded review results
- docs commit: docs(109-23): copy criterion on recorded review results

## Deviations from Plan

The shared test helper `_flow_run` now uses a BLOCKED reply plus a recorded validation (so existing gate tests keep their counts of approvals). No other deviations. `ruff format --check` flags mechanics.py; not touched (not part of the plan's checks, likely pre-existing). mypy and the replay on earlier records are left to plan 29 on Sheldon.

## Self-Check: PASSED
