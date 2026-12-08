---
phase: 109-rework-the-case-workflow
plan: 19
subsystem: infra
tags: [parity, fragments, sheldon, gate]
requires: ["109-03", "109-04"]
provides:
  - "Sheldon checkout equals vitus master; frontier skill linked there"
  - "rebuilt version-6 fragment database installed on both hosts, copy on a third host"
  - "parity without waivers, accurate tier loads on both sides"
affects: [109-20, 109-21]
key-files:
  modified:
    - tests/test_benchmark_scripts.py
    - tests/test_skill_flow.py
    - tests/test_skill_frontier_record.py
    - src/ailsa/record/gates.py
    - src/ailsa/record/finalize.py
key-decisions:
  - "mypy for the gate runs with the second checkout's environment (the main checkout's mypy cannot parse the installed rdkit stubs); count equals the Phase 108 baseline"
  - "Damage criterion for the rebuilt fragment database measured by shifts below 80 ppm on aromatic-only fragments, because the planned 95-170 ppm rate has false positives from aromatic carbonyl carbons"
requirements-completed: [FLOW-01, FLOW-02]
duration: ~4h (most of it waiting for the fragment rebuild)
completed: 2026-12-08
---

# Phase 109 Plan 19: Hosts aligned for the test round Summary

Sheldon runs the phase's code and skill, the full suite is green apart from one environment-only failure, the rebuilt fragment database is installed on both hosts with a verified copy on Ponder, and parity passes with no waiver.

## Task 1: code and skill to Sheldon

- Bundle plus `merge --ff-only`; Sheldon HEAD equals vitus HEAD `42358bcc` after the last re-bundle. Skill installed there as a link (ailsa 0.3.0). `ailsa check --require-accurate` exit 0 on Sheldon (also after the DB swap) and on vitus.
- Suite on Sheldon (niced, load about 13 of 80): first run 3445 passed, 28 skipped, 1 xfailed, 2 failed; ruff 270; mypy aborted. After fixes, second run: **3446 passed, 28 skipped, 1 xfailed, 1 failed**; ruff **267** (Phase 108 limit 268); mypy **121 errors in 33 files** (Phase 108 limit 121).

### Findings and fixes (all caused by this phase unless stated)

1. `tests/test_benchmark_scripts.py` spike-agent test assumed the generator appends SendMessage; the reworked specialists already list it. Test corrected (commit `532bcf4f`).
2. Three E501 lines in `tests/test_skill_flow.py` and `tests/test_skill_frontier_record.py` took ruff from 267 to 270. Wrapped (`5256fcce`).
3. Three mypy findings (two in `record/gates.py`, one in `record/finalize.py`; also `match` now initialised to None before its branch). Fixed (`42358bcc`); 710 record tests pass.
4. Not caused by this phase, environmental: `test_console_script_entry_points_registered` fails in the Sheldon checkout venv because a stale pre-rename distribution (`lucy_ng-0.1.0.dist-info`, entry `lucy = lucy_ng.cli:cli`) sits next to the current one. The same test file passes (5 of 5) with the second checkout's clean venv. Not repaired (would mean uninstalling a package in a shared environment); named for the owner.
5. mypy in the main checkout venv aborts on syntax errors in the installed rdkit stubs (mypy 2.1.0); the Phase 108 gate used the second checkout's venv (mypy 2.4.1), as did this one.

## Task 2: fragment database

- Build finished: exit 0, finished 2026-12-08 01:47 UTC (about 3 h 35 min), 1,075,213 compounds processed (checkpoint equals eligible count), 0 skipped, **2,696,537 SSC rows**. md5 `1b916de7...` equal on Sheldon, Ponder (read back by the build script) and vitus.
- Invariant check, honestly reported: the planned "aromatic-only rows with a shift outside 95-170 ppm" gives new 13 of 74 = 17.6 % (control 0 of 16, old 29 of 66 = 43.9 %). This misses the "at most twice the control" line, but the 13 hits are false positives of the crude rule: aromatic-perceived carbonyl carbons (tropone/pyranone type, 175-192 ppm) and electron-rich aromatic carbons (108-110 ppm). The actual damage signature, aromatic-only fragments carrying sp3-range shifts, is: shifts below 80 ppm on aromatic-only fragments old 66 of 717, new **0 of 906**, control 0 of 124; below 100 ppm old 66, new 1, control 1. Judged repaired.
- Guarded search on the new DB (formula C10H14O2): 5 fragments, all with 6 or 7 heavy atoms (molecule 12). `ailsa fragment info`: 2,696,537 SSCs, 704.1 MB (old: 2,385,146).
- Install: Sheldon old file renamed `ailsa-fragments-pre109.db` (md5 `c23c87cc...`), new copied to `ailsa-fragments.db` (home-tier link resolves, info shows new count). vitus: rsync in a herdr pane to `~/ailsa-db/ailsa-fragments-v6.db`, md5 verified, `mv -n`; old file moved to `data/reference/superseded-109/lucy-ng-fragments-pre109.db` (untracked, not committed); `data/reference/ailsa-fragments.db` links to the new file and is what `ailsa fragment info` resolves.
- Observation for later: the build log is dominated by RDKit "can't kekulize / non-ring atom marked aromatic" warnings (about 320 MB); skipped count stayed 0.

## Parity (no waiver)

`parity-109.json` (private env folder): exit 0, fail [], waived [], probe error none; `prediction.accurate_loads` true on both sides; shiftpred 1.2.0, torch 2.15.0, model hashes equal; fragment fields equal (bytes 704,073,728, max rowids equal); Claude Code 2.1.332 both sides; code tree hash equal. Warnings only: empty `operation_checkpoint` table on both sides, local working tree dirty (the two pre-existing uncommitted items, not code).

## Parity waivers for plan 20

None.

## Deviations from Plan

- [Rule 1] four test/type defects of this phase fixed (items 1-3 above), three commits.
- Invariant criterion replaced by the damage-signature measure (see above); the planned rate is reported alongside.
- Suite status file shows pytest=1 for the first run; the second run's one failure is the environmental item 4. Not "all green" in the literal sense.

## Commits

- `532bcf4f` fix: spike-agent test accepts specialists that already carry SendMessage
- `5256fcce` style: three over-long test lines
- `42358bcc` fix: three mypy findings in gate and finalize code

## Known Stubs

None.

## Self-Check: PASSED
