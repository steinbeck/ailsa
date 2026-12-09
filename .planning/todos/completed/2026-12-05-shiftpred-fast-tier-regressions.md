---
created: 2026-12-05
title: "shiftpred fast tier: rank 1 lost in 2 runs the accurate tier keeps"
area: shift-prediction
resolves_phase: 109
files:
  - .planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MEASUREMENT.md
---

## What got worse

Of 202 graded re-ranked runs the fast tier lost rank 1 in 3 runs (12 gained, paired exact p 0.035, definition last); in 2 of the 3 the accurate tier (and the old table) keeps rank 1. Small candidate sets, rank 3 and rank 7.

## Hypothesis

The fast tier has a larger per-carbon error (answer median MAE 1.69 ppm against 1.36 for accurate), so close competitors in small sets overtake the answer.

## Next step

Phase 109: decide whether the skill should rank with the accurate tier when the set is small. Ask the shiftpred lane whether the fast tier's posterior is calibrated on sets of fewer than 30 candidates.

Per-case rows (private, not in the repo): ~/Dropbox/develop/data/nmrdata/shiftpred-1081/grading/regressions.md

## Resolution (Phase 109)

The skill now ranks with the accurate shiftpred tier and reports the rank-1/rank-2 margin, and the solution analyst reports near ties (plans 02, 03, 17); the stereo-calibration question stays a note for the shiftpred lane.
