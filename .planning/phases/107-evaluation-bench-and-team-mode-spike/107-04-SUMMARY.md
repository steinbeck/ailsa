---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 04
subsystem: evaluation
tags: [eval-sample, stratified-draw, private-data]
requires: []
provides:
  - "tests/case-benchmark/draw_eval_sample.py: deterministic stratified draw, private inputs by argument"
  - "private evaluation sample (25) and spike set (3) outside the repository"
affects: [107-spike plans, phase 110 measurement]
tech-stack:
  added: []
  patterns: ["private inputs by argument", "header lookup of named columns only"]
key-files:
  created:
    - tests/case-benchmark/draw_eval_sample.py
    - tests/test_eval_sample.py
  modified: []
key-decisions:
  - "Scorecard precedence: re-run of baseline, then campaign rest, then paired (first wins); paired contributed 0 rows"
  - "Heavy atoms computed from the molecular formula; eligibility requires HSQC and HMBC named in the experiments text"
requirements-completed: []
duration: ~25min
completed: 2026-11-28
---

# Phase 107 Plan 04: Evaluation sample draw Summary

Seeded, stratified draw script for the private evaluation sample plus the real draw (25 sample datasets, 3 disjoint spike datasets), with the old benchmark's result kept per row as orientation only.

## Tasks

1. Draw script and 20 synthetic-data tests (commit 9f3c2f0). Reads only the columns case, mf, experiments, verdict, matched_rank; refuses answer-bearing columns, output inside a git work tree, and overwriting earlier output. `--check` prints aggregates only.
2. Real draw on vitus into `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/` (files: sample.tsv, spike.tsv, cases.txt, spike-cases.txt, seed.txt, draw.log, draw.stdout). Nothing from this task is tracked.

## Aggregates from `--check`

- Sample rows 25: le20 3 solved + 1 unsolved, 21-25 3+3, 26-30 3+4, ge31 3+5 (12 solved, 13 unsolved; the largest stratum is ge31 with 8).
- Spike rows 3; overlap sample/spike 0; excluded names found in outputs 0; excluded names listed in log 41 (30 from the log check plus 11 explicit).
- NO_RESULT rows among the unsolved: 4 (cap 4); two replacements were needed in the ge31 stratum and are logged.
- Pool after exclusion and eligibility: 220 (4 removed by eligibility, 0 without an old verdict). Rows taken per arm: 102 / 154 / 0. No shortfalls.

## Deviations from Plan

None in substance. Pool is 220 rather than the research estimate of 224 because 4 datasets lack HSQC or HMBC in their experiment text. The eligibility predicate removed far less than half the pool, so no change to the matching was needed. A first run attempt failed on argument parsing in the shell (exclude list not expanded) before writing anything; it was repeated with fresh seeds into the same empty folder.

## Self-Check: PASSED

Script and test files exist, commit 9f3c2f0 exists, private folder holds the six listed files, no private file is tracked.
