---
phase: 109-rework-the-case-workflow
plan: 13
subsystem: skill
tags: [skill, gates, loop-patterns, run-record]
requires: [109-09, 109-12]
provides:
  - coverage and identity verdict recording in the coordinator gates reference
  - silent devil's advocate path ending in a recorded unavailable verdict
  - loop patterns without the fixed shift-error trigger, plus Review loop stalls
affects: [coordinator-gates.md, loop-patterns.md, run-record.md, multiplicity-ambiguity.md, smoke-test.md]
key-files:
  modified:
    - src/ailsa/skills/ailsa/references/coordinator-gates.md
    - src/ailsa/skills/ailsa/references/loop-patterns.md
    - src/ailsa/skills/ailsa/references/run-record.md
    - src/ailsa/skills/ailsa/references/multiplicity-ambiguity.md
    - src/ailsa/skills/ailsa/references/smoke-test.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_frontier_record.py
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "Fixed ppm trigger of the quality pattern removed (D-07, measured basis); plausibility is the only criterion"
  - "Silent devil's advocate: asked twice, then unavailable on the CLI's evidence; reply without recording counts the same (D-12)"
metrics:
  tasks: 2
  completed: 2026-12-07
---

# Phase 109 Plan 13: Coordinator references Summary

Gate references now describe the recording side of both gates (`ailsa run gate coverage` and `ailsa run gate identity`), the silent-devil's-advocate rule ends every path in a recorded verdict, the fixed 4-ppm trigger is gone, and a "Review loop stalls" pattern was added.

## Accomplishments

- coordinator-gates.md rewritten: `SendMessage(to=...)` forms, coverage verdict recorded after the ledger note, G-IDENT request carries SMILES (rank N) and the ranking id, the devil's advocate records its own verdict, flags become caveats, and a new section covers a silent devil's advocate (two requests, or two replies without a recorded verdict, then `--verdict unavailable`).
- loop-patterns.md: OR trigger removed with its measured reason; new Review loop stalls pattern (same blocking check ids or the same concern in two consecutive copies); MAE wording removed from the coverage pattern.
- run-record.md: validation notes from the copies, `Margin:` in the ranking note, gate verdict commands, new section "Gates and refusals" (exit 3).
- multiplicity-ambiguity.md and smoke-test.md: recorded coverage verdict named, reasons added, team wording adjusted.
- Evidence rule: 23 inventory rows in the private evidence.tsv (21 keep, 2 replaced); public rows in 109-RULES.md (kept and replaced tables), no dataset numbers.
- Tests: guard pin switched to `to="solution-analyst"`, five new flow tests; manifest regenerated. Skill test chain: 382 passed.

## Task Commits

1. Task 1 (private inventory rows): no repository commit (data outside the repo).
2. Task 2: f4c5b335 refactor(109-13)

## Deviations from Plan

- Rule 3: the lint forbids references naming other files, so the review-loop action says "the coordinator's monitoring checks" instead of naming the monitoring and intervention references; the advisory template is left to plan 14.
- Capital-letter emphasis lint hit "CRITICAL" in the new pattern; reworded to "blocking check ids".
- Commit trailer follows the session's attribution instruction (Claude Sonnet 5.5), not the plan's older line.

## Known Stubs

None.

## Self-Check: PASSED

Commit f4c5b335 exists; five references and tests present; skill tests green.
