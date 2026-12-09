---
created: 2026-12-05
title: "shiftpred accurate tier: rank 1 drops to rank 2 in three runs"
area: shift-prediction
resolves_phase: 109
files:
  - .planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MEASUREMENT.md
---

## What got worse

Accurate tier loses rank 1 in 4 of 202 runs (13 gained; p 0.049); three of the four go to rank 2, the fourth is the near tie filed separately. With the solvent group one more run drops (5 lost, 14 gained).

## Hypothesis

Rank 2 means a close competitor; shiftpred separates tetrahedral stereoisomers, the old table could not, so formerly tied candidates are now ordered, and the order is not always right.

## Next step

Shiftpred lane question: are the tetrahedral-stereo shift differences larger than the model error on the carbons that decide these cases? Then, if yes, nothing to do; if no, report the margin instead of a single winner.

Per-case rows (private, not in the repo): ~/Dropbox/develop/data/nmrdata/shiftpred-1081/grading/regressions.md

## Resolution (Phase 109)

The skill now ranks with the accurate shiftpred tier and reports the rank-1/rank-2 margin, and the solution analyst reports near ties (plans 02, 03, 17); the stereo-calibration question stays a note for the shiftpred lane.
