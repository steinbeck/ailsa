---
phase: 109-rework-the-case-workflow
plan: 34
subsystem: infra
tags: [sheldon, parity, time-budget, positive-control, replay]
requires: ["109-32", "109-33"]
provides:
  - "Sheldon (both checkouts) at the time-budget state, frontier skill 0.3.2 linked"
  - "full suite, ruff and mypy within the baselines"
  - "budget reader and new report fields verified on the round-2 records; round-2 gate verdicts unchanged"
  - "reserve basis re-measured and confirmed"
affects: [109-35]
key-files:
  modified:
    - tests/test_skill_flow.py
key-decisions:
  - "No change to the reserve or closing constants: measured maximum tail 522 s (+60 s = 582 s, below 720 s) and longest round-2 gap 557 s confirm the basis"
requirements-completed: [FLOW-01, FLOW-02, FLOW-03]
duration: ~1h
completed: 2026-12-09
---

# Phase 109 Plan 34: Sheldon prepared, time budget proven on real records Summary

Sheldon runs exactly the time-budget code and skill and passes the full suite, ruff and mypy within the baselines; on the eight round-2 records the budget reader is correct, the gate gives the same verdict on every criterion of every run, and the reserve's measured basis is confirmed.

## Task 1: code and skill on Sheldon

- Both Sheldon checkouts were at `c2bff4fe`; bundled from there, verified, `fetch` + `merge --ff-only` in both. Both are now at `d2b71779` = local HEAD (after one lint fix, below).
- Skill re-installed as a link: ailsa 0.3.2; installed case.md names `ailsa run budget` (4 hits); installed INDEX carries 0.3.2. `ailsa check --require-accurate` exit 0. `ailsa run budget --help` works; `ailsa run budget` outside a run prints `budget: no limit`.
- Touched test files (budget, run commands, mechanics, skill flow, skill frontier, hash guard, cli skill): 575 passed, before and after the fix.
- Full suite (niced, load about 22 of 80 at start): **3570 passed, 28 skipped, 1 xfailed, 1 failed**; the failure is the known environmental `test_console_script_entry_points_registered`. mypy **121 errors in 33 files** (limit 121). ruff first run **270** (limit 267): three new E501 lines in `tests/test_skill_flow.py` from plan 32. Fixed (commit `d2b71779`), re-bundled to both checkouts; ruff on Sheldon now **267**, touched tests 575 passed.

## Task 2: positive controls (round-2 records, read only)

Budget readout and gate replay (labels as in the round-2 report; report minutes are the launcher's runtime, which starts about 60 to 80 s before the record's first event, hence the small constant offset):

| Label | budget source | limit s | stage | record elapsed min | report min | gate pass (replay / original) | settled_by | margin min |
|-------|---------------|---------|-------|--------------------|-----------|-------------------------------|------------|-----------|
| t1 | record | 14400 | work, finished | 12.3 | 13 | pass / pass | declaration | 227.8 |
| t2 | record | 14400 | work, finished | 11.1 | 12 | pass / pass | declaration | 228.9 |
| t3 | record | 14400 | work, finished | 13.2 | 14 | pass / pass | declaration | 226.9 |
| t4 | record | 14400 | work, finished | 14.2 | 15 | pass / pass | declaration | 225.9 |
| t5 | record | 14400 | over | 240.0 | 240 | FAIL / FAIL | none | none |
| t6 | record | 14400 | over | 240.0 | 240 | FAIL / FAIL | none | none |
| t7 | record | 14400 | work, finished | 42.7 | 44 | pass / pass | declaration | 197.4 |
| t8 | record | 14400 | work, finished | 70.6 | 72 | pass / pass | declaration | 169.5 |

- The reader reads the launcher's limit (source `record`, 14400) everywhere; t5 and t6 read `over`.
- Replay with `--gate --flow` into a fresh folder: all 18 criteria identical in every run, and no other existing value of any run changed (7 new keys per run). t5 fails clean exit, no time limit, settled by agent; t6 additionally the copy criterion, as in the original report. 6 of 8 pass. `termination_reason` is "agent finished" for the six; None for t5 and t6.
- Elapsed minutes agree with the report's column to within 1.4 minutes; the difference is the launcher start offset described above, constant at 60 to 80 s across runs (the plan's "within one minute" was too tight a reading of two different clocks, not a defect of the reader).

Reserve basis re-measured over round 1, round 2 and the second smoke run (14 runs with a declaration and a solver round):

- Time from the last solver round's end to the closed record: **maximum 522 s, median 143 s** (as expected). Maximum plus 60 s = 582 s, below the 720 s closing time.
- Longest gap between record events in round 2: **557 s** (as expected; within 540 s plus one minute). Round 1's gaps of up to 917 s belong to the earlier wait regime and are not the basis.
- No constant changes needed.

Private outputs: budget readouts, replay folder, comparison and tail numbers under the Sheldon work folder and copied to the private control folder on vitus. No grading, no structures read.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Three over-long test lines raised ruff above the baseline**
- **Found during:** Task 1 (full suite: ruff 270)
- **Fix:** wrapped three token tuples in `tests/test_skill_flow.py`
- **Commit:** `d2b71779`

## Known Stubs

None.

## Self-Check: PASSED

Both Sheldon HEADs equal local HEAD `d2b71779`; the private control folder holds the readouts; no CASE numbers or run ids in this file.
