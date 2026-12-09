---
created: 2026-12-06
title: "DB-path consumers read COCONUT shifts.atom_index as 0-based, but COCONUT rows store 1-based numbers"
area: database
resolves_phase: 109
files:
  - src/ailsa/prediction/stats_generator.py
  - src/ailsa/fragments/extractor.py
  - src/ailsa/database/shiftpred_import.py
---

## What is wrong

Found while fixing the 108.2 code review (WR-01). `stats_generator.generate_all` (the DB-based HOSE statistics
path) and the fragment extractor pair `compounds.smiles` with `shifts.atom_index` and treat the index as a 0-based
RDKit atom index. COCONUT rows have always stored 1-based molblock numbers (repo CLAUDE.md: COCONUT atom indices are
1-based). For COCONUT compounds these consumers are therefore off by one atom.

## Impact

The shipped `hose_stats` (v5 and v6) are built from the derived SDF path, which converts correctly, so they are not
affected. Affected are `ailsa fragment build` and any rebuild of `hose_stats` through `generate_all` from the DB.
Since 108.2 the stored COCONUT SMILES is in molblock order, so the only remaining mismatch is the index base.

## Next step

Decide one convention per source (store 0-based everywhere, or convert at read time by source) and add a test that
every COCONUT shift row points at a carbon of the stored SMILES with the stored H count.

## Resolution (Phase 109)

COCONUT atom indices are converted to 0-based at read time and an invariant test checks that every shift row points at a carbon with the stored H count (plan 04); the fragment database was measured, found damaged, rebuilt and installed on both hosts with a copy on a third host (plan 19).
