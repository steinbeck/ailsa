---
phase: 109-rework-the-case-workflow
plan: 11
subsystem: record
tags: [mechanics, gates, channels, flow-criteria, docs]
requires: ["109-01", "109-09"]
provides:
  - "mechanics report sections: channels and gates"
  - "ailsa run mechanics --gate --flow criteria"
  - "docs/RUN-RECORD.md Gates section"
affects: [109-19, phase-110]
tech-stack:
  added: []
  patterns: ["flow criteria are None (fail) when their section failed"]
key-files:
  created: []
  modified:
    - src/ailsa/record/mechanics.py
    - src/ailsa/cli/run.py
    - tests/record/test_mechanics.py
    - tests/record/test_run_commands.py
    - docs/RUN-RECORD.md
key-decisions:
  - "Exit 3 counted as gate refusal before the unusable branch; per-agent `refused` key appears only when nonzero so existing by_agent shapes stay identical"
  - "--flow without --gate is a usage error"
  - "Unavailable identity reviews are only counted (warning), never a criterion"
requirements-completed: [FLOW-01]
duration: ~25 min
completed: 2026-12-07
---

# Phase 109 Plan 11: Channels, gates and flow criteria in mechanics Summary

The mechanics report now shows the two direct channels and every gate decision, and `--gate --flow` adds the five phase criteria; `--gate` alone is unchanged.

## What was built

- `_channels`: review requests/replies, `[COPY]` copies, chemist requests/replies, off-route directions (warning only), and DA results without a following copy.
- `_gates`: decisions by gate and verdict, refusals, longest refusal run, unresolved refusals (solver-input, final-checks), solver starts vs passes, final passed, unattributed/error/identity-unavailable warning counts.
- `_tools`: exit code 3 counts as a gate refusal (total `gate_refusals`, per-agent `refused`), not as unusable.
- `team_gate(..., flow=True)`: review_loop_both_directions, da_results_copied, gate_decisions_recorded, no_gate_stall, no_gate_errors.
- Markdown report gets Channels and Gates tables; sample table gets review_loop, copies, gate_refusals, identity_unavailable.
- CLI `--flow`; docs section "## Gates", mechanics and command updates.

## Commits

- f9d52b63 test: failing tests (RED)
- 69c50e21 feat: mechanics channels, gates, `--flow` (GREEN)
- 432111d4 docs: gates, verdict commands, flow criteria

## Verification

tests/record/test_mechanics.py (45 passed) and tests/record/test_run_commands.py (56 passed), run separately; ruff clean on the touched files. mypy not run (cannot run on vitus).

## Deviations from Plan

- [Rule 3] A CLI test was added to tests/record/test_run_commands.py (not in the plan's file list) because the CLI helper lives there.
- The `refused` per-agent key is added lazily, so an existing test asserting the exact by_agent row stays valid.
- `_no_run_report` unchanged: it already fails with `missing: ["run"]`.

## Known Stubs

None.

## Self-Check: PASSED
