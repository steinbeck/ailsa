---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 06
subsystem: benchmark-tooling
tags: [watchdog, quota, team-mode, named-helpers, parity, evaluation]
requires: ["107-02", "107-03", "107-04"]
provides:
  - "uat_watchdog.py --route headless|team|named-helpers with stdin from /dev/null on every launch"
  - "per-start overrides --model, --claude-bin, --data-dir, --max-attempts and --case-glob that reach the launch exports, the pending/model probes and the abort"
  - "terminal-marker rule: driver.json/postcheck.json with terminal true end a case for the watchdog"
  - "parity_preflight: ailsa parity check vitus vs Sheldon once per start, explicit --parity-waive only"
  - "interactive-aware abort (launcher.pid plus --interactive launchers, pane harness killed with descendants, team driver stopped)"
  - "blind_case_run.sh: mechanics.json, postcheck.json, CASE_AGENTS_FILE, CASE_HEADLESS_FENCE_FILE, route in meta.json"
  - "make_spike_agents.py: --agents JSON (real specialist prompts plus SendMessage) and named-helpers fence"
affects: [107-07, 107-08, 107-10]
tech-stack:
  added: []
  patterns:
    - "probe scripts take the case glob and data folder as optional trailing arguments with benchmark defaults"
    - "end state as a terminal marker file the watchdog reads, separate from the D-07 gate"
key-files:
  created:
    - tests/case-benchmark/make_spike_agents.py
  modified:
    - scripts/uat_watchdog.py
    - tests/case-benchmark/blind_case_run.sh
    - tests/test_benchmark_scripts.py
key-decisions:
  - "The abort kills a non-group-leader harness by pid plus descendants collected before the first signal; group kill stays for leaders"
  - "A marker with end reason aborted counts as aborted; every other end reason counts as done and is logged as ended without a settled result"
  - "Parity preflight runs after the first real preflight and is skipped in --dry-run with a log line"
  - "Headless end_reason is derived from launch.json: signal aborted, result_declared declared, time_limit/deadline deadline, else closed"
  - "Path options (--claude-bin, --data-dir, --agents-file, --fence-file) must be absolute without shell characters"
requirements-completed: []
duration: 55min
completed: 2026-11-28
---

# Phase 107 Plan 06: Watchdog and runner for both spike routes

The quota watchdog now drives headless, team and named-helper batches, stops interactive runs safely, accepts smoke-run overrides with matching probes, stops relaunching cases that ended with a terminal marker, and refuses to start when vitus and Sheldon differ without a named waiver. The headless runner leaves the same post-run evidence as the team driver, and a generator builds the named-helper agent definitions without touching the guarded skill. Nothing ran against Sheldon or a real model.

## Tasks

1. **Watchdog stops interactive team runs** (`3632994`): the launcher pattern accepts `--headless` and `--interactive`; `ps_rows` and `descendants` let a harness that shares the pane's group be killed with its children; the abort and `chunk_running` cover `team_driver.py`. Live tests: team launcher via recorded pid, pane harness plus child, foreign interactive process and other-run harness survive.
2. **Routes, overrides, case glob, end markers, parity** (`3d2677d`): see the provides list. Probe, model check and abort follow the effective data folder and glob; a listed case that the glob does not match exits 2 before any ssh call.
3. **Headless runner evidence and named helpers** (`86814d2`): `postcheck.json` (terminal, end_reason, verify, leftover, exit_path) after every run and on the three early refusals, `mechanics.json`, `--agents` and fence replacement, `make_spike_agents.py`.

## Deviations from Plan

None - plan executed as written. One reading choice: the plan names a "declined-outcome run gives closed" case, but a declared declined outcome is `result_declared` and therefore maps to `declared`; the test for `closed` uses a harness that declares nothing.

## Known Stubs

None.

## Verification

`pytest tests/test_benchmark_scripts.py tests/test_skill_files_unchanged.py tests/test_skill_frontier.py` pass (98 and 308 tests); ruff clean on touched files; `git diff -- src/ailsa/skills` empty; nothing pushed.

## Self-Check: PASSED
