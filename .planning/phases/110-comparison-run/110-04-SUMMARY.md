---
phase: 110-comparison-run
plan: 04
subsystem: measurement
tags: [benchmark, pass-2, team-route]
requires: [110-03]
provides:
  - pass 2 complete: 25 of 25 sample datasets run a second time under the fixed conditions
  - gate report, condition check, backup copy, answer-free copy on vitus
affects: [110-05, 110-06, 110-07]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-04-SUMMARY.md
  modified: []
decisions:
  - "7-day ceiling raised by the owner during pass 2: 70 % (2026-12-12), 85 % (2026-12-14 morning), 90 % (2026-12-14 afternoon), 95 % overnight (2026-12-14 20:00, kept below 100 % so that no running case is cut by the hard limit); deviation from D-07, owner decisions"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 110 Plan 04: Pass 2

Executed inline in the main lane, watchdog as a detached background process. Labels and counts only; nothing graded yet.

## Run

- First launch 2026-12-12 17:53 local (right after pass 1's close-out), last end 2026-12-15 02:16 local: about 56 h wall time, of which about 32 h quota holds and about 24 h running.
- Own seeded order; limit check on the first run: `limit_s 10800`, source record; batch-advance check passed.
- 7-day quota about 64 % at the first launch, 94 % at the end (includes the owner's other work).
- Two transient `HALT` lines (one failed ssh call to the compute host each, 2026-12-13 and 2026-12-14); the watchdog continued by itself. No `ABORT`, no hang, no runner fix.

## Classification (pre-fixed rule, before any grading)

- `result=21 miss=4 infra=0 infra_twice=0 covered=25 of 25`; end reasons: declared 24, closed 1. No re-run.
- Condition check with the gate reports: `runs_with_meta=25 model_ok=25 claude_ok=25 limit_ok=25`.

## Gate (`ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`)

- Exit 1 (a finding, D-02): 21 of 25 runs pass every criterion. Failed criteria: nudges within cap (4 runs needed a driver nudge), DA results copied (1).
- Declared outcome classes: proposal 17, under-determined proposal 4, inconclusive 3, no declaration (closed) 1 (not a grade).

## Old reference correction (recorded before grading)

On 2026-12-14 the paper lane added five answer-key corrections (seven in total). One sample dataset is affected: its old result is rank 1 with the corrected key, so the old reference on the sample is 13 of 25 at rank 1 (14 in the top 10), not 12 (13). The owner decided to keep the pre-registered bar of 20 of 50; the report states the correction and that 20 lies at the lower edge of the noise range. New runs are graded with the corrected key automatically.

## Cleanup and backup

- Orphan check on the compute host: none. Watchdog exited by itself with the end line. No herdr pane.
- Backup host: `pass2` 6 767 files and `pass2-report` 52 files, byte sums equal on both sides.
- Answer-free subset and gate reports copied to the private folder on vitus.

## Deviations

- [owner] ceilings 70 / 85 / 90 / 95 % instead of 50 % (D-07).

## Self-Check: PASSED
