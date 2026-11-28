---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 05
subsystem: benchmark-tooling
tags: [team-mode, tmux-driver, interactive-run, launcher, evaluation]
requires: ["107-02"]
provides:
  - "ailsa run start --result-file PATH"
  - "blind_case_team.sh: interactive twin of the headless blind runner"
  - "team_driver.py: unattended tmux driver with recorded nudges, bounded exit fallback, own-process sweep"
affects: [107-06, 107-07, 107-08]
tech-stack:
  added: []
  patterns:
    - "seams for tmux, process table, signals and clock so the driver is tested without a real session"
    - "busy detection by executable, never by argument text"
key-files:
  created:
    - tests/case-benchmark/blind_case_team.sh
    - tests/case-benchmark/team_driver.py
    - tests/test_team_driver.py
  modified:
    - src/ailsa/cli/run.py
    - tests/record/test_launcher.py
key-decisions:
  - "The runner keeps the literal `< /dev/tty &` launch line; its test runs the script under a pty instead of adding an environment switch"
  - "Settled means finished.json, a run.finished event, or a valid non-stale declaration; /exit follows after exit_grace_s of an unchanged event log"
  - "Sweep candidates need the same pid and identical arguments as seen below this launcher, or this run's exact hooks.json settings string"
  - "driver.json is written before verify and mechanics run (mechanics reads the nudges from it) and again afterwards"
requirements-completed: []
duration: 60min
completed: 2026-11-28
---

# Phase 107 Plan 05: Unattended driver for interactive team runs

An interactive frontier run can now be started blind with the pinned binary inside a terminal, driven to its end by a tmux driver, and leaves the evidence the team gate reads (`driver.json`, `mechanics.json`, `mechanics.md`, `summary.tsv`). Nothing here ran a real model; the first real runs belong to Plan 07 on the compute host.

## Tasks

1. **`--result-file` and the team runner** (`cee9284`): `ailsa run start --result-file` writes the printed result, or an error dict on refusal, to a file (relative paths made absolute at entry). `blind_case_team.sh` derives from the headless runner: `--interactive`, `--teammate-mode in-process`, a fence with an unattended-team paragraph and no headless paragraph, no resume attempts, launcher in the background with stdin from the pane terminal, `launcher.pid`, `meta.json` with `route: team`.
2. **Driver core** (`58a380e`): `drive_case`, `is_busy`, `harness_pids`, `Tmux` wrapper, trust-dialog answer, bypass-warning abort (never an Enter), no-start detection, capped nudges with the fixed prefix, `/exit` once, second `/exit`, SIGTERM and SIGKILL only on the re-validated launcher pid.
3. **Sweep, batch, evidence** (`6154d20`): `sweep_run`, terminal `end_reason` precedence, `run_case` (verify, mechanics files), `main` with environment, git-work-tree and foreign-model refusals, signal-safe abort with lockout restore, `summary.tsv`.

## Verification

- `tests/test_team_driver.py` 31 passed; `tests/record/test_launcher.py` 44 passed (run alone); skill guard tests pass (371 together with the driver tests).
- ruff clean on all touched files. mypy not run locally (Sheldon gate). Nothing pushed.
- Greps: no `pkill`, `killall`, `BUSY_RE` or `CLAUDE_CODE_EXIT_AFTER_STOP_DELAY` in the driver; `stdin=subprocess.DEVNULL` on all four `subprocess.run` calls.

## Deviations from Plan

None in substance. Small additions: `Config.term_grace_s` (SIGTERM grace, default 20 s); `drive_case` takes an optional `stop` flag and `session_suffix` for tests; the driver passes through only `PATH`, `HOME`, `USER`, `LANG`, `LC_ALL`, `CASE_*` runner variables and `CLAUDE_*`/`ANTHROPIC_*` variables into the tmux session.

## Notes for Plan 07

- Not yet confirmed on the real host: the `=NAME:` target form for `send-keys`/`capture-pane`, and the trust and bypass screen texts matched by `TRUST_RE`/`BYPASS_RE`.
- The launcher must be confirmed to match `LAUNCHER_RE` plus the case path as seen in `ps` (the driver refuses to signal anything else).

## Known Stubs

None.

## Self-Check: PASSED

Files exist (`team_driver.py`, `blind_case_team.sh`, `test_team_driver.py`); commits `cee9284`, `58a380e`, `6154d20` exist.
