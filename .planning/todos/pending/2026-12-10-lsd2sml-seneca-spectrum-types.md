---
created: 2026-12-10
title: lsd2sml.py writes .sml that SENECA reads only partly (spectrum type names, DEPT phase, no DEPT-90)
area: scripts
files:
  - scripts/faulon-bridge/lsd2sml.py
---

## Problem (reported by the faulon-ng lane, checked against the SENECA source; confirmed in lsd2sml.py)

The owner opened an lsd2sml output in SENECA (the current Mac app) and saw only the HSQC.

1. SENECA recognises spectra only by the `<type>` text and silently drops unknown ones. lsd2sml writes
   `13C NMR`, `DEPT135`, `nJCH correlation`, `HH correlation`; SENECA expects `Carbon1D`, `DEPT-135`,
   `CH long-range correlation`, `H,H-COSY` (only `1JCH correlation` matches). Without `Carbon1D` SENECA
   even throws a NullPointerException in its carbon shift assigner.
2. CH2 in the DEPT-135 is written as `<phase>-1</phase>`; SENECA (and faulon-ng) expect 1 = positive,
   2 = negative, so SENECA read every CH2 as quaternary.
3. No DEPT-90 is written; SENECA derives H counts only from DEPT (CH = present in DEPT-90), so every CH
   became a CH3.

faulon-ng itself is not affected (it reads spectra by id and uses the stated hydrogen count). The
faulon-ng lane has a private fix script for already written files.

## Fix

In `lsd2sml.py`: use SENECA's type names, write phase 2 for negative DEPT-135 signals, add a DEPT-90
spectrum (CH only). Check with SENECA that it reads all spectra and the stated H counts, and that
faulon-ng still reads the files.

Not during Phase 110 (the measured code tree is checked for changes between the passes); afterwards.
