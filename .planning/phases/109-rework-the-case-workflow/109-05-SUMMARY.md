---
phase: 109-rework-the-case-workflow
plan: 05
subsystem: testing
tags: [benchmark, tmux, team-driver, robustness]
requires: []
provides:
  - hardened interactive team driver (six review findings fixed, stop wait)
  - fence sentence telling agents a refused ailsa command is a normal result
affects: [109-20 test round, phase 110 unattended runs]
tech-stack:
  added: []
  patterns: [ps failure means no decision, private tmux socket per driver, env via 0600 file]
key-files:
  created: []
  modified:
    - tests/case-benchmark/team_driver.py
    - tests/case-benchmark/blind_case_team.sh
    - tests/test_team_driver.py
key-decisions:
  - "A stale launcher.pid is moved into stale-<UTC>/ and earlier run folders are excluded by name; a still-live earlier launcher refuses the start (stale_attempt)."
  - "The env file is removed at the end of each case so tokens do not stay on disk."
  - "Only the main drive loop waits on the stop event; end-sequence waits keep sleeping (a set event would busy-loop)."
requirements-completed: [FLOW-01]
duration: 25min
completed: 2026-12-07
---

# Phase 109 Plan 05: Team driver hardening Summary

Fixes the six review findings of the interactive team driver plus the stop-event wait, test first, and adds the gate-refusal sentence to the runner fence.

## Tasks

| Task | Commit | Content |
|------|--------|---------|
| 1 red | c0f0c597 | failing tests WR-01, WR-02, WR-03, WR-05 |
| 1 green | 1a0a7670 | harness-only first-event evidence, failed ps = no decision, stale attempts set aside, exact argv token match, snapshot pruning |
| 2 red | (test commit, see log) | failing tests WR-04, WR-06, stop wait, fence |
| 2 green | 488fe6e1 | session names with `_`, private socket `ailsa-bench-<pid>` + kill-server, 0600 env file sourced by `bash -c`, stop wait, fence sentence |

## Deviations from Plan

- [Rule 2] `ps` failing in `_drive` repeatedly (20 polls) ends the case as no_start instead of looping forever; `_end_sequence` and `sweep_run` retry ps three times before giving up.
- The Tmux seam signature is now `new_session(name, command)`; env is passed by file only.
- Stale-attempt handling follows the action text (set aside and exclude), with refusal only when the earlier launcher is still alive.

## Verification

`tests/test_team_driver.py`: 51 passed (about 2 s); ruff clean; `bash -n` on the runner passes. mypy not run (broken rdkit stubs on vitus). No real tmux session or run was started; real-run validation belongs to the test round.

## Known Stubs

None.

## Self-Check: PASSED

Commits c0f0c597, 1a0a7670, 488fe6e1 exist; modified files present.
