---
phase: 111-repository-and-hosts
plan: 04
subsystem: planning-docs
tags: [rename, planning, config]
requires: ["111-01", "111-02", "111-03"]
provides: [REPO-03 planning-document wording, REPO-04 wording]
key-files:
  modified:
    - .planning/PROJECT.md
    - .planning/STATE.md
    - .planning/ROADMAP.md
    - .planning/REQUIREMENTS.md
    - .planning/config.json
  moved:
    - .planning/todos/completed/2026-12-15-watchdog-relaunch-loop-on-skipped-case.md
metrics:
  completed: 2026-12-15
---

# Phase 111 Plan 04: Planning documents speak AILSA Summary

Title lines, the PROJECT.md current-state description and the config project name now say AILSA / `ailsa`; the REPO-04 wording follows D-08; the quick test command covers the two new test files; the relaunch-loop todo is closed.

## Commit

- 260c1f35: docs(111-04): planning documents speak the name AILSA; REPO-04 wording per D-08

## What changed

- PROJECT.md: title, "What This Is" sentence, and the Codebase / Database / Agent definitions lines rewritten with current facts (package `src/ailsa/`, 1,113,527 compounds, 7,971,325 HOSE entries, frontier and lean skill locations). Milestone history untouched.
- STATE.md and ROADMAP.md: title line only (numstat 1/1 each).
- REQUIREMENTS.md: only the REPO-04 sentence; box stays unticked.
- config.json: `"project": "ailsa"`; `test_command` extended with `tests/test_cli_entry_points.py tests/test_blind_case_batch.py`. The orchestrator's `_auto_chain_active` change was committed along with it, as instructed.
- Todo moved with `git mv` to `todos/completed/`, closing line names fixes c10e853f and 602f94c5.
- Quick test command run with the new files: 527 passed, 1 skipped.
- No file under `.planning/phases/` (other than this phase) or `.planning/milestones/` changed.
- The remaining `src/lucy_ng` string in PROJECT.md was within the replaced line only (none left in current-state lines).

## Git-ignored files (counts only)

- CASE-DATASET-IDENTITIES.md: 1 hit found, 0 changed, 1 kept (a private data folder name that keeps its name per CONTEXT).
- CASE-UAT-LOG.md: 11 hits found, 0 changed, 11 kept (dated historical log entries naming past commands/files; lines 19 and 132 checked individually and are past-state mentions).
- Both remain git-ignored; nothing from them was copied.

## Deviations from Plan

None - plan executed as written. Task 2 produced no edits because every mention names a past state.

## Self-Check: PASSED
