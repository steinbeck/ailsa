# Phase 109 proof run for the time budget (D-16)

Labels only. Nothing was graded; no structure was judged (D-11, D-16).

One run (label p1) on the dataset labelled t5, which reached the 4-hour limit in both earlier rounds and never declared a result. The limit was cut to 45 minutes so that the stop rule is exercised as hard as possible.

## Setup

- Route team, via the watchdog in a herdr pane on vitus; Claude Code 2.1.332 (pinned); model `claude-opus-5-5` for every agent; one case, chunk 1.
- 7-day quota ceiling 50 %: 24 % before, 26 % after (estimate of the watchdog's last poll). 5-hour ceiling untouched.
- Parity preflight: clean (only the known warnings: one empty table in the reference database on both sides, dirty local working tree from private untracked folders).
- Skill version 0.3.2; code on Sheldon at commit `d2b71779` (later local commits are documentation only). Sheldon load before the start: about 28 of 80.
- Limit 2700 s, the one deliberate difference to round 2 (14400 s): the proof must finish in under an hour, and D-16 says the two 4-hour runs are not repeated. Verified in the run's `run.attempt.started` (`time_limit_s` 2700) and by `ailsa run budget` (limit 2700 s, source record).
- Reserve 1260 s: the closing time plus one bounded solver wait of 540 s (the longest gap between record events in round 2 was 557 s). Closing time 720 s: the longest observed time from the last solver round to a closed record was 522 s, plus about 60 s for the harness to exit, plus about two minutes of slack. Both were re-measured in plan 34 and left unchanged.
- So the coordinator works normally until minute 24 (reserve stage), lets the iteration in progress finish within the solver cap, and closes out from minute 33 (closing stage).

## Timeline (minutes from the attempt start in the record)

| Minute | Event |
|--------|-------|
| 0.3 | coordinator's time-budget start note recorded |
| 0.9 | peak picking phase starts |
| 12.2 | setup finished, first solver iteration starts |
| 15.1 | first solver-input approval |
| 15.4 | first solver start, timeout 300 s (reader maximum read earlier: 1441 s at minute 9) |
| 20.5 | first solver ends (timeout) |
| 22.4 | second solver start, timeout 300 s; ends 22.9 at its limit |
| 24.0 | reserve stage begins (limit minus reserve) |
| 24.7 | coordinator sends the reserve-stage message to the team |
| 25.3 | third and last solver start, timeout 120 s (shortened inside the reserve); ends 25.4 at its limit |
| 25.8 | ranking stage |
| 27.9 | final result declared (outcome inconclusive); record closed; harness exit |

The closing stage (minute 33) was never reached; the budget readout after the run reads stage reserve, elapsed 1675 s, remaining 1025 s, longest solver timeout still allowed 305 s.

## Budget use

- Budget reads in shell calls recorded by the hook: 19 in total (the hook does not attribute shell calls to an agent). By transcript text: the coordinator and the solver engineer read the budget; no other agent did.
- Start note present: yes. Reserve message sent: yes (minute 24.7, 0.7 minutes after the stage began). Closing message: not needed.
- Solver timeouts 300, 300 and 120 s; all within the maximum the reader showed at those moments as far as it was read (1441 s at minute 9, 305 s at minute 28). No iteration was started after the reserve stage began except the one that was allowed with a short cap.

## Outcome

- Declared outcome: inconclusive, with a declaration (not a closure without one).
- The termination reason names the time budget: yes. Close reason: result declared. No free text is copied here.

## Gate

`ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`, no raised nudge or resume cap: **exit code 0, pass**.

All 18 criteria true: clean exit, review results copied, direct specialist messages, gate decisions recorded, hooks recorded, models as requested, no gate errors, no gate stall, no human messages, no leftovers, no permission waits, no time limit reached, nudges within cap (0), report complete, resumes within cap (0), review loop in both directions, settled by agent, verify clean. Missing: none.

- `closed_by`: agent.
- `time_budget`: settled_by declaration; settled at 1671 s (27.9 min); closed at 1675 s; margin 1029 s (17.2 min); limit 2700 s; source record.
- Solver passes 3, solver starts 3, solver-input decisions 3 approved and 3 passed, no refusal, no error, no unattributed call, identity review unavailable 0. Final-checks gate was not passed (the run was inconclusive).
- Tokens: output 128k, cache read 14.5M, no incomplete counts.

## Channels and gates

- Review requests 3, replies 3, results 3, copies 3, recorded results 3, unrecorded results 0 (the unrecorded review result seen in one large run of round 2 did not recur). Uncopied results 0.
- NMR-chemist requests and replies: 0. Gate decisions: 3 solver-input approvals; no refusals.
- Nudges 0, resumes 0, human messages 0, permission waits 0. Harness errors 3 (one each in three agents), none gate-relevant.

## Comparison with round 2

Round 2: this dataset ran 240 minutes to the limit, with no declaration and the gate failing on clean exit and on the time limit. Proof run: 27.9 minutes, a declared inconclusive outcome 17.2 minutes before the limit, gate passed.

## D-16 verdict

**Accepted.** The gate with `--flow` passes; `settled_by` is declaration with a margin of 1029 s (greater than 0); the outcome is inconclusive and `closed_by` is agent (a cleanly closed record). No repeat run was needed and none was made; no code or skill change.

## Cleanup and backup

- Orphan check on Sheldon after the run: no claude, solver, converter, `ailsa run`, wait or pool-worker process of the series; no tmux server alive (stale socket files remain, no-delete rule). The watchdog on vitus exited after the case.
- Second copy on Ponder: results tree plus report folder, 324 files, 133,866,108 bytes on both sides.
- Private copies (driver, launch, meta, mechanics JSON and Markdown, gate report, budget readout, watchdog log) are in the private test-set folder on vitus; label p1 added to the private label list.
