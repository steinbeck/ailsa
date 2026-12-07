---
phase: 109-rework-the-case-workflow
plan: 15
subsystem: skill-agents
tags: [review-loop, devils-advocate, lsd-engineer, evidence-rule]
requires: ["109-08", "109-14"]
provides:
  - "LSD engineer sends every solver input to the devil's advocate as a review request and runs the solver only after approval of that file"
  - "Devil's advocate approves with `ailsa lsd validate --approve`, answers the engineer directly with a copy to `main`, records the identity verdict itself"
affects: [109-16, 109-17]
tech-stack:
  added: []
  patterns: ["direct review loop with copy to the coordinator", "approval bound to file content"]
key-files:
  created: []
  modified:
    - src/ailsa/skills/ailsa/agents/ailsa-lsd-engineer.md
    - src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
key-decisions:
  - "The no-follow-up rule on terminal messages was removed (no evidence); the revised-suffix form stays as a format"
  - "Numbers in HMBC batch selection and in the conversion size were removed (no source); criteria stay in words"
requirements-completed: [FLOW-01, FLOW-02, FLOW-03]
duration: 35min
completed: 2026-12-07
---

# Phase 109 Plan 15: Engineer and devil's advocate review loop Summary

Both agents now describe and carry out the direct review loop: a review request for every solver input, approval by command, a direct reply plus a copy to the coordinator, a recorded identity verdict, and a direct channel to the NMR chemist.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 inventory | private (evidence.tsv, two reasons files) | 40 rows for the two agents with decisions |
| 2 rewrite, tests, manifest | dfe00725 | agents reworked, 5 new tests, 33 rule rows, changelog, manifest |

## Verification

- Skill test chain (frontier, files_unchanged, frontier_record, answer_scan, flow): 392 passed.
- Greps: no task-tool or team_name wording and no "relays the decision" in either file; `SendMessage` is in the frontmatter of both (line 13 and 14).
- Agent files: 388 and 451 lines.

## Deviations from Plan

- `tests/test_skill_frontier_record.py` needed no change: its pins (`[BEGIN] G-IDENT`, `{work_dir}/iteration_`, `--purpose family`) still hold.
- The commit trailer uses the attribution line given for this session (Sonnet 5.5) instead of the one in the plan text.

## Deferred Issues

- `references/inventory-validation.md` still describes a hash check (G7, md5) that the content-bound approval replaced; the devil's advocate file marks it superseded. The reference is outside this plan's files; a text plan should align it.

## Known Stubs

None.

## Threat Flags

None. T-109-54 to T-109-57 are handled as planned (direct reply with copy, approval by command with override reason, no private data in texts).

## Self-Check: PASSED

Both agent files, 109-RULES.md and the manifest exist and the commit dfe00725 exists.
