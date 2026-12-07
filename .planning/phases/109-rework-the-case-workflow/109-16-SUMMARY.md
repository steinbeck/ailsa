---
phase: 109-rework-the-case-workflow
plan: 16
subsystem: skill
tags: [skill, devils-advocate, validation, review-loop]
requires: [109-15]
provides:
  - validation-checks.md and inventory-validation.md reworked for recorded approval and direct verdict
affects: [109-18]
key-files:
  modified:
    - src/ailsa/skills/ailsa/references/validation-checks.md
    - src/ailsa/skills/ailsa/references/inventory-validation.md
    - src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md
    - src/ailsa/skills/ailsa/INDEX.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "Removed without evidence: the PROP-documented note, the fixed ELIM ceiling and its escalation-history gate, the three-iteration threshold for pending detection results"
  - "The md5 hash gate (G7) is replaced by the content-bound approval"
metrics:
  tasks: 2
  completed: 2026-12-08
---

# Phase 109 Plan 16: Devil's advocate check references Summary

Both check references now state the review order once (mechanical checks from `ailsa lsd validate`, judgement checks, `--approve` with `--override-reason` only for a critical check judged not to apply, then the verdict to `lsd-engineer` with `[COPY]` to `main`), carry no relay wording, and give every kept check a one-sentence "Prevents" reason.

## Tasks

1. Inventory: 33 rows (22 + 11) for the two files written to the private evidence table; observed keeps carry pointers, necessities cite the existing rule ids. No repository commit (private data only).
2. Rewrite, tests, manifest, rule rows: commit dd58be21.

## Rules

28 kept rows, 1 replaced (file-hash gate), 4 removed (listed in 109-RULES.md).

## Deviations from Plan

**[Rule 3 - consistency]** The devil's advocate agent file listed the removed checks (PROP documented, the escalation-history gate, the three-iteration threshold) and the G7 reference description; I edited those lines in `ailsa-devils-advocate.md` and `INDEX.md` so the texts agree. The manifest was regenerated in the same commit.

## Notes for later plans

`src/ailsa/lsd/validate.py` still warns on an ELIM N above 3 (code, out of this plan's scope). The reference now tells the devil's advocate to judge N from the run's history; the plan-18 audit or a code plan may align the command.

## Self-Check: PASSED

Skill test chain passed (393 tests before commit, 378 in the hook run); commit dd58be21 exists; no `relay` in either reference; `--approve` present.
