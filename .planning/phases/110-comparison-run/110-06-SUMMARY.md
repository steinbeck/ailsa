---
phase: 110-comparison-run
plan: 06
subsystem: measurement
tags: [benchmark, loss-analysis]
requires: [110-05]
provides:
  - loss analysis of every lost dataset and every run without a result (private per-dataset file, aggregate file for the report)
affects: [110-07]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-06-SUMMARY.md
  modified: []
decisions:
  - "Analysis only: no run repeated, nothing in the skill or tools changed (D-09)"
metrics:
  tasks: 2
  completed: 2026-12-15
---

# Phase 110 Plan 06: Loss analysis

Counts and labels only. The per-dataset analysis (`losses.md`) and the aggregate file (`loss-aggregates.md`) are private files in the private comparison folder; this summary repeats the aggregates.

## Loss set (against the corrected old reference)

- Lost in both passes: 0. Lost in one pass: 1. Datasets with a run that ended without a result: 5 (2 such runs in pass 1, 4 in pass 2; the one lost in a single pass is among them). Union: 5 datasets, 10 final runs analysed. No re-run folders exist, so no run falls under "infrastructure twice".

## Method

- Key extraction from the run records ran on Sheldon (one background worker per run, no answer key there, a 3000 s per-file cap in the script); only key lists and top-level record files were pulled to vitus; the comparison with the corrected answer key ran on vitus by importing the grader's functions.
- Timing of the comparison on vitus: 0.9 s for one run, 2.8 s for all ten (under the minute), so it ran in the foreground, one pass at a time; done files for both passes contain 0.
- First attempt (one sequential worker) was too slow for the big solution sets (up to 249114 candidates per round); it was stopped and replaced by ten parallel workers.
- Nothing answer-bearing is on Sheldon: its analysis folder holds the extraction script, the run list, one-row run lists and key outputs.

## Aggregates (10 runs)

| Category | Runs |
|---|---|
| solved (the other pass of the two datasets lost or without result in only one pass) | 2 |
| no result, answer generated | 1 |
| no result, answer not generated | 5 |
| declared wrong candidate, answer not generated | 2 |
| infrastructure twice / declared other / ranked below 1 | 0 |

- By dataset: answer never generated in either pass for 3 datasets (generation limit; in two of them one or more solver outputs could not be read back, so "not generated" means in no ranking and no readable set); generated but not chosen for 1 (ranked first in an older nearest-line ranking, the newer decisive ranking lacked it, declared inconclusive with 46 minutes of budget left); no search run in the losing pass for 1 (setup stage ended the run at minute 22 of 180 on a signal overcount, the other pass solved it).
- Strata of the 5 datasets: up to 20 atoms 0, 21-25 1, 26-30 0, 31 and more 4.
- Endings: 9 declarations, 1 agent close without declaration (conversion of an oversized solution set timed out); none ended by the time limit; 1 run declared inside the closing window (minute 172); 2 declaration texts cite the time budget; the 6 runs without a result ended at about minute 135 on median, with 29 to 51 minutes unused in 5 of them.
- Removed and replaced rules of Phase 109, checked first for every run: the conversion-size rules (removed) match the situation in 4 runs (14 failed conversions of oversized solution sets), plausible for 2 runs that ended without a ranking or on a capped sample, not proven since no run was repeated; the solution-count bands (removed) are context in all 9 runs that ran the solver (cap reached in 6 to 17 rounds); the elimination ceiling, fixed shift-error values, fixed one-bond window, replaced text rules (gates) and the chemist's removed threshold numbers are not implicated in any run. The quality pattern fired in 8 of 9 solver runs on its primary criterion; no note cites a fixed value.
- Kept rules that ended runs (not regressions, repair points for the owner): the ten-iteration cap and the single re-examination cycle (6 runs), declaration against the explicit decisive ranking (1 run).

## Deviations from Plan

- [Rule 3 - blocking] The key extraction ran slowly as one sequential process and was replaced by one worker per run on Sheldon, with a per-file timeout in the script; the outputs were written to a fresh folder. Solver outputs that the converter rejects (input echo only) are counted as "unconverted rounds" in the facts file; they limit what "answer not generated" can claim and are stated in the aggregates.

## Known Stubs

None.

## Self-Check: PASSED
