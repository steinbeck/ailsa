---
phase: 109-rework-the-case-workflow
plan: 24
subsystem: runner
tags: [team-driver, watchdog, atom-index, gap-closure]
requires: ["109-20"]
provides:
  - gate-compatible driver nudge
  - path-normalised launcher detection, whitespace path refusal
  - watchdog reads naive reset time as UTC
  - COCONUT atom index below 1 maps to None
affects: [second test round]
key-files:
  modified:
    - tests/case-benchmark/team_driver.py
    - tests/test_team_driver.py
    - scripts/uat_watchdog.py
    - tests/test_uat_watchdog_stale_gate.py
    - src/ailsa/database/manager.py
    - tests/test_atom_index_base.py
decisions:
  - "Nudge text points at the specialist whose step is pending; a running solver round is the LSD engineer's to wait for"
  - "Launcher argv elements compared by normpath and resolve(); paths with whitespace refused at driver start"
metrics:
  completed: 2026-12-08
  tasks: 2
  files: 6
---

# Phase 109 Plan 24: Runner-side fixes Summary

The driver nudge no longer invites the coordinator to do a step itself, the launcher check survives other path spellings, the watchdog survives offset-less reset times, and a COCONUT atom index of 0 no longer maps to -1.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 nudge text + launcher path (WR-04) | 7c1b70c8 | TEAM_NUDGE rewritten (no self-step clause, LSD engineer waits for a running solver round); `_launcher_alive` compares per argv element via normpath and resolve; `main()` refuses whitespace in the data or results path |
| 2 watchdog UTC (IN-01) + atom index (IN-02) | df804a57 | naive `resets_at` gets UTC; `_rdkit_index` returns None for COCONUT index < 1 |

Tests were written first; the nudge, launcher-spelling and whitespace tests (task 1) and the naive-reset and index tests (task 2) failed before the fix and pass after. Passing: test_team_driver.py (54), test_uat_watchdog_stale_gate.py + test_atom_index_base.py (19). Ruff clean on the changed files except the pre-existing E501 in manager.py (about line 805), not from this change.

## Deviations from Plan

None. The first nudge wording used "by messaging the specialist ..." and failed the planned phrase test; reworded to "message the specialist whose step is pending".

## Known Stubs

None.

## Self-Check: PASSED
Commits 7c1b70c8 and df804a57 exist; all six files modified.
