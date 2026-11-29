---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 10
subsystem: docs
tags: [docs, run-record, benchmark, parity, evaluation-sample, team-driver]
requires: ["107-09"]
provides:
  - "docs/RUN-RECORD.md: mechanics report, agent ids on tool events, --result-file, team spike finding and decided route"
  - "docs/BENCHMARK.md: Claude Code pin, parity check, evaluation sample procedure"
  - "tests/case-benchmark/README.md and scripts/README.md: team driver, named-helper variant, post-run files, watchdog options, draw script"
  - "Folded team-recording todo closed with its resolution"
  - "Final full gate on Sheldon at the code head"
affects: []
tech-stack:
  added: []
  patterns: []
key-files:
  created: []
  modified:
    - docs/RUN-RECORD.md
    - docs/BENCHMARK.md
    - tests/case-benchmark/README.md
    - scripts/README.md
    - .planning/todos/completed/2026-11-28-team-run-recording-gap.md
key-decisions:
  - "Docs describe the interactive route via the tmux driver as decided; the headless named-helper result stays as recorded fallback data"
requirements-completed: []
duration: about 1 h
completed: 2026-11-29
---

# Phase 107 Plan 10: Docs for the evaluation bench and the team route

The run record, benchmark and runner documentation now describe the mechanics report and its gate, agent ids on tool events, the pinned Claude Code, the parity check, the evaluation sample procedure and the decided unattended team route. The folded todo is closed. The full suite is green on Sheldon at the code head.

## Tasks and commits

1. docs/RUN-RECORD.md and the todo (`ce37518`): sections "Mechanics report" and "Agent ids on tool events", the `--result-file` row, the spike finding (teams form through named spawns, no team-creation tools, task tools need `CLAUDE_CODE_ENABLE_TODO_TOOLS=1`) and the decided route with aggregate evidence only; the Limits entry on tool events without agent id narrowed to sessions with permission prompts and harnesses without hooks. The todo moved to `completed/` with a "Resolution (Phase 107)" section.
2. docs/BENCHMARK.md, tests/case-benchmark/README.md, scripts/README.md (`8ff4548`): pin 2.1.332 with the Sheldon path and D-06 outcome, parity check with exit codes and the Phase 107 waivers handed to Phase 108, evaluation sample procedure without any list, team driver and draw script usage, watchdog `--route`, `--agents-file`, `--fence-file`, `--case-glob`, `--parity-waive` and the other options. The reference DB source credit is kept next to the parity description.
3. Final gate on Sheldon: code had changed after the Plan 07 gate (`f0865b3`, `ffe1c98`). Sheldon's repo and area checkouts were already at `ffe1c98`, which equals the vitus code head (the later commits only touch docs). Gate script `run_gate_final.sh` (detached, niced): pytest 2587 passed / 44 skipped, 0 failed; mypy 121 errors in 33 files (= baseline); ruff 268 (= baseline). Logs `p107-final-*` in `/mnt/raid_drive/chris/ailsa-107/`. Nothing was pushed.

## Checks

- `tests/test_benchmark_scripts.py` 70 passed, `tests/test_skill_files_unchanged.py` 32 passed.
- Dataset-name grep counts unchanged versus HEAD (docs/BENCHMARK.md 265, tests/case-benchmark/README.md 1, docs/RUN-RECORD.md 0, scripts/README.md 0); no vendor name of the predicted shifts; Phase 110 roadmap wording and `src/ailsa/skills/` untouched.

## Deviations from Plan

None in content. One handling slip: the first commit of task 1 omitted the doc edits (a failing `git add` on the moved path); it was amended before any other commit, nothing pushed.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Commits `ce37518` and `8ff4548` exist; the todo exists under `completed/` and not under `pending/`; final gate logs exist on Sheldon.
