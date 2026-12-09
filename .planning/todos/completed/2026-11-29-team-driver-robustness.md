---
created: 2026-11-29
title: "Team driver: how it reads the state of a live run (six review findings of Phase 107)"
area: benchmark-tooling
resolves_phase: 109
files:
  - tests/case-benchmark/team_driver.py
  - tests/test_team_driver.py
---

## Context — found in the Phase 107 code review (107-REVIEW.md, WR-01 to WR-06)

These six findings concern the interactive team driver's live behaviour inside tmux, which the
spike runs validated as it is (three team runs passed the strict gate). A change there needs real
runs on the compute host to re-validate, so they were deferred from the review-fix pass
(107-REVIEW-FIX.md) to Phase 109. Details and fix sketches are in 107-REVIEW.md.

## The six findings

- WR-01: the launcher's own `run.bound` counts as "harness started" and switches off dialog handling.
- WR-02: a failed `ps` reads as "launcher gone", after which the driver sweeps a live run.
- WR-03: a re-run can adopt the previous attempt's run folder and pid; the case path is a substring match.
- WR-04: case names with `.` lose their tmux session (tmux maps `.` to `_`), leaving the run undriven.
- WR-05: the leftover snapshot stops at 2000 pids and is never pruned, so a late solver escapes the sweep.
- WR-06: the runner's environment travels in tmux `-e` argv, and the default tmux server leaks stale variables.

Related, same pass: `_drive` checks the stop flag only every `poll_s`; waiting on the stop event
would shorten the shutdown after a watchdog abort (the watchdog now waits 150 s before SIGKILL).

## Resolution (Phase 109)

The six review findings and the stop wait are fixed with tests (plan 05); the first test round showed the driver stalling on background solver runs (fixed with a wait command in the engineer's turn), the second test round passed 6 of 8 with no nudge, no resume, no gate stall and no leftovers, and the time-budget proof run passed the gate with a declared result 17 minutes before its limit, so the driver is re-validated under the amended acceptance.
