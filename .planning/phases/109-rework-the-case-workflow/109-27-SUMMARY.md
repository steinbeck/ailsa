---
phase: 109-rework-the-case-workflow
plan: 27
subsystem: skill
tags: [skill, review-loop, run-record]
requires: [109-23, 109-26]
provides:
  - devil's advocate leaves a recorded check result for every reviewed file version
  - coordinator reads review results and recurring objections from the record
affects: [skill version 0.3.1]
key-files:
  modified:
    - src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md
    - src/ailsa/skills/ailsa/commands/case.md
    - src/ailsa/skills/ailsa/references/monitoring.md
    - src/ailsa/skills/ailsa/references/loop-patterns.md
    - src/ailsa/skills/ailsa/references/advisory-templates.md
    - src/ailsa/skills/ailsa/references/run-record.md
    - src/ailsa/skills/ailsa/references/validation-checks.md
    - src/ailsa/skills/ailsa/INDEX.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/skill_files.sha256
    - tests/test_skill_flow.py
    - tests/test_cli_skill.py
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "Recorded validation result is the coordinator's copy; [COPY] stays welcome (D-14)"
metrics:
  tasks: 2
  completed: 2026-12-08
---

# Phase 109 Plan 27: Review results through the record Summary

The devil's advocate now runs `ailsa lsd validate` on every file version it reviews (also a stale path it blocks), and the coordinator reads review results, recurring objections and the smoke checkpoint from the progress log; the `[COPY]` message stays welcome.

## Commits
- c76425f2: devil's advocate, validation-checks, case.md spawn prompt, version 0.3.1, changelog, manifest
- aa27e42c: monitoring, loop-patterns, advisory-templates, run-record, case.md, rule rows, manifest

## Tests
Both new skill-flow tests failed before the edits and pass after. Skill test set: 432 passed. case.md is 475 lines.

## Deviations from Plan
- [Rule 3] `tests/test_cli_skill.py` pinned version 0.3.0; updated to 0.3.1.
- [Rule 3] Skill lint rejects the bare role token `devils-advocate`; the rendered progress-log lines are written in inline code.

## Notes
- Rule rows updated (R-da-14, both R-case-27, R-loop-02); new kept row R-da-17 (run-record) added, matching row in the private evidence table. No dataset numbers in 109-RULES.md.
- No stubs, no new threat surface.

## Self-Check: PASSED
