---
phase: 109-rework-the-case-workflow
plan: 02
subsystem: ranking
tags: [ranking, margin, run-record]
requires: []
provides:
  - "ailsa.ranking.margin: margin_block and margin_line"
  - "top-level margin object in both ranking JSONs and the recorded ranking artefact"
affects: [109-17]
tech-stack:
  added: []
  patterns: ["additive JSON key, null where not applicable"]
key-files:
  created:
    - src/ailsa/ranking/margin.py
    - tests/test_ranking_margin.py
  modified:
    - src/ailsa/cli/lsd.py
    - src/ailsa/record/rankrec.py
    - src/ailsa/record/models.py
    - src/ailsa/data/schemas/run_ranking.json
    - tests/record/test_ranking_artefact.py
key-decisions:
  - "The quality label stays in the JSON; the skill stops citing it in a later plan"
  - "No cutoff in the margin: a fixed threshold has no measured basis"
requirements-completed: []
duration: 20min
completed: 2026-12-07
---

# Phase 109 Plan 02: Rank-1/rank-2 margin Summary

Every ranking output (nearest-line, atom-by-atom, recorded artefact) now carries a `margin` object (log evidence gap, both posteriors, MAE gap, candidate count), null for the HOSE backend and for fewer than two candidates, plus one text line after the ranking table.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 tests (red) | 710ee382 | helper cases |
| 1 impl | 2ecd4cb1 | margin_block, margin_line |
| 2 tests (red) | 110510a8 | CLI and artefact cases |
| 2 impl | c30c2d91 | wiring in lsd.py, rankrec.py, model and schema |

## Verification

- tests/test_ranking_margin.py, tests/record/test_ranking_artefact.py, test_finalize.py, test_schemas.py, tests/test_ranking_posterior.py, tests/test_ranking_assigned.py: pass
- tests/record whole folder: passed except the schema drift test, fixed by the regeneration below, then re-run green
- ruff clean on touched files; mypy not run (broken rdkit stubs on vitus)

## Deviations from Plan

**1. [Rule 3 - Blocking] Ranking model and committed schema**
- The `Ranking` artefact model forbids extra keys, so the new `margin` key failed validation. Added an optional `margin` field to `Ranking` in `src/ailsa/record/models.py` and regenerated `src/ailsa/data/schemas/run_ranking.json` (the schema drift test requires the committed copy to match). Neither file was in the plan's file list.
- Commit: c30c2d91

**2. Note on "raw" log evidence**
- The ranker stores log evidence already rounded to 3 decimals on the result objects (the raw values are not retained after ordering), so the gap is computed from those stored values, not from the rounded posteriors. Gaps below about 0.001 read as 0.

## Known Stubs

None.

## Threat Flags

None.

## Self-Check: PASSED

Files margin.py and test_ranking_margin.py exist; commits 710ee382, 2ecd4cb1, 110510a8, c30c2d91 exist.
