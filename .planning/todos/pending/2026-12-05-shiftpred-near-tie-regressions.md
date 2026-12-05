---
created: 2026-12-05
title: "shiftpred: near-tie in a large set, both tiers lose rank 1"
area: shift-prediction
resolves_phase: 109
files:
  - .planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MEASUREMENT.md
---

## What got worse

One run with a set of about 900 candidates: the old table has the answer at rank 1, both tiers put it at rank 2 (accurate) or far behind (fast, rank 29), the answer's MAE is within 1 ppm of the winning wrong candidate.

## Hypothesis

Not examined; presumably the difference between answer and winner lies below the model error (about 1.4 ppm median).

## Next step

Phase 109: check whether the analyst step catches such near-ties from the tie margin; no change to the ranking needed. Note for the skill: report the MAE margin between rank 1 and 2.

Per-case rows (private, not in the repo): ~/Dropbox/develop/data/nmrdata/shiftpred-1081/grading/regressions.md
