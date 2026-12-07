---
phase: 109-rework-the-case-workflow
plan: 18
subsystem: skill
tags: [skill, evidence-rule, loss-audit, docs]
requires: [109-17]
provides:
  - evidence rule applied to the last four command files (all 28 skill files done)
  - clean loss audit over the whole skill (22 units not found, each with a verdict)
  - complete public rule inventory with loss-audit counts
  - skill-wide sweep tests and the reworked workflow in docs/SKILLS.md
affects: [109-19]
key-files:
  modified:
    - src/ailsa/skills/ailsa/commands/dereplicate.md
    - src/ailsa/skills/ailsa/commands/predict.md
    - src/ailsa/skills/ailsa/commands/sanitise.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/skill_files.sha256
    - tests/test_skill_flow.py
    - docs/SKILLS.md
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "help.md carries no rules and is unchanged; predict keeps the fast default"
  - "The 22 lost units: 8 removed-no-evidence, 7 replaced-route, 4 found, 2 replaced-measured, 1 replaced-gate"
metrics:
  tasks: 2
  completed: 2026-12-08
---

# Phase 109 Plan 18: Remaining commands, loss audit, sweeps, docs Summary

The last four command files follow the evidence rule, the loss audit over the whole skill is clean (unresolved: 0), 109-RULES.md is complete, four skill-wide sweep tests pass, and docs/SKILLS.md describes the reworked frontier workflow.

## What was done

**Task 1** (commit 7dfe83b0): dereplicate, predict and sanitise now state the failure behind their remaining rules (tie group not resolved by order; HOSE backend for comparison only; names never on the command line; the check's exit code as the only proof). help has no rules. predict keeps the fast default and its `shiftpred-accurate` wording is unchanged. Seven kept rows added to 109-RULES.md and to the private evidence table; manifest regenerated; CHANGELOG bullet.

**Task 2** (commit 69e5fea9): inventory rebuilt against the reworked tree: 1702 old units, 1358 same, 322 reworded, 22 not found. All 22 have a verdict in the private verdicts table (8 removed-no-evidence, 7 replaced-route, 4 found, 2 replaced-measured, 1 replaced-gate). The six rules behind the removed units are all in the removal list. 109-RULES.md has the Loss audit with counts only (211 rules kept, 29 replaced, 37 removed). New tests `test_skill_wide_no_task_tools`, `test_specialists_have_sendmessage`, `test_no_measurement_markers`, `test_no_mae_tier_wording_anywhere`. docs/SKILLS.md has a new section on the workflow and a line on the sweeps.

## Deviations from Plan

**1. [Rule 3 - Blocking] Reasons files in the old format broke the audit script.** `skill_rule_inventory.py check` crashed (KeyError `id`) because seven private reasons files from earlier plans used a `rule_id`/`reason` header. They were moved (not deleted) to `superseded-2026-12-08/` in the private folder; the check then ran. No repository file changed for this.

**2. [Note] One private evidence row (the completion-message rule) merges with another kept rule; it has no row of its own in the public table.** Stated in the Loss audit.

## Open items

- `src/ailsa/lsd/validate.py` (line ~557) still warns "Excessive ELIM" above a fixed N; the skill text no longer states the ceiling (removed for lack of evidence). Needs a small code plan (not in scope here). Recorded in 109-RULES.md.
- Known: mypy cannot run on vitus; not run.

## Self-Check: PASSED

Commits 7dfe83b0 and 69e5fea9 exist; skill test chain 403 passed; `check --lost-only` prints `unresolved: 0`; no dataset numbers in 109-RULES.md.
