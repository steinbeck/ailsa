---
phase: 110-comparison-run
plan: 02
subsystem: measurement
tags: [benchmark, pre-flight, smoke-run, parity]
requires: [110-01]
provides:
  - recorded measured state (commit, skill checksum, guard tests) equal on both hosts
  - stand-alone parity exit 0
  - smoke run outside the sample under full pass conditions, gate exit 0, limit 10800 from the record
  - grader parse check on a skill 0.3.2 result and the grader timing
affects: [110-03, 110-04, 110-05]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-02-SUMMARY.md
  modified:
    - .planning/phases/110-comparison-run/110-COMPARISON.md
decisions:
  - "Measured commit fb9dc277 (both compute-host checkouts); no bundle needed (code diff empty)"
  - "Watchdog started with the AILSA tool folder first on PATH (the maintainer shell otherwise finds an older LSD copy and parity fails on the LSD version)"
  - "Grading of the passes runs in the foreground: 1 s for the smoke run, about 50 s extrapolated to 50 runs"
metrics:
  tasks: 2
  completed: 2026-12-10
---

# Phase 110 Plan 02: Pre-flight and smoke run

Executed inline in the main lane. Labels only; no dataset names.

## Task 1: pre-flight

- Local HEAD `568fdc69`; both compute-host checkouts at `fb9dc277` (= measured commit); code diff over `src`, `scripts`, `tests`, `pyproject.toml` empty.
- Skill 0.3.2; checksum of `tests/skill_files.sha256` `dc47dae9…`; guard tests 340 passed.
- Datasets on the compute host: present 25, leaky 0; sample, pass-1 and pass-2 case lists copied (25 lines each, same sorted md5).
- Compute host load about 30/80 threads, RAID 60 %; 7-day quota 34 % (resets 2026-12-15 03:00 UTC).
- Parity: first attempt exit 1 on `tools.lsd.version` only (local 3.4.9 vs 3.5.3), because the Bash tool's `PATH` lacked `~/opt/ailsa-bin` and an older LSD copy came first. Second attempt with the tool folder first: exit 0, accurate tier loads on both sides, DB fingerprint, fragments, code tree, Claude Code 2.1.332 and LSD 3.5.3 equal; known warnings only.

## Task 2: smoke run

- Watchdog in its own herdr pane (with the `PATH` fix), team route, `--deadline 10800 --seven-day-max 50`; watchdog parity preflight clean; launched at once.
- Limit check: `limit_s 10800`, source record.
- Run ended after 12 minutes by declaration (outcome proposal, closed by the agent, margin 10 085 s).
- Gate `--gate --flow --expect-model claude-opus-5-5`: exit 0, all 18 criteria true; 3 solver starts and passes; 0 nudges, 0 resumes; 4 specialists; one final-checks refusal resolved by the agents; 73.5k output tokens.
- Classifier: `covered=1 of 1 model_ok=1 claude_ok=1 limit_ok=1`.
- Grader: corrections line present (2 corrections applied), 3 candidates extracted, graded verdict produced (not reported: the smoke dataset is outside the measurement). `grader_seconds_smoke=1`, `grader_seconds_x50=50`.
- Orphan and tmux checks on the compute host clean; pane closed; backup-host copy equal (smoke 91 files, report 4 files, byte sums equal).
- Report section "Pre-flight and smoke run (before pass 1)" committed (`dff14653`); leak check all zero.

## Deviations

- [Rule 3, environment] Parity failed once on the LSD version because of the maintainer shell's `PATH`; fixed by putting `~/opt/ailsa-bin` first for the parity call and the watchdog pane. No code change.

## Self-Check: PASSED
