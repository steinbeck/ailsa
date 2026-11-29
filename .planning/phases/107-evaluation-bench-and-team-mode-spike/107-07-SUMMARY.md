---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 07
subsystem: benchmark-tooling
tags: [sheldon, parity, smoke, watchdog, team-mode, named-helpers, claude-code-pin]
requires: ["107-05", "107-06"]
provides:
  - "Sheldon checkouts at the phase head with the full gate passed there"
  - "First real parity check and the waiver list for Plan 08"
  - "D-06 outcome: Claude Code 2.1.332 stays pinned (nothing newer exists)"
  - "Named-helper smoke and team smoke on the public example, both through the watchdog, both on Opus"
  - "Watchdog runs use the current reference DB on Sheldon"
affects: [107-08, 107-09, 107-10]
tech-stack:
  added: []
  patterns:
    - "every smoke start passes --case-glob terpineol and --seven-day-max 70 (spike-only ceiling)"
key-files:
  created: []
  modified:
    - scripts/uat_watchdog.py
    - tests/case-benchmark/team_driver.py
    - tests/test_benchmark_scripts.py
key-decisions:
  - "Pin stays 2.1.332 (/home/chris/opt/claude-2.1.332/claude); comparison had nothing to compare"
  - "Route (a) and route (b) both have a working unattended wrapper"
requirements-completed: []
duration: multi-session
completed: 2026-11-29
---

# Phase 107 Plan 07: Sheldon gate, parity, version pin, spike smokes

Both spike routes ran unattended to their end on the public example, launched by the quota watchdog on Opus: the named-helper headless variant and the interactive team driver both formed the four-specialist team, passed the mechanics report, and left nothing behind.

## Owner decisions (2026-11-29)

1. All runs on Opus, including the smoke runs: `--model claude-opus-5-5` replaces the plan's Sonnet-class model. Smoke runs still do not count toward the D-07 gate sample.
2. Quota ceiling 70 % for this spike: every watchdog start of this phase passes `--seven-day-max 70`. The default constant stays at the standing 30 %.

## Tasks and commits

1. Watchdog parity DB path and mypy typing fix: `952fd22`, `d4e9ce0`.
2. Full gate on Sheldon: pytest 2581 passed / 44 skipped; mypy 121 errors in 33 files (= baseline); ruff 268 (= baseline).
3. DB fix found by the first parity run (watchdog runs now export `LUCY_DATABASE` pointing at the current schema-7 reference DB; the checkout copy on Sheldon is an old schema-3 DB; team driver passes any `*_DATABASE` key through): `f0865b3`. Both Sheldon checkouts were fast-forwarded by git bundle (no push).
4. D-06 version check: npm stable 2.1.326, latest/next 2.1.332. Nothing newer than 2.1.332, so no `claude-NEW`, no `smoke-team-NEW`, no `smoke-named-NEW`, no pin commit, no re-smoke ("named-helper smoke on 2.1.332 stands"), and `parity-first`/`parity-dbfix` are the only parity runs. The comparison had nothing to compare.
5. Named-helper smoke (`smoke-named`, one attempt): see below.
6. Team smoke (`smoke-team-2.1.332`, one attempt): see below.

## Parity

First run (`parity-first.json`): exit 1, 17 FAIL. After the DB fix: `parity-dbfix.json`, 11 FAIL / 0 waived / 4 WARN, no `database.*` FAIL left. Both files are in the private spike folder outside the repository.

## Named-helper smoke (route a)

Watchdog pane: preflight passed, parity printed only WAIVED/WARN lines, launched `terpineol`, exited on its own once the case had a result. Opus 5.5 throughout.

- The attempt argv contains `--agents` (Claude Code 2.1.332 accepted the generated file); one attempt, no resume.
- Four named specialists spawned (13 spawn events, subagent re-entry), all reported `claude-opus-5-5`; hook errors 0.
- Messages: 24 total, 9 specialist to coordinator, 4 specialist to specialist (lsd-engineer to devils-advocate and back, two each).
- `postcheck.json` present (terminal, end_reason declared, exit_path launcher_ended, verify clean, leftover none); `mechanics.json` present, outcome proposal, runtime 671 s, about 5.3 M tokens in total (coordinator 2.9 M).
- Leftovers: none.

## Team smoke (route b, Claude Code 2.1.332)

Watchdog pane: preflight, parity WAIVED/WARN only, launched `terpineol`, exited by itself.

- Trust dialog: not shown and not answered (`trust_dialog_answered: false`), research assumption A1 settled for this setup: the bypass-permissions launch with `--add-dir` raised no dialog the driver had to handle.
- First event at 15.1 s; nudges 0; exit path `exit_command` (`/exit` sent); `end_reason` declared; `terminal` true; launcher rc 0; verify clean; leftovers none; the tmux session is gone afterwards (`tmux_session_killed` false, the harness ended itself).
- tmux target form: the `=NAME:` form worked for `capture-pane` against the live session; the live pane showed the four named teammates (main, nmr-chemist, lsd-engineer, solution-analyst, devils-advocate).
- Team formed: 4 distinct specialists, 12 spawn events. The teammates are spawned by the `Agent` tool (12 `Agent` and 22 `SendMessage` tool uses in the transcripts); no `TeamCreate` or `TaskCreate` tool use occurs, so 2.1.332 offers no team-creation or task tools in this setup (consistent with the plan).
- Messages: 21 total, 9 specialist to coordinator, 2 specialist to specialist (lsd-engineer to devils-advocate).
- A3 (agent id injection reaches teammates): yes. All 27 tool events carry a recorded agent id; inferred 0, unattributed 0. The PreToolUse hook rewrite is honoured for these teammates.
- Tokens per agent: coordinator 3.48 M, lsd-engineer 1.04 M, nmr-chemist 0.99 M, devils-advocate 0.45 M, solution-analyst 0.15 M. Runtime 632 s. Tool results unusable: 4 (2 exit codes, 2 harness tool errors).
- `ailsa run mechanics --gate --expect-model claude-opus-5-5` (defaults: no nudge, no resume): rc 0, pass true; all eleven criteria true, missing none.

## Open points answered

- Hook rewrite for in-process teammates: honoured, agent ids recorded (both routes).
- tmux target form `=NAME:`: works.
- Trust and bypass screens: none had to be answered in the smoke.
- No code defect surfaced in either smoke; no further fix commit and no repeat run was needed.

## Deviations from Plan

- [Owner decision] Opus instead of a Sonnet-class model for the smokes; 70 % ceiling instead of 30 % (see above).
- [Rule 1 - Bug] Watchdog runs used the schema-3 database in the Sheldon checkout, which made the database parity fields fail and would have given wrong results; fixed in `f0865b3`.
- [Rule 1 - Bug] Mechanics command typing in the watchdog (mypy) fixed in `d4e9ce0`.

## Waivers for Plan 08

Plan 08 starts the watchdog with exactly one `--parity-waive <field>` per FAIL field of `parity-dbfix.json` (private spike folder `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/spike/parity-dbfix.json`), with the local arguments `--local-database data/reference/lucy-ng-derep.db --local-claude-bin "$(command -v claude)"` (the parity run itself used `--remote sheldon --remote-ailsa /mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa --remote-database /mnt/raid_drive/chris/ailsa-db/ailsa-derep.db --remote-claude-bin /home/chris/opt/claude-2.1.332/claude`). The 11 FAIL fields:

- fragments.max_rowid.schema_meta
- fragments.max_rowid.ssc
- fragments.max_rowid.ssc_bitset
- fragments.present
- libraries.click
- libraries.numpy
- libraries.pydantic
- libraries.rdkit
- libraries.scipy
- python.version
- tools.lsd.version

Both smoke panes then showed only WAIVED and WARN lines for parity. Remaining WARN lines: empty tables `bond_pair_stats` and `operation_checkpoint` (both sides), dirty local tree, no fragment DB on Sheldon. The reason for the waivers: vitus and Sheldon legitimately differ in library versions, LSD version (3.4.9 vs 3.5.3) and fragment DB; the spike runs only on Sheldon. Plan 08 also passes `--seven-day-max 70` and `--model claude-opus-5-5`.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Commits `952fd22`, `d4e9ce0`, `f0865b3` exist; smoke evidence exists on Sheldon under `/mnt/raid_drive/chris/ailsa-107/smoke-named` and `smoke-team-2.1.332` (gate output in `smoke-team-2.1.332/gate.json`); no process of ours is left on Sheldon or vitus and the watchdog pane has been closed.
