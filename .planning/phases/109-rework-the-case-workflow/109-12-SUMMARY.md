---
phase: 109-rework-the-case-workflow
plan: 12
subsystem: skill
tags: [case-md, team-route, channels, gates, accurate-tier]
requires: [109-03, 109-08, 109-09, 109-10]
provides:
  - coordinator command on the named-spawn route with two direct channels
  - accurate-tier prerequisite in case and status
affects: [109-13..109-17 agents and references still mention task tools]
tech-stack:
  patterns: [named Agent spawns, push-never-pull by message, exit 3 as normal result]
key-files:
  modified:
    - src/ailsa/skills/ailsa/commands/case.md
    - src/ailsa/skills/ailsa/commands/status.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - tests/test_skill_frontier_record.py
    - tests/test_skill_flow.py
    - tests/skill_files.sha256
    - .planning/phases/109-rework-the-case-workflow/109-RULES.md
decisions:
  - "Teammates address the coordinator as main; shutdown sent as plain SendMessage to each name"
  - "The number of failed intervention cycles is removed from case.md (no source); the reference keeps the limit"
metrics:
  completed: 2026-12-07
  tasks: 2
  commit: dec27ece
requirements: [FLOW-01, FLOW-02, FLOW-03]
---

# Phase 109 Plan 12: Coordinator on the Phase 107 route Summary

case.md now forms the team with four named `Agent(` spawns, drives it by `[BEGIN]` messages, states the two direct channels in the spawn prompts, and describes exit-3 refusals and the identity and coverage gates; the accurate-tier prerequisite is in case.md and status.md.

## What was done

- Task 1: 31 rule rows (case and status) in the private evidence.tsv plus reasons tables; no repository commit.
- Task 2: case.md rewritten (474 lines, no task tools, four spawns, Margin replaces Quality, coordinator computes nothing); status.md uses `--require-accurate`; guard tests moved to `Agent(` blocks and `message=` pushes; six new flow tests; manifest regenerated; rule rows and 0.3.0 changelog bullets added.
- Tests: 378 skill tests pass in the pinned environment (commit hook also passed lint and answer scan).

## Deviations from Plan

None in substance. The model-disclosure line is now inside each spawn prompt instead of a separate append step, which keeps the prompts self-contained. Shutdown requests are plain messages by name; the Phase 107 spike does not record a structured shutdown form, so this is unverified on a live run.

## Known follow-ups (out of scope, other plans)

The four agent files and `references/monitoring.md` still mention TaskList or task tools; they belong to the later agent and reference plans.

## Self-Check: PASSED

case.md, status.md, tests, manifest and commit dec27ece exist.
