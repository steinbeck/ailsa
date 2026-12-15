---
created: 2026-12-15
title: Watchdog relaunches a case forever when the driver skips it (skip(no-dataset)); formula file name is case-sensitive on the compute host
area: scripts
files:
  - scripts/uat_watchdog.py
  - tests/case-benchmark/team_driver.py
  - tests/case-benchmark/blind_case_batch.py
---

## What happened (2026-12-15, a demo rehearsal outside Phase 110)

A new dataset carried its formula as `MolecularFormula.txt`. `blind_case_batch.has_dataset` looks only for
`molecular-formula.txt` / `molecularformula.txt`; on the Linux compute host the check is case-sensitive, so
the team driver answered `skip(no-dataset)` and wrote only a `summary.tsv`. The watchdog saw no result for
the case and launched it again every poll: 122 launches in about four hours. No agent ran and no quota was
used, but the batch never moved on.

## Fix (after Phase 110, test-first)

- The watchdog halts (with a clear `HALT:` reason) when a launched case comes back `skip(no-dataset)` or
  produces no case folder twice in a row, instead of relaunching it.
- `has_dataset` accepts the formula file name case-insensitively (or the dataset preparation step always
  writes the lowercase name). Note: datasets prepared on macOS (case-insensitive) easily carry
  `MolecularFormula.txt` — e.g. the three no-13C reference problems from 2026-12-10.

Closed 2026-12-15: both halves fixed in c10e853f (watchdog, new checkout path and relaunch guard) and 602f94c5 (case-insensitive formula file lookup); the proof run of plan 06 exercises the fix on the compute host.
