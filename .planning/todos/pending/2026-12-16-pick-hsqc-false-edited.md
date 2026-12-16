---
created: 2026-12-16
title: ailsa pick hsqc reports a non-edited HSQC as multiplicity-edited (truncation side lobes are negative)
area: processing
files:
  - src/ailsa/cli/pick.py
  - src/ailsa/processing/
---

## Problem (laptop talk run 2026-12-16T0950Z_DEMO1-vortrag_yj6t, reported by the "ailsa-talk-demo" lane)

Experiment 13 is `hsqcetgp` (not edited; the edited sequence would be `hsqcedetgp`), yet
`ailsa pick hsqc` returned `multiplicity_edited: true`. F1 has only 96 complex increments, and the
truncation side lobes 1.3 to 1.5 ppm beside strong peaks are negative. All real cross-peaks are
positive, including the certain CH2 at 61.17 ppm. The NMR chemist caught it; a less careful run
would have set CH2 multiplicities from the side lobes.

Evidence: run copy `~/Dropbox/develop/data/ailsa/runs-archive/2026-12-16T0950Z_DEMO1-vortrag_yj6t/`
(`renderings/CASE-PROGRESS.md`, `agent/`); dataset `~/Dropbox/ailsa-demo/DEMO1-vortrag/13`.

## Suggested direction

Check `PULPROG` in `acqus` as well (an edited sequence name carries `ed`), and discard negative
peaks that can be explained as an F1 truncation side lobe of a strong positive peak in the same
F2 column. Reproduce with a failing test on this dataset first.
