---
created: 2026-12-06
title: "coconut v6: hybridisation log-loss slightly worse than v5"
area: shift-prediction
resolves_phase: 109
files:
  - .planning/phases/108.2-fresh-coconut-export-as-structure-source/108.2-MEASUREMENT.md
---

## What got worse

Hybridisation log-loss of the detection statistics on 3,000 measured compounds: v5 0.13268, v6 0.13502, difference +0.00234 (paired bootstrap 95 % interval 0.00140 to 0.00337). Coverage and top-1 accuracy unchanged (0.99973; 0.9662 vs 0.9660). Per-radius HOSE error is mixed: better at radii 1, 3, 4, slightly worse at 5 and 6 (no interval, groups not paired); overall MAE difference -0.006 ppm (interval -0.029 to 0.017).

## Hypothesis

The larger structure set adds more low-support environments; the new entries are less like the measured test compounds. Not examined.

## Next step

None needed for the switch (size of the effect is small). Phase 109: if detection thresholds are tuned, tune against the v6 statistics.

## Resolution (Phase 109)

Carried as context for the database switch; no action needed in this phase.
