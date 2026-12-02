---
phase: 108-foundation
plan: 03
subsystem: lsd
tags: [lsd, validation, cli, devils-advocate]
requires: []
provides:
  - "ailsa lsd validate: mechanical devil's-advocate checks as one JSON report (exit 0/1/2, md5 of file bytes)"
  - "ailsa lsd check exits 1 when outlsd is missing"
affects: [108-07 skill text rewrite]
tech-stack:
  added: []
  patterns: ["pure stdlib text-check library, inventory parsed at the CLI layer"]
key-files:
  created:
    - src/ailsa/lsd/validate.py
    - tests/test_lsd_validate.py
  modified:
    - src/ailsa/cli/lsd.py
    - tests/test_cli_lsd.py
key-decisions:
  - "Judgement checks (grouping, detection constraints, PROP documented, G-ELIM-1, aromatic ring, G-PROP-EVIDENCE steps 2-4 and (b), G-IDENT, G-MULT) are not implemented"
  - "Any inventory problem (v1, malformed, schema error) is a CRITICAL inventory-present failure, never a crash"
requirements-completed: [FOUND-05]
duration: 25min
completed: 2026-11-29
---

# Phase 108 Plan 03: lsd validate Summary

`ailsa lsd validate` runs 18 mechanical checks on a raw .lsd file (ring exclusion, single FEXP, fragment files, sp2 parity, H budget, HSQC/HMBC consistency, correlation order, ranking prerequisites, ELIM usage, inventory presence, previous-iteration diffs, inventory accuracy/regression, hard heteroatom constraints) and reports id, severity, status, message and line numbers, plus the md5 of the file bytes.

Exit codes: 0 no CRITICAL failure, 1 CRITICAL failure, 2 unreadable file, unreadable `--previous`, or no MULT line (JSON `{"file","error"}`). `ailsa lsd check` now exits 1 without outlsd.

## Commits
- 76076c1 library `src/ailsa/lsd/validate.py` + tests (29)
- 27b9e6d CLI command, `lsd check` fix, CLI tests (21 in test_cli_lsd, 8 new for validate/check)

## Deviations from Plan
- The diff and inventory checks (planned for Task 2) were written together with the Task 1 library, so the first commit already contains them and their library tests; Task 2's commit holds the CLI, the `lsd check` fix and CLI tests.
- Inventory `applied_from_detection` entries are plain strings in the schema; prop-evidence sub-checks (a)/(c) match entries that mention the constraint line and look for "typical" (strings or dict `constraint_type`) and differing `cited_frequency`/`raw_frequency` (dict entries only). No entry shape beyond that is assumed.

## Deferred Issues
- `ruff check src/ailsa/cli/lsd.py tests/test_cli_lsd.py` reports 16 pre-existing findings (E501, B904, one import-sort) on lines this plan did not touch; the new code is clean. The plan's combined ruff command therefore does not exit 0 for those two files.
- Full-package mypy not run (one-minute rule); `mypy src/ailsa/lsd/validate.py` is clean.

## Self-Check: PASSED
Files and commits 76076c1, 27b9e6d exist; 50 tests pass.
