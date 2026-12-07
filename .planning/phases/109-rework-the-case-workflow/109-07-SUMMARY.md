---
phase: 109-rework-the-case-workflow
plan: 07
subsystem: skill
tags: [skill, rule-inventory, diagnostic, flow-03]
requires: []
provides:
  - rule inventory method and tooling (verdicts, private snapshot)
  - 109-RULES.md with first rows (diagnostic file group)
  - frontier skill 0.3.0, tests/test_skill_flow.py
affects: [109 text plans 10, 12-18]
tech-stack:
  added: []
  patterns: [one failure sentence per kept rule; removal list for rules without evidence]
key-files:
  created: [tests/test_skill_flow.py, .planning/phases/109-rework-the-case-workflow/109-RULES.md]
  modified:
    - scripts/skill_rule_inventory.py
    - tests/test_skill_rule_inventory.py
    - src/ailsa/skills/ailsa/agents/ailsa-diagnostic.md
    - src/ailsa/skills/ailsa/references/diagnose-zero-solutions.md
    - src/ailsa/skills/ailsa/references/diagnose-solution-explosion.md
    - src/ailsa/skills/ailsa/references/diagnostic-report.md
    - src/ailsa/skills/ailsa/INDEX.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_cli_skill.py
    - tests/skill_files.sha256
key-decisions:
  - "Numeric cutoffs without evidence (artefact tolerance, ratio bands, ELIM ceiling, threshold steps, report counts) removed or replaced by peak width and one data point"
  - "Phase 106 reasons count as phase-report evidence for procedural rules"
requirements-completed: [FLOW-03]
duration: 40min
completed: 2026-12-07
---

# Phase 109 Plan 07: Rule inventory and diagnostic group Summary

Rule inventory method fixed in 109-RULES.md and applied to the diagnostic specialist and its three references; skill is now 0.3.0.

## Tasks

| Task | Commit |
|------|--------|
| 1 inventory verdicts and CHANGELOG exclusion (script + tests) | fc6bd28b |
| 1 method in 109-RULES.md | b08c9793 |
| 2 diagnostic files rewritten, 0.3.0, flow test, manifest | d2dc07e5 |

Private (outside the repository): `~/Dropbox/develop/data/skill-rule-inventory-109/` holds the old-tree snapshot from cdab46dc, inventory.tsv, pairs.tsv, evidence.tsv (30 rules with pointers) and empty reasons templates for the four files.

## Results

- 25 rules kept, 1 replaced, 7 removed (see 109-RULES.md); removed: fixed finding/fix counts, 1.5 spacing factor, ELIM ceiling of 3, ratio bands with expected counts, threshold steps and window numbers, style rule on citing references.
- Rules section of the agent merged with the duplicate anti-pattern list; spawn wording now "spawns you with `Agent`".

## Deviations from Plan

- The inventory covers 29 old files (the plan said 28); the excluded CHANGELOG is listed as the one excluded file.
- Commit trailers use Sonnet 5.5 as the session's attribution reminder prescribes, not the Opus line of the plan.
- The `todo` reasons templates were generated but left empty; reasons live in evidence.tsv.

## Known Stubs

None.

## Self-Check: PASSED

Commits fc6bd28b, b08c9793, d2dc07e5 exist; the six skill test files pass (394 tests).
