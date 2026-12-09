---
created: 2026-12-06
title: "coconut v6: a few answers lose rank while still present"
area: dereplication
resolves_phase: 109
files:
  - .planning/phases/108.2-fresh-coconut-export-as-structure-source/108.2-MEASUREMENT.md
---

## What got worse

Among the 111 answers present in both databases: rank worsens in 7 runs at tolerance scale 1.0, 3 at 1.5 and 1 at 2.0; rank 1 is lost in none, top 5 is lost in 1 (scale 1.0, rank 5 to 7). Against that, 6 rank-1 and 7 to 8 top-5 gains at every scale (McNemar rank 1: 0 against 6, p = 0.031).

## Hypothesis

More candidates of the same formula in v6 (the larger structure set) push an answer down by a few places. Not examined per case.

## Next step

None needed for the switch. Phase 109: the analyst step already looks past rank 1; no change to the ranking.

Per-case rows (private, not in the repo): ~/Dropbox/develop/data/nmrdata/coconut-1082/grading/lost-answers.md

## Resolution (Phase 109)

Carried as context for the database switch; no action needed in this phase.
