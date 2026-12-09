---
phase: 109-rework-the-case-workflow
plan: 35
subsystem: testing
tags: [proof-run, time-budget, mechanics, team-route, gate]
requires: ["109-34"]
provides:
  - "one 45-minute proof run on the large dataset labelled t5, judged by ailsa run mechanics --gate --flow"
  - "109-PROOF-RUN.md with the D-16 verdict (accepted)"
affects: []
key-files:
  modified:
    - .planning/phases/109-rework-the-case-workflow/109-PROOF-RUN.md
key-decisions:
  - "D-16 accepted on one run; no repeat, no code or skill change"
requirements-completed: [FLOW-01, FLOW-02, FLOW-03]
duration: ~1h
completed: 2026-12-09
---

# Phase 109 Plan 35: Time-budget proof run Summary

The dataset labelled t5, which hit the 4-hour limit in both earlier rounds, ran with a 2700 s limit and ended by the agent's own declaration (inconclusive) after 27.9 minutes, 17.2 minutes before the limit; the strict gate with `--flow` passed (exit 0), so D-16 is accepted.

## Result

- Run p1 only; no repeat (no defect of this closure), no smoke run. Route team, Claude Code 2.1.332, all `claude-opus-5-5`, quota 24 % before and 26 % after (ceiling 50 %).
- Limit 2700 s verified in the launch record and by `ailsa run budget` (source record).
- Gate `--gate --flow --expect-model claude-opus-5-5`: exit 0, all 18 criteria true, no raised nudge or resume cap; nudges 0, resumes 0.
- `closed_by` agent; `time_budget`: settled_by declaration, settled 1671 s, closed 1675 s, margin 1029 s.
- Outcome inconclusive with a declaration; the termination reason names the time budget (yes).
- Coordinator and engineer read the budget (19 recorded shell reads); start note present; reserve message at minute 24.7; last solver started inside the reserve with a 120 s cap; closing stage never reached.
- Channels: 3 review requests, replies and results, all recorded and copied; unrecorded results 0 (the round-2 note did not recur).
- Comparison: round 2, 240 minutes to the limit with no declaration; now 27.9 minutes, declared.

## Cleanup and backup

- Orphan check on Sheldon clean (no process of the series, no live tmux server; stale socket files remain, no-delete rule). Watchdog on vitus exited by itself.
- Ponder copy of results and report: 324 files, 133,866,108 bytes, equal on both sides.
- Private copies and label p1 are in the private test-set folder on vitus.

## Deviations from Plan

None. No code or skill change; nothing pushed.

## Known Stubs

None.

## Threat flags

None.

## Commits

- `a18a39b7` docs(109-35): proof-run report for the time budget

## Self-Check: PASSED

Report committed; zero dataset numbers or run ids in report and summary; gate report, budget readout and watchdog log present privately.
