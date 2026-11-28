---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 01
subsystem: record
tags: [hooks, event-log, agent-attribution, run-record]
requires: []
provides:
  - "tool-written events carry the agent id of the Bash caller (AILSA_AGENT_ID)"
  - "synchronous PreToolUse hook (Bash) that injects the id in bound, permission-free runs"
affects: [107-02, 107-07, 109]
tech-stack:
  added: []
  patterns: ["hook rewrites tool input via updatedInput, never decides permissions"]
key-files:
  created: []
  modified:
    - src/ailsa/record/log.py
    - src/ailsa/record/hook.py
    - src/ailsa/record/hooksettings.py
    - tests/record/test_tool_recording.py
    - tests/record/test_hook.py
    - tests/record/test_hook_settings.py
key-decisions:
  - "Agent id is stamped in LockedLog._envelope for actor kind tool: one change point covers all tool-written events"
  - "Injected line uses a newline, not ';', so the agent's own leading lines keep working"
  - "tool.shell stores the agent's command with the injected first line stripped"
requirements-completed: [EVAL-02, TEAM-01]
duration: 15min
completed: 2026-11-28
---

# Phase 107 Plan 01: Agent id on tool-written events Summary

A synchronous PreToolUse hook prepends `export AILSA_AGENT_ID=<id>` to Bash commands in a bound, unfinished, permission-free run, and the event log stamps that id on every event written by an actor of kind `tool`.

## Tasks

1. Tool-written events take the agent id from `AILSA_AGENT_ID` - `730bfb9`. `agent_id_from_env()` reads exactly one variable, validated against `AGENT_ID_RE`; a preset agent id is kept; hook, launcher, agent and human actors never take it.
2. PreToolUse hook injects the agent id - `bbb2bf1`. `pre_tool_use_output()` returns `updatedInput` with every original key and only `command` changed; no permission decision anywhere (grep count 0). It declines for non-Bash, other permission modes, no bound run, finished run, bad command, invalid id, or an already-prefixed command. `main()` prints only this output, appends nothing, exits 0 on any error. The hook settings now carry 14 events (PreToolUse, matcher `Bash`, timeout 10, synchronous).

## Verification

- 407 passed across the hook, hook-settings, tool-recording, log, schema, startup-cost and skill-guard test files.
- ruff clean on all touched files. Skill files untouched. Nothing pushed.

## Deviations from Plan

None. Existing hook-settings tests that pinned 13 handlers were updated to 14 in the same commit, as the plan anticipated.

## Notes for Plan 07

Whether Claude Code honours `updatedInput` for in-process teammates under bypass mode (research assumption A3) is still unobserved; check it in the first smoke run. If not honoured, the mechanics report falls back to inferred attribution (Plan 02) and the finding is recorded.

## Known Stubs

None.

## Self-Check: PASSED

Commits `730bfb9` and `bbb2bf1` exist; touched files exist.
