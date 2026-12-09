---
created: 2026-12-06
title: "coconut v6: one benchmark answer's COCONUT entry is revoked in the dump"
area: database
resolves_phase: 109
files:
  - .planning/phases/108.2-fresh-coconut-export-as-structure-source/108.2-MEASUREMENT.md
---

## What got worse

One of 129 answers present as COCONUT compounds in v5 (122 of 257 benchmark rows) has its COCONUT entry revoked in the December dump, so it is absent from the COCONUT part of v6. Reason class: revoked in dump (no removal list, no damage). The answer is still present through NMRShiftDB, so no dereplication run is affected.

## Hypothesis

A curation decision in COCONUT; the structure matches a measured compound, so the revocation may be worth a question to the COCONUT team.

## Next step

Outside AILSA: a private note for COCONUT curation exists. Nothing goes back into the database (answer key never shapes the DB) and nothing is posted to COCONUT from this repository.

Private file: ~/Dropbox/develop/data/nmrdata/coconut-1082/grading/curation-note.md

## Resolution (Phase 109)

Carried as context for the database switch; no action needed in this phase.
