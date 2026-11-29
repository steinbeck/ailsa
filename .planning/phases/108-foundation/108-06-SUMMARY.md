---
phase: 108-foundation
plan: 06
subsystem: cli-readiness
tags: [check, readiness, probes, FOUND-04]
requires: ["108-01", "108-02", "108-04"]
provides:
  - "ailsa check [--format text|json]: one aggregate prerequisite command (exit 0 ready, 1 required capability missing, 2 probe failed)"
  - "ailsa.readiness: CheckItem, run_checks(), exit_code() with light imports"
affects: [108-07 skill text (status and coordinator call ailsa check), 108-08 data fix, 108-11 final gate]
tech-stack:
  added: []
  patterns: ["bounded read-only immutable-URI DB probes (LIMIT 1, no aggregates)", "per-probe wrapper turns unexpected exceptions into a failed item plus exit 2"]
key-files:
  created:
    - src/ailsa/readiness.py
    - src/ailsa/cli/check.py
    - tests/test_cli_check.py
  modified:
    - src/ailsa/cli/main.py
    - src/ailsa/record/toolrec.py
    - tests/test_startup_cost.py
key-decisions:
  - "Fragment DB is a required capability (D-01)"
  - "A set LUCY_DATABASE / LUCY_FRAGMENTS_DATABASE that is not an existing .db file is a named failure with no fall-through"
  - "Dependent DB-content items report 'not checked' (fail) when the reference DB is missing, never ok"
  - "NMRPipe, python3 and installed-skill comparison are warnings only"
requirements-completed: [FOUND-04]
duration: 25min
completed: 2026-11-29
---

# Phase 108 Plan 06: `ailsa check` Summary

`ailsa check` verifies 14 capabilities (11 required, 3 warn-only) and gives a fix line for every failure. A missing reference DB fails even though `predict c13` would fall back silently to the bundled table.

## What was built

- `src/ailsa/readiness.py`: probes for ailsa, LSD, outlsd, RDKit, hosegen, reference DB (path and tier reported), hose_stats columns, hybridisation data, neighbour data, bond_pair_stats, fragment DB (ssc and ssc_bitset), plus warn-only python3, nmrPipe and installed-skill-versus-packaged comparison. RDKit and hosegen are imported only inside their probes.
- `src/ailsa/cli/check.py`: text lines `OK|WARN|FAIL  id  detail`, `Fix:` lines, `Ready.` or `NOT READY: n required check(s) failed.`; JSON with `ok`, `exit_code`, `checks`. Registered in `_COMMANDS`, group docstring, and `toolrec.EXCLUDED`.
- Tests (18 in `tests/test_cli_check.py`, synthetic DBs and shims, finder fully isolated): each capability failing in turn, old schema, zero counts, empty bond_pair_stats, bad env vars, probe error gives exit 2, nmrpipe warn keeps exit 0, CLI json and text. Startup test: registry entry and light `check --help`.

## Real run on vitus (expected failure)

`ailsa check --format json` took about 2 s and exited 1. Only `detection-hhb-data` failed ("table bond_pair_stats is empty"); the other 13 items ok, except `nmrpipe` warn (not installed). Reference DB and fragment DB were found via the search tier in `data/reference/` (legacy file names). This clears with plan 108-08.

Verification: `tests/test_cli_check.py tests/test_startup_cost.py tests/test_cli_main.py tests/record/test_tool_recording.py` 60 passed; ruff clean on touched files.

## Deviations from Plan

None - plan executed as written.

## Known Stubs

None.

## Commits

- 55550f7: readiness probes and library tests
- 39f8fa3: `ailsa check` CLI, registry, toolrec exclusion, startup tests

## Self-Check: PASSED
