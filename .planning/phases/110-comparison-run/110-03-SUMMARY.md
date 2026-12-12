---
phase: 110-comparison-run
plan: 03
subsystem: measurement
tags: [benchmark, pass-1, team-route]
requires: [110-02]
provides:
  - pass 1 complete: 25 of 25 sample datasets run once under the fixed conditions
  - gate report, condition check, backup copy, answer-free copy on vitus
affects: [110-04, 110-05, 110-06, 110-07]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-03-SUMMARY.md
  modified: []
decisions:
  - "Watchdog moved from a herdr pane to a detached background process (owner, 2026-12-10); restart with the identical command resumes; stop with SIGTERM (SIGINT is ignored by a nohup background job)"
  - "7-day ceiling raised by the owner: 50 -> 60 % (2026-12-11), 60 -> 70 % (2026-12-12); deviation from D-07, owner decisions"
metrics:
  tasks: 3
  completed: 2026-12-12
---

# Phase 110 Plan 03: Pass 1

Executed inline in the main lane. Labels and counts only; nothing graded (grading waits for both passes).

## Run

- First launch 2026-12-10 09:16 local, last end 2026-12-12 17:48 local: 56.5 h wall time, of which about 28 h quota holds (2026-12-11 01:50–08:22 at the 50 % ceiling; 2026-12-11 16:36 – 2026-12-12 14:14 at the 60 % ceiling) and about 28.5 h running.
- 7-day quota 35 % at the first launch, 64 % at the end (includes the owner's other work).
- Batch-advance check passed (second case launched within one poll of the first one's end). Limit check on the first run: `limit_s 10800`, source record.
- No `HALT`, no `ABORT`, no hang; no runner fix; no stop condition met.

## Incidents

- **Foreign quota reading.** On 2026-12-11 the snapshot briefly showed 34 % instead of 52 % (same account on both hosts; the source session is unknown). The watchdog first distrusted the drop, then accepted it after about eight minutes and launched one case (`p1-aNN`, the 20th) above the 50 % ceiling. The run itself is unaffected (conditions unchanged); about one point of quota.
- **Ceiling changes** (owner decisions): 60 % from 2026-12-11 about 10:40 local, 70 % from 2026-12-12 14:14 local. Each time the watchdog was restarted with the identical command and the new ceiling; the running case continued untouched.
- **Watchdog as background process.** On the owner's instruction (2026-12-10) the watchdog left its herdr pane and runs detached (`nohup`, pid file, log). At the first ceiling change the old process ignored SIGINT, so two watchdogs ran for about one minute; the old one was stopped with SIGTERM. No double launch (20 case folders at that moment, as expected).

## Classification (pre-fixed rule, before any grading)

- `result=23 miss=2 infra=0 infra_twice=0 covered=25 of 25`; end reason `declared` for all 25. No re-run.
- Condition check with the gate reports: `runs_with_meta=25 model_ok=25 claude_ok=25 limit_ok=25`.

## Gate (`ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`)

- Exit 1 (a finding, D-02): 21 of 25 runs pass every criterion. Failed criteria: nudges within cap (3 runs needed a driver nudge), DA results copied (2), gate decisions recorded (1), review loop in both directions (1).
- Declared outcome classes: proposal 18, under-determined proposal 5, no structure fits 1, inconclusive 1 (not a grade).

## Snapshot freshness

Wake-ups of the lane refreshed the quota snapshot in all but one case; during holds the watchdog extrapolated (+2 pt/h) as designed. After a window reset it counts from zero without a fresh reading.

## Cleanup and backup

- Orphan check on the compute host: none. Watchdog exited by itself with the end line. No herdr pane left.
- Backup host: `pass1` 7 520 files and `pass1-report` 52 files, byte sums equal on both sides.
- Answer-free subset and gate reports copied to the private folder on vitus.

## Deviations

- [owner] ceiling 60 % and 70 % instead of 50 % (D-07).
- [owner] watchdog as background process instead of a herdr pane.

## Self-Check: PASSED
