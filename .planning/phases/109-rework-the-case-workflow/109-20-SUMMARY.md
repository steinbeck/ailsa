---
phase: 109-rework-the-case-workflow
plan: 20
subsystem: testing
tags: [test-round, mechanics, team-route, gate]
requires: ["109-06", "109-19"]
provides:
  - "one smoke run and one round of 8 runs judged by ailsa run mechanics --gate --flow"
  - "109-TEST-ROUND.md with the D-11 verdict (not accepted, 4 of 8)"
affects: [109-21]
key-files:
  modified:
    - scripts/uat_watchdog.py
    - tests/test_uat_watchdog_stale_gate.py
    - .planning/phases/109-rework-the-case-workflow/109-TEST-ROUND.md
key-decisions:
  - "Smoke run counted from the second launch; the first was killed by a watchdog defect, not by the workflow"
  - "Round not restarted; the four failing runs are gaps for a gap-closure plan"
requirements-completed: []
duration: ~10h wall clock (a long wait for a quota window, then 8 runs)
completed: 2026-12-08
---

# Phase 109 Plan 20: Test round Summary

The reworked workflow ran unattended on the compute host: one smoke run passed the strict flow gate, the round of 8 runs on Opus passed it for 4 of 8, so the D-11 verdict is "not accepted".

## Smoke run (s1)

- First launch was aborted after 5 minutes by the quota watchdog. Cause: the launch gate counted a stale snapshot from zero after its window had reset, while the abort check read the same stale 56 % raw. Fixed test-first (`67718914`, 3 new tests, 107 pass in the two affected test files, ruff clean). The watchdog runs on the maintainer machine only, so nothing had to go to the compute host.
- Second launch: `--gate --flow` exit 0, all 18 criteria. 15 minutes, 5 solver runs each preceded by an approval and pass, review loop both directions with copies, chemist channel used once, no refusal, no nudge, no unattributed gate call.

## Round (t1 to t8)

- Passing the gate: t1, t3, t4, t7 (3 spike/small and one large). Failing: t2, t5, t6, t8.
- Causes: coordinator went idle with work pending and needed a driver nudge in t5, t6, t8 (strict gate allows none); t5 additionally ran into the 9000 s deadline with no result; one review result not copied to the coordinator in t2, t5, t8.
- NMR-chemist channel appeared in 4 runs (all large). Identity reviews unavailable: 0 (one run ended "flagged"). Solver-input refusals: 4 in total (3 in t6, 1 in t7), none for other gates; no gate stall, no gate error, no unattributed call.
- Second item of the batch started within two watchdog polls (and every later one); sequence ran to the end without a stall of the batch.
- Orphan check after the round: no process of the series left, no tmux server alive; ten empty socket files of the series remain (no-delete rule).

## Deviations from Plan

**1. [Rule 3 - Blocking] Watchdog abort read a stale reading of an ended quota window.**
- Found during: Task 1 (first smoke launch).
- Fix: `abort_overshoot()` in `scripts/uat_watchdog.py`, called by the abort check; tests in `tests/test_uat_watchdog_stale_gate.py`.
- Commit: `67718914`.
- This is a defect of the benchmark tooling, not of this phase's workflow code; the plan allowed a second smoke run only for own defects, which is why it is listed here. The aborted launch produced no usable result.

**2. Long hold before the first launch.** The 7-day window read 56 % against the 50 % ceiling; the watchdog held about 75 minutes until the window reset. Nothing was bypassed; no quota figure was edited.

## Auth gates

None.

## Known Stubs

None.

## Threat flags

None.

## Commits

- `67718914` fix: watchdog abort ignores a reading of an ended quota window
- `1202206b` docs: test-round mechanics report

## Notes for the verifier

- Private material (labels, copied driver/mechanics JSON, gate output, watchdog logs) is under the private test-set folder on the maintainer machine; this summary and the report carry labels only (no dataset numbers).
- Requirements FLOW-01..03 not ticked here (verifier does that).

## Self-Check: PASSED
