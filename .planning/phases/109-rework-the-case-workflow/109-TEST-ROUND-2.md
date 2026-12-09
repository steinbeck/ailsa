# Phase 109: second test round, mechanics report

Labels only. Nothing here was graded; no structure was judged (D-11). Private material (names, run folders, copied JSON) is on the maintainer machine in the private test-set folder.

## Setup

- Route: team (`uat_watchdog.py --route team`, one run at a time), Claude Code 2.1.332, model `claude-opus-5-5` for every run, 7-day ceiling 50 % (quota read 11 % at start, 23 % at the end), parity preflight clean (only the warnings already known: one empty table in each reference database, dirty local tree).
- Code and skill on the compute host: gap-closure state, frontier skill 0.3.1; code identical to local at the time (later local commits were documentation only).
- Per-run time limit: 14400 s (4 h). This is the one deliberate difference in conditions to the first round (runner default 9000 s, D-15). Verified in the first run's launch record (`CASE_RUN_TIME_LIMIT_S=14400`).
- Judged by `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`, no raised nudge or resume cap.
- What changed since the first round: the engineer waits for its own solver (`ailsa lsd wait`); the coordinator's nudge text was reworked; the copy criterion now counts review results recorded in the run record (D-14) instead of copies to the coordinator; gate readers were fixed (review findings).

## Smoke run (s2)

- Gate with `--flow`: exit 0 (all criteria pass). 13.6 minutes, outcome proposal, exit by the exit command, no nudge, no resume.
- Observed: 4 solver runs, each preceded by a solver-input approval and followed by a pass; 4 review requests, 4 replies, 4 copies, 4 review results recorded by the devil's advocate, none unrecorded; identity gate passed; final checks passed; no refusal; no unattributed gate call; no gate error; the NMR-chemist was spawned but not asked (0 requests); longest gap between record events 0.8 minutes. No defect, no fix, no second smoke run.

## Round per label

| label | stratum | gate (round 1 / round 2) | outcome (1 / 2) | exit path (2) | minutes (1 / 2) | solver runs (2) | `ailsa lsd wait` calls (2) | longest event gap, min (2) | output tokens (1 / 2) | specialists (2) |
|---|---|---|---|---|---|---|---|---|---|---|
| t1 | spike | pass / pass | proposal / proposal | exit command | 13 / 13 | 3 | 0 | 1.0 | 84k / 80k | 4 |
| t2 | spike | FAIL / pass | proposal / proposal | exit command | 18 / 12 | 2 | 0 | 0.9 | 88k / 67k | 4 |
| t3 | spike | pass / pass | proposal / proposal | exit command | 11 / 14 | 3 | 0 | 0.8 | 68k / 84k | 4 |
| t4 | small | pass / pass | proposal / proposal | exit command | 16 / 15 | 4 | 0 | 0.7 | 97k / 91k | 4 |
| t5 | large | FAIL / FAIL | none / none | launcher ended, time limit | 150 / 240 | 19 | 45 | 9.3 | 465k / 399k | 5 |
| t6 | large | FAIL / FAIL | under-determined proposal / none | launcher ended, time limit | 116 / 240 | 30 | 46 | 9.3 | 347k / 494k | 5 |
| t7 | large | pass / pass | proposal / proposal | exit command | 82 / 44 | 6 | 0 | 8.1 | 351k / 214k | 4 |
| t8 | large | FAIL / pass | under-determined proposal / inconclusive | exit command | 82 / 72 | 10 | 3 | 8.8 | 360k / 307k | 4 |

Nudges: 0 in every round-2 run (round 1: one each in t5, t6, t8). Resumes: 0. Unattributed gate calls: 0. Gate errors: 0. Permission waits: 0. Human messages: 0. Leftover processes per run: 0. Models: all `claude-opus-5-5`.

## Criteria, round 1 beside round 2 (labels of failing runs)

| criterion | round 1 fails | round 2 fails |
|---|---|---|
| clean exit | t5 | t5, t6 |
| review results copied (D-14: recorded results) | t2, t5, t8 | t6 |
| no time limit reached | t5 | t5, t6 |
| settled by the agent | t5 | t5, t6 |
| nudges within cap | t5, t6, t8 | none |
| no gate stall | none | none |
| review loop in both directions | none | none |
| direct specialist messages | none | none |
| gate decisions recorded, hooks recorded, report complete, models as requested, no gate errors, no human messages, no permission waits, no leftovers, verify clean, resumes within cap | none | none |

Passing in round 1: t1, t3, t4, t7 (4 of 8). Passing in round 2: t1, t2, t3, t4, t7, t8 (6 of 8).

## Channels (round 2)

| label | review requests | replies | copies | review results | recorded | unrecorded | chemist requests | chemist replies | off-route |
|---|---|---|---|---|---|---|---|---|---|
| t1 | 3 | 3 | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| t2 | 2 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| t3 | 3 | 3 | 2 | 3 | 3 | 0 | 0 | 0 | 0 |
| t4 | 4 | 4 | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| t5 | 17 | 19 | 18 | 13 | 13 | 0 | 3 | 5 | 0 |
| t6 | 20 | 26 | 24 | 17 | 16 | 1 | 9 | 14 | 0 |
| t7 | 9 | 9 | 7 | 8 | 8 | 0 | 3 | 3 | 0 |
| t8 | 8 | 8 | 8 | 7 | 7 | 0 | 3 | 3 | 0 |

Missing copies to the coordinator in t3 and t7 no longer decide (D-14); every review result there is recorded. The one genuinely unrecorded review result is in t6.

## Gate decisions per run (round 2)

| label | solver-input | identity | final checks | other |
|---|---|---|---|---|
| t1 | 3 approved, 3 passed | passed | passed | |
| t2 | 2 / 2 | passed | passed | |
| t3 | 3 / 3 | passed | passed | |
| t4 | 4 / 4 | passed | passed | |
| t5 | 22 approved, 19 passed | not reached | not reached | |
| t6 | 39 approved, 30 passed | not reached | not reached | |
| t7 | 7 approved, 6 passed, 1 refused | passed | passed | coverage pass |
| t8 | 11 approved, 10 passed | passed | no pass recorded | |

Refusals per gate across the round: solver-input 1 (t7), no other gate (round 1: 4, all solver-input). Longest run of refusals: 1. Unresolved refusals: none. Identity reviews unavailable (D-12): 0. NMR-chemist channel present in 4 runs (t5, t6, t7, t8), as in round 1.

## Summary lines

- Runs passing `--gate --flow`: 6 of 8 (round 1: 4 of 8). Gate exit code 1 (two runs fail).
- No nudge was needed anywhere; no gate stall; no gate error; no unattributed call; batch advanced without a stall (the second run's launcher started within one watchdog poll, and the sequence ran through all 8 runs).
- `ailsa lsd wait` was used in t5, t6 (45 and 46 calls) and t8 (3). The longest gap between record events in any run was 9.3 minutes (a single bounded wait is up to 9 minutes); the gate's stall criterion passed in every run. Whether an agent turn ended with a solver round running was not checked separately.
- t8 passes the gate but its record holds no final-checks pass and its outcome is "inconclusive"; the criteria set does not require a final-checks pass, and nothing was judged on content. Noted here so it is not mistaken for a clean finish.

## D-11 verdict: not accepted (6 of 8)

Gaps, by label:

- **t5** (large): fails clean exit, no time limit reached, settled by the agent. The run was still iterating (19 solver passes, 17 review cycles, 45 `lsd wait` calls, chemist consulted 3 times) when the 4-hour limit ended it; it never reached the identity or final-checks gates and declared no result. In round 1 it failed at the 9000 s limit as well, so the longer limit did not help. Cause: the search loop does not converge or stop on its own for this dataset; this is not an idle stall (idle time 0.4 s, no nudge). A decision about convergence and when to declare an inconclusive result belongs in a follow-up plan.
- **t6** (large): fails clean exit, no time limit reached, settled by the agent, and review results copied (one review result with no record). Same pattern: 30 solver passes, 20 review cycles, 46 `lsd wait` calls, 9 chemist requests, limit reached at 4 hours with no result. In round 1 it ended by itself after 116 minutes with an under-determined proposal and one nudge, so the new conditions made it run longer, not stop earlier.

Common picture: both failures are long, productive-looking loops on large datasets that hit the limit; the stalls, nudges, missing copies and refusal runs that failed four runs in round 1 are gone (t2, t8 now pass; the criteria on nudges and copies fail only in t6, once).

## Cleanup and backup

- After the round: no `claude`, solver, `ailsa run`, `ailsa lsd wait`, pool-worker or driver process of the series on the compute host; no tmux server alive (19 empty socket files of the series remain, per the no-delete rule). The watchdog exited on its own.
- Second copy of the round and smoke results tree (and gate reports, case lists) on the second uni host; file counts and byte sizes equal on both sides (round: 1964 files, 5 504 222 805 bytes; smoke: 141 files, 43 397 296 bytes).
- Private copies of meta, driver, launch, mechanics (JSON and MD), gate report and watchdog logs are in the private folder on the maintainer machine; labels there.
