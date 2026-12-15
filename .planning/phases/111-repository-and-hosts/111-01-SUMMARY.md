---
phase: 111-repository-and-hosts
plan: 01
subsystem: benchmark-tooling
tags: [watchdog, compute-host, relaunch-guard]
requires: []
provides:
  - watchdog starts runs from /mnt/raid_drive/chris/ailsa
  - validated --remote-repo option (fallback checkout in one flag)
  - relaunch guard (RELAUNCH_HALT, halt_on_relaunch)
affects: [scripts/uat_watchdog.py, tests/test_benchmark_scripts.py]
key-files:
  modified:
    - scripts/uat_watchdog.py
    - tests/test_benchmark_scripts.py
decisions:
  - "REMOTE_REPO default is the new checkout; old checkout reachable only via --remote-repo"
  - "A case launched twice by one watchdog start and pending again halts the watchdog (per start)"
metrics:
  tasks: 2
  completed: 2026-12-15
---

# Phase 111 Plan 01: Watchdog on the new checkout and relaunch guard Summary

The watchdog now launches runs from `/mnt/raid_drive/chris/ailsa`, takes a validated `--remote-repo` for the fallback checkout, and halts with a `HALT:` line instead of launching a case a third time.

## Commits

- 30790f14 test(111-01): failing tests (new path, remote-repo, relaunch guard; old path removed from `_KEEP`)
- c10e853f fix(111-01): implementation

## What changed

- `REMOTE_REPO` set to the new checkout; the old path no longer appears in the file or in `_KEEP`.
- `RELAUNCH_HALT = 2` and `halt_on_relaunch(launched, batch)`; called in `main()` right after `batch = pending[: args.chunk]`. The message names the case, says the earlier launches left no result, and points at `<results>/summary.tsv`. The guard uses the per-start `launched_cases` list, so a restart re-allows the case.
- `--remote-repo` (absolute path, `^/[A-Za-z0-9._/-]+$`, argparse type, exit 2 otherwise) reaches `launch`, `preflight` (skill-install hint) and `parity_preflight` (`--remote-ailsa`).

## Verification

`tests/test_benchmark_scripts.py`, `tests/test_cli_skill.py`, `tests/test_freeze.py`: 131 passed, 1 skipped. `-k "relaunch or remote_repo or old_name"`: 9 passed. Ruff: clean (baseline was clean).

## Deviations from Plan

None in code. In the red phase, two of the four relaunch tests (finishing series, reset per start) passed already, as they describe behaviour that must not change; the halting test and helper test failed as intended.

## Known Stubs

None.

## Self-Check: PASSED
