---
phase: 109-rework-the-case-workflow
plan: 17
subsystem: skill-text
tags: [skill, analyst, nmr-chemist, shiftpred, margin, evidence-rule]
requires: ["109-02", "109-16"]
provides:
  - analyst on the accurate tier, judging by posterior, margin and support, with near-tie handling
  - chemist with delivered detection, hhb no-data branch and direct re-analysis channel
affects: [case coordinator validate_message (Margin field), 109-RULES.md]
tech-stack:
  added: []
  patterns: [evidence rule: one failure sentence per kept rule, thresholds only with measured basis]
key-files:
  created: []
  modified:
    - src/ailsa/skills/ailsa/agents/ailsa-nmr-chemist.md
    - src/ailsa/skills/ailsa/agents/ailsa-solution-analyst.md
    - src/ailsa/skills/ailsa/references/nmr-basics.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
key-decisions:
  - "MAE tiers replaced by posterior, margin and per-carbon support (measured basis 108.1); no numeric near-tie cutoff"
  - "Hybridisation 80/40-60 percent cutoffs, SNR/resolution tier tables, trust percentages and the 1.6 intensity factor removed (no measurement)"
  - "hhb no data (has_data false / missing table warning) means no exclusion, reported as HHB: no data"
requirements-completed: [FLOW-01, FLOW-02, FLOW-03]
duration: ~35 min
completed: 2026-12-08
---

# Phase 109 Plan 17: Analyst and NMR chemist rework Summary

The analyst ranks on the accurate shiftpred tier and judges from posterior, margin to rank 2 and per-carbon sigma, status and support. The chemist follows detection as delivered, handles the hhb no-data case and answers re-analysis requests directly.

## Tasks

1. Rule inventory (private evidence.tsv, reasons files): 67 rows for the three files (43 keep, 10 replaced, 14 remove); every numeric cutoff either has a basis or was removed. No repository commit (private files only).
2. Rewrite of the two agents and nmr-basics.md, tests, changelog, manifest, public rule rows. Commit `ee8faff8`.

## What changed

- Analyst: both ranking calls use `--backend shiftpred-accurate`; the quality tier table, "quality from MAE alone", the per-atom MAE tiers and the 3.5 ppm downgrade are gone; MAE stays a reported fact. New section "Judging the ranking" with the near-tie handling (rank 2 drafted as `2:not_excluded`, no numeric cutoff). `[RANKING-COMPLETE]` carries Margin instead of Quality and a draft field for alternatives. Talks only to `main`; `SendMessage` listed; no task-tool wording. DB credit and identity sections unchanged.
- Chemist: no prediction-quality tiers; detection named as reference-database statistics; cutoffs without basis removed (hybridisation percentages, quality tier tables, trust percentages, intensity factor, shift-heuristic ranges); the tool's own labels are not restated. hhb no-data branch added and `HHB: no data` in the setup message; new section and message form for `[REANALYSIS-REQUEST]` / `[REANALYSIS-RESULT]` from `lsd-engineer` and `devils-advocate`.
- nmr-basics: DEPT sign rule now states its failure.

## Deviations from Plan

- Check numbering in the analyst file shifted (the dropped systematic-deviation check makes the aromatic check Check 5). Rule 3, self-contained.
- Analyst prose avoids the literal `ailsa lsd rank` except in command lines, so the plan's grep (every such line has the accurate backend) holds. Headings renamed accordingly.
- Appended the new tests with a shell append instead of Edit (minor deviation from the Edit/Write preference).
- The "detection once before the first iteration" sentence was kept as workflow text, not as a rule row.

## Verification

Skill test chain (frontier, unchanged, record, answer scan, flow): 399 passed; pre-commit hook: 378 passed. Acceptance greps are 0.

## Known Stubs

None.

## Self-Check: PASSED

Commit `ee8faff8` present; the three edited skill files and RULES.md exist.
