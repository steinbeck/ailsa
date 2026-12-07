---
phase: 109-rework-the-case-workflow
plan: 06
subsystem: testing
tags: [benchmark, draw, test-set, answer-blind]
requires: []
provides:
  - seeded answer-blind draw script for the phase test set
  - private test-set list (8 round datasets + 1 smoke dataset) on vitus
affects: [109-20]
tech-stack:
  added: []
  patterns: [reuse of draw_eval_sample helpers and gitguard]
key-files:
  created:
    - tests/case-benchmark/draw_test_set.py
    - tests/test_draw_test_set.py
  modified: []
key-decisions:
  - "Added a --spike-list argument: spike datasets come first in cases.txt and are removed from the random pool."
  - "The earlier draw log is read only for its exclude lines (they already carry the logcheck exclusions)."
requirements-completed: [FLOW-01]
duration: 15min
completed: 2026-12-07
---

# Phase 109 Plan 06: Private test-set draw Summary

Seeded, answer-blind draw (seed 109) of the phase test set outside the 25-dataset evaluation sample, with the list kept privately on vitus.

## Result

- Script reads only case/mf/experiments from the index and case from the scorecards; outputs refused inside a git work tree or into a used folder; a stratum shortfall exits 2 with no partial output.
- Test run: 26 passed (new tests plus evaluation-sample tests); ruff clean; no dataset numbers in tracked files.
- Draw counts: 66 excluded names, pool 192 (47 small, 87 large). Drawn: 3 spike + 1 small + 4 large = 8 round datasets, plus 1 small smoke dataset.
- Overlap with the evaluation sample: 0. All nine present in Sheldon's case-data folder (checked by folder name only).
- Private files: `~/Dropbox/develop/data/nmrdata/phase109-testset/` (cases.txt, smoke.txt at top level; draw/ holds testset.tsv, seed.txt, draw.log).

## Commits

- e6b0e9d0 test(109-06): failing tests
- e3d01bed feat(109-06): draw script

## Deviations from Plan

None beyond the added `--spike-list` option (needed to place the spike datasets first). Seed 109 worked on the first try; no re-draw.

## Self-Check: PASSED
