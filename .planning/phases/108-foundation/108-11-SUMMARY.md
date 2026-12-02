---
phase: 108-foundation
plan: 11
subsystem: infra
tags: [figshare, database, download, md5, docs, gate, parity]

requires:
  - phase: 108-foundation
    provides: figshare version 4 published (Plan 108-10), hosts aligned (108-08, 108-09)
provides:
  - "`ailsa database download` resolves the latest file through the figshare API, verifies md5, falls back to the fixed version-4 file id"
  - Docs for the repaired toolchain (ailsa check, fragment DB, generate-bond-pairs, sanitise)
  - Final phase gate on the final commit, parity without waivers
affects: [phase verification, release, README/CLAUDE.md sizes]

key-files:
  modified:
    - src/ailsa/cli/database.py
    - tests/test_cli_database.py
    - README.md
    - docs/INSTALLATION.md
    - docs/SERVER_BOOTSTRAP.md
    - docs/BENCHMARK.md

key-decisions:
  - "DATABASE_SIZE_MB = 1070 (decimal MB of 1,069,615,718 bytes, same convention as the code's api_size/1e6)"
  - "DATABASE_MD5 pinned to the new zip so even the API-less fallback is verified"

requirements-completed: [FOUND-01, FOUND-04]

completed: 2026-12-01
---

# Phase 108 Plan 11: Download via figshare API, docs, final gate Summary

**`ailsa database download` now fetches figshare version 4 through the public API with md5 verification, and the final gate on commit `624e7f0` passes: 2934 tests, hosegen-blocked sweep 0 failed, real download md5 equal, `ailsa check` exit 0 everywhere, parity exit 0 without waivers.**

## Commits (vitus master, nothing pushed)

| Commit | Content |
|--------|---------|
| `9a86693` | docs: README, INSTALLATION, SERVER_BOOTSTRAP, BENCHMARK (Task 2) |
| `84709de` | style: two ruff and two mypy findings introduced by phase work |
| `f776797` | test: `requires_hosegen` on `test_lsd_rank_end_to_end` |
| `c9cfa18` | feat: `FIGSHARE_API_URL`, `_resolve_download()`, md5 verification, tests |
| (review-fix commits) | see `108-REVIEW-FIX.md`; `DATABASE_MD5` pinned to the new zip |
| `624e7f0` | feat: download points at figshare version 4 (`DATABASE_URL` = `files/72112618`, `DATABASE_SIZE_MB` = 1070); `grep -c files/61078393` = 0 |

Pre-gates (before the upload) are recorded in `108-11-PREGATE.md`: gate at `f776797` and again at `2c84c9b` after the
code-review fixes, both within limits.

## Task 1 verification

`figshare-api-after.json`: version 4, zip md5 `3761196282634119922ac6790dc6556c`, size 1,069,615,718. `tests/test_cli_database.py`,
`test_cli_database_help.py`, `test_cli_bond_pairs.py`: 56 passed. ruff on the two files: 4 E501 findings, all pre-existing.

## Final gate (Sheldon, code `624e7f0`)

Both Sheldon checkouts (`/mnt/raid_drive/chris/lucy-ng`, `/mnt/raid_drive/chris/ailsa-106.1/repo`) fast-forwarded from bundle
`final-624e7f0.bundle` (md5 `fd82b46a...` equal both ends); heads equal vitus HEAD, status clean. (The main checkout was at
`18f608f`, the area checkout at `2c84c9b`; both fast-forwarded.)

| Check | Result |
|-------|--------|
| pytest (`pregate-final/`) | 2934 passed, 27 skipped, 1 xfailed, **0 failed** (212 s); baseline 2581/44 |
| ruff | 267 (limit 268) |
| mypy | 121 errors in 33 files (limit 121; 168 source files) |
| hosegen-blocked sweep (`nohose-final/`) | probe `None` (block active), **0 failed**, 2869 passed, 92 skipped, 1 xfailed |
| Real download (`download-final/`) | exit 0, via new code; extracted DB md5 `9820da15c71a3c4ca6064e2d82a9dd85` = inner DB md5, size 3,972,931,584; 928,443 compounds, 111,493 formulas |

Logs under `/mnt/raid_drive/chris/ailsa-108/{pregate-final,nohose-final,download-final}/`.

## `ailsa check --format json` (evidence in `~/Dropbox/develop/data/nmrdata/foundation-108/check-final-*.json`)

- Sheldon, plain ssh, from `/tmp`, no env vars: exit 0 (LSD 3.5.3 now on the non-interactive PATH; DBs found via search).
- Sheldon, with `LUCY_DATABASE` and `LUCY_FRAGMENTS_DATABASE`: exit 0 (both found via the variables).
- vitus (Knecht-2024, `~/opt/ailsa-bin`): exit 0.
- Only warn on all: nmrpipe (NUS reconstruction only).

## Parity (no `--waive`)

`parity-108-final.json`: exit 0, `fail: []`, `waived: []`, `probe_error: null`, code tree hash `db058f90...` equal on both sides, both
trees clean. Local Claude Code 2.1.332 (`/opt/homebrew/bin/claude`) = Sheldon's. WARN only: `operation_checkpoint` empty on both sides (allowed).

## Deviations from Plan

None in this finishing run. Earlier deviations (new ruff/mypy findings and one missing `requires_hosegen` marker found by the
pre-gates) were fixed as listed above. Minor slip: the first Sheldon no-env check output began with an env-var count line
(`check-final-sheldon-noenv.raw`); a clean re-run is `check-final-sheldon-noenv.json`.

## Owner follow-ups

- The prepared "Version 4" description paragraph was not added on figshare; add it with the next, licence-free version.
- CLAUDE.md § Database Reference sizes ("~830 MB download, ~2.8 GB uncompressed") are out of date (now ~1.07 GB / ~4.0 GB); `docs/AILSA-LITE.md` line 43 and a comment in `src/ailsa/identity.py` still say ~830 MB.
- `.planning/config.json` test_command and the workstation memory note still name the old vitus env.
- Pushing the public repository (GitHub steinbeck/ailsa) is the owner's decision. **Nothing was pushed.**

## Self-Check: PASSED

Commit `624e7f0` exists; evidence files exist in the private folder; Sheldon heads equal vitus HEAD.
