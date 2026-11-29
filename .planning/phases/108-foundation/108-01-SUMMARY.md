---
phase: 108-foundation
plan: 01
subsystem: detection
tags: [hhb, bond_pair_stats, cli, sqlite]
requires: []
provides:
  - "detect hhb reports has_data false when bond_pair_stats is missing or empty"
  - "ailsa database generate-bond-pairs"
affects: [108-08]
tech-stack:
  added: []
  patterns: ["table-usable probe (LIMIT 1) before lookup", "build command never calls create_tables()"]
key-files:
  created: [tests/test_detection_hhb.py, tests/test_cli_bond_pairs.py]
  modified: [src/ailsa/detection/detector.py, src/ailsa/cli/database.py, tests/test_detection_hybridisation.py, tests/test_detection_neighbours.py, tests/test_bond_pair_generator.py]
key-decisions:
  - "manager.py left untouched: schema-3 regression tests for hybridisation/neighbours passed without a fix"
requirements-completed: [FOUND-01, FOUND-02]
duration: 15min
completed: 2026-11-29
---

# Phase 108 Plan 01: Honest HHB detection and bond-pair build command Summary

`detect hhb` now returns has_data false with a warning naming `ailsa database generate-bond-pairs` and `ailsa database download` when bond_pair_stats is missing or empty. The new `generate-bond-pairs --db X [--replace] [--format]` command fills the table from compounds, keeps schema_version, and fails loudly on an existing table or 0 rows.

## Commits
- e2d43f2: fix(108-01) detect hhb no-data handling + schema-3 regression tests
- 52623dc: feat(108-01) generate-bond-pairs command and tests

## Deviations from Plan
None. The schema-3 hybridisation/neighbours tests passed without changes, so src/ailsa/database/manager.py and schema.py are unchanged.

## Notes
- ruff reports pre-existing E501/F401 findings in src/ailsa/cli/database.py and tests/test_bond_pair_generator.py (unrelated lines); not touched, out of scope.
- Real build on the compute host is Plan 108-08.
- Touched test files pass locally; full suite deferred to Sheldon (108-11). Nothing pushed.

## Self-Check: PASSED
