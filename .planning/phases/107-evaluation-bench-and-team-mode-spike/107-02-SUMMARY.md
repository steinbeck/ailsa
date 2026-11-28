---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 02
subsystem: record
tags: [mechanics, evaluation, team-gate, tokens, run-record]
requires: ["107-01"]
provides:
  - "mechanics(run_dir): pure read-only report of how a run executed"
  - "team_gate(): strict unattended-run criteria (nudge and resume caps 0)"
  - "ailsa run mechanics --run | --results [--out] [--gate]"
affects: [107-05, 107-06, 107-07]
tech-stack:
  added: []
  patterns: ["section helpers wrapped in _soft so one failure becomes an errors entry"]
key-files:
  created:
    - src/ailsa/record/mechanics.py
    - tests/record/test_mechanics.py
  modified:
    - src/ailsa/cli/run.py
    - tests/record/test_run_commands.py
key-decisions:
  - "Gate defaults read D-07 strictly: max nudges 0 and max resumes 0; DRIVER_MAX_NUDGES=2 stays an operational cap only"
  - "clean_exit for launcher_ended is judged from the record (last attempt exited, closed or validly declared, resumes within cap)"
  - "Recorded agent ids are the headline for tool attribution; inference (nearest tool.shell within 3 events, either side) is counted and labelled separately"
  - "Tokens deduplicated globally by message id; flagged incomplete on size-cap or refused-path warnings, missing transcript folder, or a spawned specialist without transcript"
requirements-completed: [EVAL-02, TEAM-01]
duration: 25min
completed: 2026-11-28
---

# Phase 107 Plan 02: Mechanics report Summary

`ailsa run mechanics` turns a run folder or a results tree into a per-run report, a table across runs and the D-07 verdict, using only the event log, fold state and copied transcripts; nothing is written into run folders and no model judges anything.

## Tasks

1. Core derivations (`7ad373d`): team (distinct specialists, spawn events, named spawns), sender-to-receiver message matrix with the specialist-to-specialist count, input classification (driver nudges, human messages, permission/idle/other waits, post-finish events ignored), runtime and attempts (mode headless, interactive or slash), models, hooks. Declaration data limited to outcome, validity, staleness, confidence.
2. Tools, tokens, gate, rendering (`6d4f1db`): fixed usability rule table, recorded vs inferred attribution, token totals per agent with dedup by message id, `team_gate`, `render_markdown`, `sample_table`, `render_table`.
3. CLI (`c906968`): `--run`, `--results`, `--out` (refused inside a run folder, exit 2), `--gate`, `--max-nudges`, `--max-resumes`, `--expect-model`, `--format`. Gate exits 1 on any failure or missing evidence.

## Verification

- 68 passed in `tests/record/test_mechanics.py` and `tests/record/test_run_commands.py`; skill guard tests (340) pass.
- ruff clean on touched files. No write path in the mechanics module (grep count 0). Nothing pushed.

## Deviations from Plan

- Minor: `ruff format` on `src/ailsa/cli/run.py` reflowed a few pre-existing lines (formatting only).
- `--max-nudges` and `--max-resumes` default to None in click and resolve to the module constants inside the command, so the module is imported lazily as the plan requires.
- Gate also takes the larger of the recorded driver-nudge count and `nudge_count` from the post file.
- Tool-to-shell inference looks at three events on either side of the tool event (nearest first), since the plan's wording was ambiguous about direction.

## Known Stubs

None.

## Self-Check: PASSED

Commits `7ad373d`, `6d4f1db`, `c906968` exist; `mechanics.py`, `test_mechanics.py` exist.
