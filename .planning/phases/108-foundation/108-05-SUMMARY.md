---
phase: 108-foundation
plan: 05
subsystem: processing-and-tests
tags: [peak-picking, nmrglue, tests, hosegen]
requires: []
provides:
  - "PeakPicker2D returns zero peaks (no IndexError) when nothing exceeds the threshold; pick 2d/hsqc/hmbc report 'no peaks above threshold'"
  - "tests/conftest.py requires_hosegen skip marker, applied to the 42 hosegen-dependent tests"
affects: [108-11 final gate]
tech-stack:
  added: []
  patterns: ["narrow guard for the exact nothing-to-pick case, other errors propagate", "skip marker only on tests proven to need the optional dependency"]
key-files:
  created: []
  modified:
    - src/ailsa/processing/peak_picker_2d.py
    - src/ailsa/cli/pick.py
    - tests/test_peak_picker_2d.py
    - tests/test_cli_pick.py
    - tests/conftest.py
    - tests/test_ranking.py
    - tests/test_prediction.py
    - tests/test_ranking_assigned.py
key-decisions:
  - "_pick_table uses nmrglue's own operators (data > pthres, data < nthres); IndexError is not caught broadly"
  - "Empty result is exit 0 with count 0 and message 'no peaks above threshold' in JSON; reader errors still fail non-zero"
requirements-completed: [FOUND-04]
duration: 20min
completed: 2026-11-29
---

# Phase 108 Plan 05: Empty 2D picks and hosegen test skips Summary

The 2D picker now reports "no peaks" honestly instead of crashing, and tests that need hosegen skip cleanly when it is absent. Both folded todos are closed under `.planning/todos/completed/`.

## What changed

- `_pick_table` in `peak_picker_2d.py` wraps both `ng.peakpick.pick` calls with unchanged kwargs. It returns `[]` when no point lies beyond the active threshold. `pick 2d`, `pick hsqc` and `pick hmbc` print a "No peaks above threshold" line in text mode and add `"message": "no peaks above threshold"` (count 0, peaks `[]`) in JSON, exit 0. Recording is unchanged.
- `requires_hosegen` in `tests/conftest.py`, applied (per class where all tests failed, per test otherwise) to the 42 tests that failed with hosegen blocked via a scratch `sitecustomize.py`.

## Verification

- `test_peak_picker_2d.py` + `test_cli_pick.py`: 48 passed (about 8 s).
- Three ranking/prediction files with hosegen blocked: 73 passed, 42 skipped, 0 failed. With hosegen: 115 passed, 0 skipped (the marked tests ran).
- ruff: no new findings; the pre-existing ones (E501, unused imports, import order) are unchanged (same 23 in the three test files before and after).
- The whole-suite sweep without hosegen is left to the Sheldon gate in plan 108-11.

## Deviations from Plan

None - plan executed as written. The empty-spectrum CLI test uses an all-zero spectrum (the fraction-of-max threshold is then 0 and nothing is above it); the library tests use random noise with a huge SNR floor.

## Commits

- 0ea2b02 fix(108-05): 2D picker reports zero peaks instead of IndexError
- 703746e test(108-05): skip hosegen-dependent tests cleanly when hosegen is missing

## Self-Check: PASSED
