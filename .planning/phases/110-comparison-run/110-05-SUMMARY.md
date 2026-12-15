---
phase: 110-comparison-run
plan: 05
subsystem: measurement
tags: [benchmark, grading, statistics]
requires: [110-04]
provides:
  - both passes graded on vitus with the answer-key corrections applied
  - all aggregates for the report (bar, variation, pairs, classes, strata, mechanics)
affects: [110-06, 110-07]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-05-SUMMARY.md
  modified: []
decisions:
  - "Bar kept at 20 of 50 (owner 2026-12-14) although the corrected old reference is 13 of 25; 20 lies at the lower edge of the noise range"
metrics:
  tasks: 2
  completed: 2026-12-15
---

# Phase 110 Plan 05: Grading and statistics

Counts and labels only. Scorecards, per-dataset table and aggregates are private under the private data folders.

## Grading

- `grade_blind.py` unchanged, run in the foreground on vitus (50 s estimate, under the minute), one folder at a time; exit code 0 for both, "applied 7 answer-key corrections" in both logs.
- Row counts 25 and 25, equal to the `meta.json` counts; no `UNGRADED` row. No re-run folders exist (both empty).
- Tally pass 1: 19 rank 1, 4 wrong, 2 no result. Pass 2: 19 rank 1, 2 wrong, 4 no result.
- No grader or runner fix was needed.

## Old reference

- Draw-time sample file: 12 rank 1, 13 top 10, 0 rows differing from the 2026-12-02 scorecards (reproduced).
- Corrected after the draw (answer-key correction, owner note 2026-12-14): one sample dataset moves to rank 1, so the old reference is **13 of 25 at rank 1 and 14 in the top 10**; against the 2026-12-02 scorecards exactly one row differs, as expected. All paired statistics use the corrected reference (a corrected copy of the sample file; the draw-time file is untouched). The private statistics script had the 12 / 13 counts asserted; a copy `stats110_v2.py` derives them (self-test ok).

## The bar (D-01)

- H1 = 19, H2 = 19, H1 + H2 = 38 of 50 against 20: **bar met**. Mean 19.0 of 25; Wilson 95 % interval 0.626 to 0.857.
- Top 10: T1 = 19, T2 = 19 (identical to rank 1).
- No result (counted as miss): 2 in pass 1, 4 in pass 2. Rank 1 among runs with a result: 19 of 23 (0.826) and 19 of 21 (0.905).
- Old reference 13 of 25 (bar-derivation noise range lower edge; the bar stays 20).

## Run-to-run variation (D-04)

- Rank 1 and top 10 alike: both 18, one 2, neither 5 (sum 25); agreement 0.92, kappa 0.78; |H1 - H2| = 0.

## Paired with the old results (corrected reference)

- Pass 1: both 13, old only 0, new only 6, neither 6; exact sign test p = 0.031.
- Pass 2: both 12, old only 1, new only 7, neither 5; p = 0.070.
- Classes over the datasets: lost-both 0, lost-one 1, gained-both 6, gained-one 1, kept 12, never 5.
- With the uncorrected (draw-time) old reference, in one line: old 12 / 13; pass 2 p = 0.039; classes lost-both 0, lost-one 1, gained-both 7, gained-one 1, kept 11, never 5.

## Strata (old rank 1 / H1 / H2)

| stratum (heavy atoms) | n | old | H1 | H2 |
|---|---|---|---|---|
| up to 20 | 4 | 3 | 4 | 4 |
| 21-25 | 6 | 4 | 5 | 5 |
| 26-30 | 7 | 3 | 6 | 6 |
| 31 and more | 8 | 3 | 4 | 4 |

## Mechanics (gate per pass)

- 21 of 25 runs pass every criterion in each pass; all 50 runs settled by agent declaration except one agent close; 3 nudges (pass 1) and 4 (pass 2); no infrastructure re-run.
- Median run time 41.7 min (pass 1) and 38.1 min (pass 2); maximum 172 and 151 min; solver starts 353 and 287, passes 351 and 287.

## Cost

Sheldon run hours 25.0 (pass 1) and 22.8 (pass 2); wall time about 56.5 h each, mostly quota holds; 7-day quota 35 % to 64 % in pass 1 and about 64 % to 94 % in pass 2, including the owner's own use. Ceiling raises were owner decisions and do not change the measurement.

## Deviations from Plan

- [Rule 1 - script] The private statistics script asserted old counts of 12 / 13, which the post-draw answer-key correction makes 13 / 14; fixed in a private copy, outputs in new files. No tracked file changed.

## Self-Check: PASSED
