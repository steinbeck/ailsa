---
phase: 109-rework-the-case-workflow
plan: 14
subsystem: skill
tags: [skill, coordinator, monitoring, review-loop, accurate-tier]
requires: ["109-13"]
provides:
  - message-only run loop in monitoring.md (no task tools, no verdict relay)
  - ranking directive requesting the accurate shift tier and the Margin
  - Review loop stalls advisory (intervention.md, advisory-templates.md)
  - results templates without error tiers
affects: [coordinator references]
tech-stack:
  added: []
  patterns: [direct review channel with copies to the coordinator]
key-files:
  modified:
    - src/ailsa/skills/ailsa/references/monitoring.md
    - src/ailsa/skills/ailsa/references/intervention.md
    - src/ailsa/skills/ailsa/references/advisory-templates.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
key-decisions:
  - "The fixed ppm windows in the diagnose steps and advisories follow the peak widths of the run (consistent with the earlier replaced-measured rows)"
  - "No separate counter for the coverage pattern; only Review loop stalls got a new counter"
metrics:
  tasks: 2
  completed: 2026-12-07
---

# Phase 109 Plan 14: Run loop references Summary

The three coordinator references now drive the run by messages only, with no relay of the devil's advocate's verdict, an accurate-tier ranking directive, a Review loop stalls advisory, and results templates that report posterior, margin and error as facts.

## What changed

- monitoring.md: loop by messages and `ailsa run render`; "Review results" replaces the relay (copy recorded as a note, wait for the iteration signal after a pass, a single objection needs nothing, a repeated one is the stall pattern); gate refusals described as normal results; stall recovery from artefacts and `ailsa run status`; both ranking calls carry `--backend shiftpred-accurate`, the shift list and paths are embedded, Margin is requested; diagnose steps use peak widths and one data point instead of fixed ppm numbers.
- intervention.md: advisory and counter for Review loop stalls.
- advisory-templates.md: `SendMessage(to=...)` forms, results templates with posterior, margin, error and per-carbon support (no tier words), quality advisory by its primary criterion only, new review-loop advisory, anti-patterns reduced to evidenced items.
- Rule inventory: 26 rows in the private evidence table for the three files; public rows added to 109-RULES.md (10 kept, 5 replaced, 2 removed).

## Deviations from Plan

**1. [Rule 3 - Blocking] Skill term lint** - the lint flagged `devils-advocate` outside inline code and an undefined "DA" once the definition line was removed; both wrapped or spelled out. Commit 907ad78c.

Otherwise the plan ran as written. Task 1 produced only private files (no commit).

## Verification

Skill test chain (frontier, unchanged-manifest, record, answer scan, flow): 387 passed. Greps for task tools, `recipient=` and un-tiered `lsd rank` lines in monitoring.md return 0.

## Self-Check: PASSED

Commit 907ad78c exists; the three references and this summary exist.
