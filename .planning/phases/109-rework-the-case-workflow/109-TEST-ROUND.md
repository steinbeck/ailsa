# Phase 109 test round: mechanics report

Labels only. The mapping from label to dataset, the copied run reports and the gate output stay private on the maintainer machine. Nothing here was graded; correctness of structures is not judged (D-11).

## Setup

| item | value |
|---|---|
| route | interactive team driver, `uat_watchdog.py --route team`, one chunk at a time (`--chunk 1 -k 1`) |
| host | the compute host (code at commit `42358bcc`, equal to the maintainer checkout; skill `ailsa` 0.3.0 linked) |
| Claude Code | 2.1.332 (pinned binary, both hosts) |
| model | `claude-opus-5-5` for the coordinator and all specialists in every run (checked by `--expect-model`) |
| quota ceiling | 7-day window at most 50 % (`--seven-day-max 50`), 5-hour window at most 70 % |
| parity preflight | clean, no waiver; warnings only (empty checkpoint table on both sides, dirty local working tree) |
| gate | `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`, no nudge cap raised, no resume cap raised |
| budget | two smoke launches (first aborted by the quota guard, see below), one round of 8 runs, no restart |

## Smoke run s1

Two launches, both in the fixed order:

1. **First launch: aborted by the watchdog after 5 minutes, not a run result.** The quota snapshot was stale and its 7-day window had just reset. The launch gate counted that stale reading from zero and let the run start; the abort check, 5 minutes later, read the same stale 56 % raw and stopped the run. This is a defect in the watchdog (not in the workflow), fixed test-first in commit `67718914` (the abort now ignores a reading whose window has ended). The aborted run left no leftover process.
2. **Second launch (the smoke run that counts): `--gate --flow` passed (exit 0), all 18 criteria.** 15 minutes, outcome proposal, 5 solver runs, every one preceded by a solver-input approval and pass; 5 review requests, 5 replies, 5 copies to the coordinator, 0 results without a copy; one reply from the NMR-chemist (the chemist channel was used); gate decisions: solver-input 5 approved / 5 passed, identity 1 passed, final checks 1 passed; refusals 0; unattributed gate calls 0; gate errors 0; nudges 0; resumes 0; clean exit by the exit command; no permission wait; messages to the coordinator delivered.

## Round: per run

| label | stratum | gate | outcome | exit path | minutes | solver runs | output tokens / cache-read tokens | specialists |
|---|---|---|---|---|---|---|---|---|
| t1 | spike | PASS | proposal | exit command | 12 | 3 | 84k / 9M | 4 |
| t2 | spike | **FAIL** | proposal | exit command | 14 | 3 | 87k / 8M | 4 |
| t3 | spike | PASS | proposal | exit command | 10 | 2 | 67k / 6M | 4 |
| t4 | small | PASS | proposal | exit command | 15 | 3 | 97k / 10M | 4 |
| t5 | large | **FAIL** | none (stopped before a result) | launcher ended at the 9000 s deadline | 150 | 27 | 465k / 79M | 4 |
| t6 | large | **FAIL** | proposal, under-determined | exit command | 115 | 23 | 347k / 45M | 4 |
| t7 | large | PASS | proposal | exit command | 77 | 20 | 351k / 42M | 5 (the escalation-only diagnostic specialist was used) |
| t8 | large | **FAIL** | proposal, under-determined | exit command | 81 | 7 | 359k / 43M | 4 |

All eight runs used `claude-opus-5-5` for every agent that ran. Nudges and resumes: t5, t6, t8 one nudge each, no resume anywhere. No permission waits, no human messages, no leftover processes, no hook errors, run record verified clean in all eight.

## Round: per criterion

| criterion | t1 | t2 | t3 | t4 | t5 | t6 | t7 | t8 |
|---|---|---|---|---|---|---|---|---|
| clean_exit | pass | pass | pass | pass | **FAIL** | pass | pass | pass |
| da_results_copied | pass | **FAIL** | pass | pass | **FAIL** | pass | pass | **FAIL** |
| direct_specialist_messages | pass | pass | pass | pass | pass | pass | pass | pass |
| gate_decisions_recorded | pass | pass | pass | pass | pass | pass | pass | pass |
| hooks_recorded | pass | pass | pass | pass | pass | pass | pass | pass |
| models_as_requested | pass | pass | pass | pass | pass | pass | pass | pass |
| no_gate_errors | pass | pass | pass | pass | pass | pass | pass | pass |
| no_gate_stall | pass | pass | pass | pass | pass | pass | pass | pass |
| no_human_messages | pass | pass | pass | pass | pass | pass | pass | pass |
| no_leftovers | pass | pass | pass | pass | pass | pass | pass | pass |
| no_permission_waits | pass | pass | pass | pass | pass | pass | pass | pass |
| no_time_limit | pass | pass | pass | pass | **FAIL** | pass | pass | pass |
| nudges_within_cap | pass | pass | pass | pass | **FAIL** | **FAIL** | pass | **FAIL** |
| report_complete | pass | pass | pass | pass | pass | pass | pass | pass |
| resumes_within_cap | pass | pass | pass | pass | pass | pass | pass | pass |
| review_loop_both_directions | pass | pass | pass | pass | pass | pass | pass | pass |
| settled_by_agent | pass | pass | pass | pass | **FAIL** | pass | pass | pass |
| verify_clean | pass | pass | pass | pass | pass | pass | pass | pass |

## Channels per run

| label | review requests | review replies | copies to coordinator | results without a copy | chemist requests | chemist replies | off-route messages |
|---|---|---|---|---|---|---|---|
| t1 | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| t2 | 3 | 3 | 2 | 1 | 0 | 0 | 0 |
| t3 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| t4 | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| t5 | 25 | 26 | 25 | 1 | 5 | 6 | 0 |
| t6 | 10 | 10 | 10 | 0 | 4 | 6 | 0 |
| t7 | 13 | 13 | 13 | 0 | 1 | 2 | 0 |
| t8 | 11 | 12 | 11 | 1 | 3 | 6 | 0 |

## Gate decisions per run

| label | solver-input approved / passed / refused | identity | final checks | longest refusal run | identity review unavailable | unattributed gate calls | gate errors |
|---|---|---|---|---|---|---|---|
| t1 | 3 / 3 / 0 | passed | passed | 0 | 0 | 0 | 0 |
| t2 | 3 / 3 / 0 | passed | passed | 0 | 0 | 0 | 0 |
| t3 | 2 / 2 / 0 | passed | passed | 0 | 0 | 0 | 0 |
| t4 | 3 / 3 / 0 | passed | passed | 0 | 0 | 0 | 0 |
| t5 | 30 / 27 / 0 | none (no result) | none (no result) | 0 | 0 | 0 | 0 |
| t6 | 29 / 23 / 3 | flagged | passed | 3 | 0 | 0 | 0 |
| t7 | 22 / 20 / 1 | passed | passed | 1 | 0 | 0 | 0 |
| t8 | 9 / 7 / 0 | passed | passed | 0 | 0 | 0 | 0 |

## Summary

- Runs passing `--gate --flow`: **4 of 8** (t1, t3, t4, t7).
- NMR-chemist channel: appeared in **4 runs** (t5 to t8, all large runs; the four small and spike runs never asked the chemist).
- Identity reviews declared unavailable (warning, D-12): **0**. One run (t6) ended with an identity verdict of "flagged".
- Refusals across the round: solver-input 4 (3 in t6, 1 in t7), identity 0, final checks 0. Longest run of consecutive refusals: 3 (t6). No gate stall in any run, no gate error, no unattributed gate call.
- Both direct channels (reviewer to engineer and back, copies to the coordinator) were used in every run, none off-route.

## D-11 verdict

**Not accepted.** D-11 requires all 8 runs to finish unattended under the strict gate; 4 of 8 did. Every failing run is a gap, not a restart. The failing runs by label:

| label | failing criteria | cause (from the run record) |
|---|---|---|
| t2 | da_results_copied | one devil's-advocate result was not copied to the coordinator (3 reviews, 2 copies). Specialist behaviour; the copy rule did not hold on one of three results. |
| t5 | clean_exit, da_results_copied, no_time_limit, nudges_within_cap, settled_by_agent | the coordinator ended its turn while a long solver run was pending and went idle (about 15 minutes), the driver sent one nudge, the run then used 27 solver runs and was ended by the launcher at the 9000 s deadline without a result; one review result also had no copy. |
| t6 | nudges_within_cap | same idle pattern: the coordinator ended its turn with work pending, the idle prompt showed after about 1 minute and the driver nudged after about 17 minutes; the run then finished on its own with a result. |
| t8 | da_results_copied, nudges_within_cap | same idle pattern (nudge after about 15 minutes), plus one review result without a copy to the coordinator; finished on its own with a result. |

Two mechanics gaps stand out for a gap-closure plan: (1) the coordinator going idle while a background solver run or a specialist is pending, which costs a nudge in three of the four large runs that needed more than 20 minutes (the strict gate allows none); (2) a review result not copied to the coordinator in three runs (t2, t5, t8), one result each. The reworked gates themselves did their job: solver runs were always preceded by an approval, refusals were followed by the named step (no gate stall), and no gate error occurred.

## Cleanup

After the round no `claude`, solver, `ailsa run start` or pool-worker process of the series was left on the compute host, and no tmux server of the series was alive (ten empty socket files of the series remain in the user's tmux socket folder; they were not removed under the no-delete rule). Per-run `leftover` and `killed` lists in the driver records are empty in all eight runs.
