---
phase: 111-repository-and-hosts
plan: 06
subsystem: hosts
tags: [compute-host, switch, parity, proof-run, demo]
requires: [111-05]
provides:
  - compute host's run chain switched to the new checkout, with recorded prior state and written rollback
  - parity vitus vs new checkout without waivers
  - DEMO1 proof run on the new paths, graded on vitus
affects: [111-07, 111-09]
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-06-SUMMARY.md
  modified: []
decisions:
  - "No hook re-install on the compute host: ~/.claude/settings.json names neither the record hook nor the old checkout"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 06: Switch, parity and proof run

## Task 1: record, switch, parity

- Before the switch (recorded privately in `env/pre-switch.txt` and on the compute host in
  `/mnt/raid_drive/chris/ailsa-111/pre-switch.txt`): `~/.local/bin/ailsa` and the eight skill links resolved into
  `/mnt/raid_drive/chris/lucy-ng/`; `~/.claude/settings.json` names neither `ailsa.record.hook` nor the old path, so
  no hook re-install was needed.
- Switch: `ln -sfn /mnt/raid_drive/chris/ailsa/.venv/bin/ailsa ~/.local/bin/ailsa` and
  `/mnt/raid_drive/chris/ailsa/.venv/bin/ailsa skill install ailsa --target claude --link` (skill 0.3.2, link
  mode). All nine entry points now resolve into `/mnt/raid_drive/chris/ailsa/`; `command -v ailsa` is
  `~/.local/bin/ailsa`, version 0.1.0; the watchdog's probe files exist.
- Parity (`ailsa parity check`, vitus with `~/opt/ailsa-bin` first on PATH, against
  `/mnt/raid_drive/chris/ailsa/.venv/bin/ailsa`): exit 0, no FAIL, no waiver. WARN only
  `database.empty_tables` (local and remote: `operation_checkpoint`), as in Phase 110.

**Rollback** (also in the private demo README):
- compute host: `ln -sfn /mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa ~/.local/bin/ailsa` and
  `/mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa skill install ailsa --target claude --link`
- vitus: start the watchdog with `--remote-repo /mnt/raid_drive/chris/lucy-ng --parity-waive code.tree_hash` (plus
  `--parity-waive skill.files` if the parity output names it; the old checkout is on an older commit).

## Task 2: proof run of DEMO1, the group-meeting demo dataset

- Dry run: launch command starts with `cd /mnt/raid_drive/chris/ailsa && source .venv/bin/activate`; gate clear
  (7-day reading 7 %, ceiling 50 %).
- Real run in the background (log and pid file in the private demo folder): team route, Opus 5.5, Claude Code
  2.1.332, 3 h limit, fresh folder `proof-111`. The watchdog's own parity preflight passed (same two WARN lines).
- Launched 13:34, declared result 13:54: runtime 1178 s (19.6 min), end reason `declared`, exit path
  `exit_command`, exit code 0, no nudges. Quota reading 7 % before and after.
- Cleanup: watchdog process gone, no `uat_watchdog` on vitus; no run or Claude process and no tmux server on the
  compute host.

## Task 3: grading and demo instructions

- Graded on vitus by InChIKey first block against the private truth (procedure of the rehearsal): **rank-1 match
  yes**, truth at rank 1 of 4 table candidates. The answer key never left vitus.
- The private demo README has a dated section for the new checkout, the proof run, the command, the fallback and
  the rollback commands.
- Old checkout `/mnt/raid_drive/chris/lucy-ng`: unchanged (clean working tree, HEAD `fb9dc277`).

The run also exercised the two harness fixes of plans 01 and 02 on the compute host (formula-file lookup, relaunch
guard; neither triggered, the case ran once).

## Self-Check: PASSED
