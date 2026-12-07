---
phase: 109-rework-the-case-workflow
plan: 10
subsystem: skill
tags: [skill, lsd-references, rule-inventory, flow-02, flow-03]
requires: [109-07]
provides:
  - LSD references aligned with fragment search and the accurate ranking tier
  - review step in the run checklist
  - rule rows for the three LSD references
affects: [109 text plans that cite the checklist]
key-files:
  modified:
    - src/ailsa/skills/ailsa/references/lsd-reference.md
    - src/ailsa/skills/ailsa/references/lsd-search.md
    - src/ailsa/skills/ailsa/references/constraint-inventory.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
key-decisions:
  - "Single-fragment limit, ELIM ceiling and plausibility numbers, solution-count bands and the family size number removed: no evidence"
  - "One-bond artefact window now the run's own peak widths, as in the diagnostic group"
requirements-completed: [FLOW-02, FLOW-03]
duration: 25min
completed: 2026-12-07
---

# Phase 109 Plan 10: LSD references Summary

The three LSD references now describe fragment search and ranking as delivered, end the run checklist with the review step, and keep only rules that state the failure they prevent.

## Tasks

| Task | Commit |
|------|--------|
| 1 inventory of 31 rules (private evidence.tsv, outside the repository) | none (private) |
| 2 references, flow tests, rule rows, manifest | b8917c31 |

## Results

- Fragment search: size guard stated, failure branch (unavailable, continue without goodlist, no filesystem search) in lsd-search.md and the constraint-inventory first-iteration step.
- Ranking calls request `--backend shiftpred-accurate`; the HOSE ranking wording is gone.
- Checklist item 12 describes the review before every solver run, in prose, with no command that does not exist yet.
- 27 rules kept, 1 replaced, 4 removed (see 109-RULES.md). Four new flow tests pass; skill test chain 371 passed.

## Deviations from Plan

- The accurate-tier test checks lines that start a `ailsa lsd rank` command, because one prose sentence mentions the command without a call.
- The reasons templates were not generated (as in plan 07); reasons live in evidence.tsv.
- Commit trailer uses Sonnet 5.5 per the session attribution, not the Opus line of the plan.

## Known Stubs

None.

## Self-Check: PASSED

Commit b8917c31 exists; the skill tests pass.
