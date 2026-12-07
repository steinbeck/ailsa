---
phase: 109-rework-the-case-workflow
plan: 04
subsystem: database
tags: [atom-index, coconut, fragments, sheldon-rebuild]
requires: []
provides:
  - source-aware 0-based atom indices from both DB iterators
  - measured finding that the installed fragment DB was built through the faulty path
  - full fragment rebuild from reference DB v6 running on Sheldon (finished and installed by plan 19)
affects: [fragments, prediction/stats_generator, plan 109-19]
tech-stack:
  added: []
  patterns: ["convert at read time by compounds.source; stored v6 data not renumbered"]
key-files:
  created: [tests/test_atom_index_base.py]
  modified: [src/ailsa/database/manager.py]
key-decisions:
  - "COCONUT rows converted (atom_index - 1) in a single helper used by both iterators; other sources pass through"
  - "NMRShiftDB base could not be measured: its rows carry no SMILES in v6, so the iterators never yield them; left unchanged"
requirements-completed: [FLOW-02]
duration: ~45 min
completed: 2026-12-07
---

# Phase 109 Plan 04: Atom-index base in the DB path Summary

COCONUT 1-based `shifts.atom_index` is now converted to RDKit indices at read time in both DB iterators, and the installed fragment DB was measured as built through the faulty path; a full rebuild from reference DB v6 runs on Sheldon.

## Task 1: iterator fix (commits dcf77e61 test, ba45ead6 fix)

- Base check on the v6 DB, 30 random compounds per source, rows with a stored hydrogen count:
  - COCONUT: 874 rows, match under 0-based reading 33.2 %, under 1-based reading 100.0 %. Base is 1-based.
  - NMRShiftDB: 390 rows, 0.0 % under both. Cause: all 33,344 NMRShiftDB compounds have an empty SMILES, so no atom order exists to check against; both iterators skip empty SMILES and never yield them. No conversion applied (documented in the helper docstring).
- `_rdkit_index(source, atom_index)` in `src/ailsa/database/manager.py`, called by `iter_compounds_with_shifts` and `iter_compounds_with_shifts_from`; None stays None.
- Four tests: both iterators 0-based for COCONUT; every converted index is a carbon with the stored H count; other sources and NULL pass through; fragment extraction from yielded data equals extraction from the hand-written 0-based list and attaches the carbonyl shift to a carbonyl environment.
- Red confirmed first (3 of 4 failed), then green. `test_database`, `test_fragment_db`, `test_database_shiftpred_import`, `test_hose_stats_generator` and the new file pass (92 and 54 tests). ruff clean on the changed files (one pre-existing E501 at manager.py line 804 is not from this change). mypy not run (cannot run on vitus).
- Consumers, shiftpred_import and the derived-SDF path unchanged.

## Task 2: measurement and rebuild

- Invariant: aromatic-only SSC rows (smiles matches `[c0-9()]+`) with any shift outside 95..170 ppm.
- Installed fragment DB on vitus (built February 2026, 2,385,146 SSCs): 29 of 66 aromatic-only rows violate = 43.9 %.
- Positive control (2000-compound sample, frozen fixed code, reference DB v6, built on Sheldon): 0 of 16 = 0.0 %; self-search recall 100/100.
- Decision: DAMAGED (at least five times the control and above 5 %). Caveat: the counts are small because few SSC SMILES are aromatic-only. Decision note in the private folder `decision.txt`.
- Sample: 2000 compounds, 24 s wall, 89 compounds/s. Eligible compounds 1,075,213 (all COCONUT with shifts) gives an ETA of about 3.5 h, probably 3 to 6 h with growing deduplication.
- Frozen code: `git archive` of ba45ead6 into a fresh build-src folder on Sheldon; import path verified to point into it. Sheldon checkout fast-forwarded to local HEAD ba45ead6 by bundle.
- Rebuild started 2026-12-07 22:12:44 UTC via `run_build.sh` (nice 10, nohup, load about 13 of 80): writes `STATUS` (`started=`, `exit=`, `md5=`, `ponder_md5=` or `ponder=failed`, `finished=`), output `ailsa-fragments-v6.db`, rsync to Ponder with md5 read back there. First minute: STATUS written, DB file and build.log growing.
- How to check: on Sheldon `cat /mnt/raid_drive/chris/ailsa-109/fragments/STATUS` and `tail -c 300 .../build.log`. Plan 19 waits for `exit=0` and equal `md5`/`ponder_md5`, then installs.
- Existing fragment DBs (vitus: 605,306,880 bytes, 19 Feb) untouched.

## Deviations from Plan

- NMRShiftDB base not measurable (see above); no conversion applied. Not a rule deviation, an unresolvable branch of the plan's measurement.
- Observation, not fixed: about 370 RDKit "Can't kekulize" and "non-ring atom marked aromatic" warnings per 2000 sample compounds in the build log; skipped count stays 0. Candidate for a later look.

## Known Stubs

None.

## Self-Check: PASSED

Commits dcf77e61 and ba45ead6 exist; tests/test_atom_index_base.py present; Sheldon STATUS has `started=`.
