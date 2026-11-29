---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 08
subsystem: benchmark-tooling
tags: [team-mode, spike, d-07-gate, mechanics, watchdog, named-helpers]
requires: ["107-07"]
provides:
  - "Route (b) gating data: three interactive team runs, all pass the strict gate"
  - "Route (a) gating data: three headless named-helper runs, all pass the strict gate (after one restart for a gate defect of ours)"
  - "Observed answer to research Open Question 1: named helpers do message each other in claude -p"
affects: [107-09, 107-10]
tech-stack:
  added: []
  patterns:
    - "headless gate takes the runner's launcher result from postcheck.json when the agent sealed the record before the attempt-ended event"
key-files:
  created: []
  modified:
    - src/ailsa/record/mechanics.py
    - tests/record/test_mechanics.py
    - tests/case-benchmark/blind_case_run.sh
    - tests/test_benchmark_scripts.py
key-decisions:
  - "Both routes meet D-07 (3 of 3) on the spike datasets with the benchmark model; the choice between them is Plan 09"
requirements-completed: []
duration: multi-session
completed: 2026-11-29
---

# Phase 107 Plan 08: D-07 gating runs for both spike routes

Both routes produced three judged runs each on the three spike datasets (labels below), all on `claude-opus-5-5` with Claude Code 2.1.332, launched unattended by the quota watchdog in a herdr pane. Nothing was graded; no dataset name, run id or seed is in this file (the label mapping is in the private spike folder, `labels.tsv`).

## Watchdog arguments (both routes)

`--chunk 1 -k 1 --model claude-opus-5-5 --seven-day-max 70 --local-database data/reference/lucy-ng-derep.db --local-claude-bin "$(command -v claude)"` plus one `--parity-waive` for each of the 11 FAIL fields listed in 107-07-SUMMARY "Waivers for Plan 08" (exactly those; parity printed only WAIVED/WARN lines). No `--limit`, `--max-nudges`, `--max-resumes`. Route (b): `--route team`; route (a): `--route named-helpers` with the agents and fence files of Plan 07. The 7-day quota stayed at 41-43 % throughout. Gate: `ailsa run mechanics --gate --expect-model claude-opus-5-5` with the default caps (no nudge, no resume).

## Route (b): interactive team (b1-b3), gate exit code 0

All three: pass, every one of the eleven criteria true, nothing missing. Settled by the agent (`end_reason` declared), exit path `exit_command`, launcher rc 0, nudges 0, permission waits 0, human messages 0, verify clean, no leftovers, trust dialog not shown, first event at 15.1 s, outcome proposal. Four distinct specialists each, all four named spawns, models `claude-opus-5-5` for the coordinator and every specialist. Hook errors 0.

| label | pass | specialist to specialist | messages total | spawn events | runtime | tokens in / out / cache creation / cache read |
| --- | --- | --- | --- | --- | --- | --- |
| b1 | yes | 6 | 30 | 18 | 583 s | 314 / 68,075 / 359,337 / 6,898,882 |
| b2 | yes | 3 | 29 | 17 | 700 s | 338 / 80,508 / 449,153 / 8,102,608 |
| b3 | yes | 6 | 32 | 19 | 776 s | 330 / 81,779 / 342,844 / 7,607,201 |

Messages are exchanged as lsd-engineer and devils-advocate peers (both directions) in every run. Unusable tool results: 3, 3, 2 (exit codes and harness tool errors; none is a gate criterion). No restart for route (b). Series folder: `/mnt/raid_drive/chris/ailsa-107/spike-team` (report `spike-team-report`, gate output `spike-team-gate.json`).

## Route (a): headless named helpers (a1-a3), gate exit code 0

First series (`spike-named`, only a1 ran): a1 had four specialists and 2 direct specialist messages, one attempt, no resume, but the strict gate failed it on `clean_exit` alone. Cause, a defect in our code and not in the model: when the agent closes the run itself, the record is sealed and the launcher cannot append its attempt-ended event, so the gate (which required that event's reason `exited`) could never see a clean exit for a headless run closed by the agent. Plan 07's named smoke was not gated, so this had not shown up. Fix `ffe1c98` (test-first): the runner writes the launcher reason and exit code into `postcheck.json`, and the gate uses them only when no attempt-ended event exists; a non-zero launcher rc, a resume, or an unsettled run still fail. Both Sheldon checkouts were fast-forwarded by git bundle (no push). Per the restart rule, the whole route (a) series was restarted once in a fresh folder, `spike-named-r2`; the discarded first a1 run stays on Sheldon in `spike-named` and in the private folder (`named-first/`).

Restarted series: all three pass, no criterion false. One attempt each, no resume, `end_reason` declared, exit path `launcher_ended` with launcher reason `exited`, rc 0, verify clean, no leftovers, nudges 0, permission waits 0, human messages 0, no time limit, models `claude-opus-5-5` throughout, outcome proposal. Four named specialists spawned as background agents in each run (four named spawns).

| label | pass | specialist to specialist | messages total | spawn events | runtime | tokens in / out / cache creation / cache read |
| --- | --- | --- | --- | --- | --- | --- |
| a1 | yes | 3 | 23 | 11 | 508 s | 204 / 48,985 / 241,354 / 3,901,258 |
| a2 | yes | 2 | 17 | 9 | 525 s | 184 / 55,221 / 225,847 / 3,290,916 |
| a3 | yes | 4 | 23 | 12 | 618 s | 202 / 68,490 / 242,756 / 3,929,557 |

Unusable tool results: 4, 3, 2 (a1, a2, a3). Series folder: `/mnt/raid_drive/chris/ailsa-107/spike-named-r2` (report `spike-named-r2-report`, gate output `spike-named-r2-gate.json`).

Research Open Question 1 (do named helpers message each other in `claude -p`), as observed: yes. In all four runs of this model and CLI version (the discarded one and the three gating ones) specialists addressed each other directly (lsd-engineer and devils-advocate, plus solution-analyst in some), two to four direct messages per run.

## Observations for Plan 09

- Both routes passed D-07 on 3 of 3. Route (b) shows more peer traffic (3-6 direct messages, 17-19 spawn events) and about twice the token volume of route (a); route (a) is shorter (508-618 s against 583-776 s) and needs no terminal driver.
- Route (a) passes only because of the gate fix above; with the original gate it would have failed every run on a criterion that measured our logging, not the run.
- Neither route needed a nudge, a resume, a permission answer or a human message.

## Deviations from Plan

- [Owner decision] `--model claude-opus-5-5` passed explicitly and `--seven-day-max 70` for the spike (plan text said not to pass `--model` and to keep 30 %).
- [Rule 1 - Bug] Gate rejected clean headless runs closed by the agent (`ffe1c98`, see route (a)); one series restart, as allowed by the plan's restart rule. Targeted tests: 644 passed in `tests/record` and `tests/test_benchmark_scripts.py`; ruff clean on the touched files.
- The private label file `labels.tsv` lists b1-b3 and a1-a3 in spike order.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Commit `ffe1c98` exists; gate reports exist on Sheldon (`spike-team-report/table.json`, `spike-named-r2-report/table.json`); private copies and `labels.tsv` exist in the private spike folder; no process of ours and no `ailsa-team-` tmux session is left on Sheldon (only the owner's sessions remain), and the herdr watchdog pane has returned to its prompt. Nothing pushed; nothing graded.
