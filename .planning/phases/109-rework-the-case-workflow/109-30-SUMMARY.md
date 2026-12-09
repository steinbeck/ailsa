---
phase: 109-rework-the-case-workflow
plan: 30
subsystem: testing
tags: [test-round, mechanics, team-route, gate]
requires: ["109-24", "109-29"]
provides:
  - "one smoke run and the second round of 8 runs judged by ailsa run mechanics --gate --flow"
  - "109-TEST-ROUND-2.md with the D-11 verdict (not accepted, 6 of 8)"
affects: [109-31]
key-files:
  modified:
    - .planning/phases/109-rework-the-case-workflow/109-TEST-ROUND-2.md
key-decisions:
  - "Round not restarted; the two failing runs (t5, t6) are gaps for a gap-closure plan"
requirements-completed: []
duration: ~11.5h wall clock
completed: 2026-12-09
---

# Phase 109 Plan 30: Second test round Summary

The corrected workflow passed the strict flow gate for 6 of 8 runs (first round: 4 of 8); the two large runs t5 and t6 ran into the 4-hour limit without declaring a result, so the D-11 verdict is "not accepted".

## Smoke run (s2)

Gate with `--flow` exit 0, 13.6 minutes, 4 solver runs each approved and passed, 4 review cycles all recorded, no refusal, no nudge, no unattributed call. No defect; no second smoke run. The per-run limit was verified as 14400 s in the launch record.

## Round (t1 to t8)

- Passing: t1, t2, t3, t4, t7, t8. Failing: t5, t6.
- Nudges 0 everywhere (first round: three runs needed one). No gate stall, no gate error, no unattributed call, no permission wait. Refusals: one (solver-input, t7). Unavailable identity reviews: 0. NMR-chemist channel in 4 large runs.
- Copy criterion on recorded results (D-14): one genuinely unrecorded review result, in t6.
- Failure cause for t5 and t6: long solver/review loops (19 and 30 solver passes, 45 and 46 `ailsa lsd wait` calls) that reached the limit before the identity and final-checks gates; not an idle stall. t5 also hit its limit in the first round (then 9000 s).
- t8 passes the gate but has no final-checks pass and an inconclusive outcome (noted in the report).
- Batch advanced: second run launched within one watchdog poll; the sequence completed; the watchdog exited on its own.
- Orphan check after the round: no process of the series, no live tmux server (19 empty socket files remain, no-delete rule). Ponder copy of the round and smoke trees verified equal (1964 + 141 files; 5.50 GB + 43 MB).
- Quota: 11 % before, 23 % after (ceiling 50 %).

## Deviations from Plan

None. No code or skill change was needed; nothing was pushed.

## Known Stubs

None.

## Threat flags

None.

## Commits

- `7c272214` docs: second test-round mechanics report

## Notes for the verifier

- Private material (labels, copied driver/mechanics JSON, gate output, watchdog logs) is under the private test-set folder on the maintainer machine; report and summary carry labels only.
- Requirements FLOW-01..03 not ticked here (verifier does that).

## Self-Check: PASSED

Report exists and is committed (`7c272214`); gate reports exist for smoke and round; zero dataset numbers in report and summary.
