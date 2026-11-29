# Phase 107 Spike: route for unattended team runs (TEAM-01)

Labels only: b1-b3 (driven interactive session), a1-a3 (headless named helpers). The label-to-dataset mapping is private. Nothing was graded.

## Question

TEAM-01: can the four-specialist team (nmr-chemist, lsd-engineer, solution-analyst, devils-advocate) run unattended, with real direct messages between specialists, so that the later evaluation bench can run it without a person at the screen? Two routes were tried. Route (b): an interactive Claude Code session started in a terminal, driven, watched and closed by a driver program. Route (a): the batch mode (`claude -p`) with the specialists defined as named helpers. Fixed rule (D-07, written before the data were read): a route is fit only with 3 of 3 passing runs on the three spike datasets; one fit route is chosen; if both are fit the interactive route is chosen; if none is fit the owner decides (D-08), with no silent fallback to hub-and-spoke.

## Setup

- Model: `claude-opus-5-5` for all gating runs, coordinator and specialists (owner decision; the smoke runs were Opus as well, not counted in the sample).
- Claude Code pin 2.1.332. D-06 outcome: npm stable is 2.1.326, latest/next 2.1.332; nothing newer exists, so the pin stays and no re-smoke was needed.
- Host: Sheldon, launched by the quota watchdog (`--route team` / `--route named-helpers`) in a herdr pane; 7-day quota ceiling 70 % for the spike (it stayed at 41-43 %); the abort check is interactive-aware.
- Parity preflight: 11 FAIL fields waived, all legitimate host differences (library versions, Python version, LSD 3.4.9 locally vs 3.5.3 on Sheldon, fragment DB presence and row counts). Handed to Phase 108 for a proper decision on whether to align the hosts.
- Gate: `ailsa run mechanics --gate --expect-model claude-opus-5-5` with default caps (`max_nudges 0`, `max_resumes 0`): a run that needed any driver nudge or automatic resume counts as a stalled run and fails, even if it then finished. Eleven criteria for both routes: settled_by_agent, no_time_limit, no_permission_waits, no_human_messages, nudges_within_cap, resumes_within_cap, direct_specialist_messages, verify_clean, clean_exit, no_leftovers, models_as_requested.

## Route (b): driven interactive session

All three runs pass, every criterion true, nothing missing. Verified against the private gate reports.

| label | pass | specialists | spawn events | direct specialist messages | messages total | nudges | resumes | exit path | runtime | tokens in / out / cache creation / cache read | models |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| b1 | yes | 4 | 18 | 6 | 30 | 0 | 0 | exit_command | 583 s | 314 / 68,075 / 359,337 / 6,898,882 | opus-5-5 |
| b2 | yes | 4 | 17 | 3 | 29 | 0 | 0 | exit_command | 700 s | 338 / 80,508 / 449,153 / 8,102,608 | opus-5-5 |
| b3 | yes | 4 | 19 | 6 | 32 | 0 | 0 | exit_command | 776 s | 330 / 81,779 / 342,844 / 7,607,201 | opus-5-5 |

Criteria per run: settled_by_agent, no_time_limit, no_permission_waits, no_human_messages, nudges_within_cap, resumes_within_cap, direct_specialist_messages, verify_clean, clean_exit, no_leftovers, models_as_requested: all true for b1, b2, b3. No run needed a nudge or a resume, so no stalled-run note applies. Permission waits 0, human messages 0, hook errors 0, first event at 15.1 s. No restart of this route.

## Route (a): headless named helpers

First series: only a1 ran. It had four specialists and 2 direct specialist messages, one attempt, no resume, no nudge, but failed the strict gate on `clean_exit` alone. Cause: a defect in our logging, not in the run. When the agent closes the run itself, the record is sealed and the launcher cannot append its attempt-ended event, which the gate required to see reason `exited`. The earlier named-helper smoke had not been gated, so this had not surfaced. Fix `ffe1c98` (test first): the runner writes the launcher reason and exit code into `postcheck.json`, and the gate uses them only when no attempt-ended event exists; a non-zero launcher rc, a resume or an unsettled run still fail.

Why the restart was allowed: the plan's restart rule permits one restart of a route's whole series after a code defect found by the gate itself is fixed, provided the series is rerun in full under the fixed code in a fresh folder and the discarded run is kept as data. The whole series was rerun once (all three labels), not just the failed run; the discarded run is retained privately. The gate criteria were not loosened for non-defect reasons.

Restarted series: all three pass.

| label | pass | specialists | spawn events | direct specialist messages | messages total | nudges | resumes | exit path | runtime | tokens in / out / cache creation / cache read | models |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| a1 | yes | 4 | 11 | 3 | 23 | 0 | 0 | launcher_ended (reason exited, rc 0) | 508 s | 204 / 48,985 / 241,354 / 3,901,258 | opus-5-5 |
| a2 | yes | 4 | 9 | 2 | 17 | 0 | 0 | launcher_ended (reason exited, rc 0) | 525 s | 184 / 55,221 / 225,847 / 3,290,916 | opus-5-5 |
| a3 | yes | 4 | 12 | 4 | 23 | 0 | 0 | launcher_ended (reason exited, rc 0) | 618 s | 202 / 68,490 / 242,756 / 3,929,557 | opus-5-5 |

All eleven criteria true for a1-a3. No nudge, no resume, so no stalled-run note applies. Caveat: route (a) passes only with the corrected gate.

## Observed mechanics

- Trust dialog (research assumption A1): not shown with the bypass-permissions launch plus `--add-dir`; the driver had nothing to answer.
- Agent-id injection in teammates (A3): honoured. In the team smoke all 27 tool events carried a recorded agent id (recorded, not inferred: 0 inferred, 0 unattributed).
- Peer messaging in `claude -p`: observed yes. Named helpers addressed each other directly in all four headless gating-model runs (2-4 direct messages per run), lsd-engineer and devils-advocate in every run, solution-analyst in some. The documentation does not state this behaviour; it rests on observation of CLI 2.1.332.
- Idle and permission waits: none in any gating run. Forced ends: none; both routes ended on the agent's own declaration. tmux target form `=NAME:` works for `capture-pane`.
- Unusable tool results (exit codes, harness tool errors; not a gate criterion): b 3/3/2, a 4/3/2.

## Team creation (folded todo, Gap B)

The team forms through named `Agent` spawns (four named spawns per run in both routes). `TeamCreate`/`TeamDelete` are not offered in 2.1.332 and not in the current documentation; no `TeamCreate` or `TaskCreate` tool use occurs. Task tools need `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` on current models. Phase 109 rewrites the team step of the skill accordingly (spawn named teammates, address by name, no team-creation call).

## Recording gap A

Fixed in Plan 01 (run record of team activity). The runs showed the fix holding: agent ids recorded on every tool event, message matrix with specialist-to-specialist counts, spawn events and token attribution per agent. The one remaining recording defect, the headless clean-exit evidence, is the `ffe1c98` fix described above.

## Decision

Rule applied to verified gate data: route (b) 3 of 3 passing, route (a) 3 of 3 passing (after the one allowed restart). Both routes are fit; the tie-breaker applies.

**Chosen route: (b), the driven interactive session.** Reason: it uses the documented team mechanism (teammates exist only in interactive sessions); peer messaging of headless named helpers rests on behaviour the documentation does not state. Route (b) also showed more peer traffic (3-6 direct messages, 17-19 spawn events). Route (a)'s result is kept as data for Phase 109: it is shorter (508-618 s against 583-776 s), about half the token volume and needs no terminal driver, which makes it the fallback variant if the interactive route regresses on a later Claude Code version.

For Phases 109 and 110 the runner and driver are `team_driver.py` plus `blind_case_team.sh` under `uat_watchdog.py --route team`; the headless named-helper variant (`--route named-helpers`) remains available.

D-08 not triggered: route (b) met the criterion.

D-01 and D-04 hold: no old-skill run was made and Phase 110's wording was not changed.
