---
phase: 109-rework-the-case-workflow
plan: 32
subsystem: skill
tags: [time-budget, skill-text, gap-closure]
requires: ["109-31"]
provides:
  - "coordinator and engineer rules that use `ailsa run budget`"
  - "skill version 0.3.2"
affects: [src/ailsa/skills/ailsa/]
key-files:
  modified:
    - src/ailsa/skills/ailsa/commands/case.md
    - src/ailsa/skills/ailsa/references/monitoring.md
    - src/ailsa/skills/ailsa/references/run-record.md
    - src/ailsa/skills/ailsa/agents/ailsa-lsd-engineer.md
    - src/ailsa/skills/ailsa/INDEX.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/test_cli_skill.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "Stages and numbers come from the tool; the skill names no fixed times"
  - "Reasons say time budget; a test scans every reason string in the skill"
metrics:
  tasks: 2
  completed: 2026-12-09
---

# Phase 109 Plan 32: time budget skill texts Summary

The coordinator reads `ailsa run budget` at the start and on every wake, starts no new iteration in the reserve, waits for none in the closing time, and declares the best result reached (or closes the run with a "time budget" reason) before the limit; the LSD engineer caps every solver round at the longest solver timeout the tool reports and starts none under 60 s. Skill version 0.3.2.

## Commits

- 0da3f59a test: 7 coordinator tests (all failed first)
- 74c4dc21 feat: case.md (start_record, monitor_progress, headless caveat, terminate_team), monitoring.md section "Time budget", run-record.md rows
- test commit for the engineer rule, spawn prompt and version (4 tests failed first)
- 2bdd6060 feat: engineer bullet, spawn line, version 0.3.2, changelog, five rule rows

## Verification

Skill test set (six files): 449 passed; skill lint, answer scan and hash guard green; manifest regenerated in both feat commits. case.md: 495 lines. No CASE numbers in 109-RULES.md. Private evidence table: 292 rows before, 297 after (five appended).

## Deviations from Plan

None. Commit trailers use the attribution line given in the session reminder (Claude Sonnet 5.5) rather than the older line named in the plan.

## Known Stubs

None.

## Self-Check: PASSED
