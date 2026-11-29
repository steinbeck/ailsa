---
phase: 108-foundation
plan: 02
subsystem: fragments
tags: [fragment-search, size-guard, env-var, watchdog]
requires: []
provides:
  - "FragmentSearcher.search requires max_heavy_atoms; never returns a fragment as large as the molecule"
  - "ailsa fragment search requires --formula; JSON has heavy_atom_fraction, molecule_heavy_atoms, dropped counts"
  - "DatabaseFinder.find_fragments_database with LUCY_FRAGMENTS_DATABASE tier (no fall-through)"
  - "watchdog exports LUCY_FRAGMENTS_DATABASE and passes --remote-fragments to parity"
affects: [108-07, 108-08, 110]
tech-stack:
  added: []
  patterns: ["guard at the single choke point plus post-condition RuntimeError", "heavy atoms counted from SMILES, not stored atom_count"]
key-files:
  created: []
  modified: [src/ailsa/fragments/searcher.py, src/ailsa/fragments/models.py, src/ailsa/cli/fragment.py, src/ailsa/database/finder.py, tests/test_fragment_searcher.py, tests/test_cli_database.py, tests/test_database_finder.py, scripts/uat_watchdog.py, tests/test_benchmark_scripts.py]
key-decisions:
  - "Strict rule fragment heavy atoms < molecule heavy atoms; no fractional cap (Phase 110 decides on the emitted heavy_atom_fraction)"
  - "Ranking key (-atom_count, avg_deviation) left unchanged; ranking changes are Phase 110's to measure"
  - "Env var set but invalid: error naming LUCY_FRAGMENTS_DATABASE, no fall-through to other tiers"
requirements-completed: [FOUND-03]
duration: 20min
completed: 2026-11-29
---

# Phase 108 Plan 02: Fragment size guard and fragment DB lookup Summary

Fragment search cannot return a fragment with as many heavy atoms as the molecule: the searcher takes a required keyword `max_heavy_atoms`, counts atoms from the SMILES (dummy atoms count), drops unparseable and too-large fragments (counted and reported), and raises if its post-condition is ever violated. The CLI makes `--formula` mandatory (exit 2 without it), re-asserts the guard, and reports `heavy_atoms` and `heavy_atom_fraction` per hit.

## Commits
- 537782f: size guard in FragmentSearcher.search
- 75d7961: mandatory --formula, size fields, LUCY_FRAGMENTS_DATABASE
- 085685a: watchdog exports the fragment DB and passes it to parity

## Deviations from Plan
None. `fragment info` also gets the env-var error handling (same lookup path).

## Notes
- Pre-existing ruff findings (unused imports in tests/test_fragment_searcher.py, import order in src/ailsa/database/finder.py) not touched.
- Touched test files pass locally (102 tests across CLI, finder, searcher, parity; watchdog subset 6). Full suite deferred to Sheldon. Skill call sites get `--formula` in Plan 108-07. Nothing pushed.

## Self-Check: PASSED
