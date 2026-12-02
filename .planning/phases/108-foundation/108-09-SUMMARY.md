---
phase: 108-foundation
plan: 09
subsystem: operations
tags: [vitus, sheldon, parity, lsd-3.5.3, conda-forge, host-alignment]
requires: [108-08]
provides:
  - "vitus runs LSD 3.5.3 built from Sheldon's tarball"
  - "vitus pinned environment ~/.venvs/ailsa-pinned equal to Sheldon's libraries"
  - "ailsa parity check vitus vs Sheldon exits 0 with no waivers and no FAIL"
affects: [108-11, benchmark-series]
tech-stack:
  added: []
  patterns: ["new prefix, switch link only after fingerprint match", "old links kept under dated/suffixed names"]
key-files:
  created: []
  modified: []
key-decisions:
  - "vitus follows Sheldon (benchmark host) for LSD version and library pins, not the reverse"
metrics:
  completed: 2026-11-29
requirements-completed: [FOUND-01, FOUND-03]
---

# Phase 108 Plan 09: Align vitus with Sheldon Summary

Host state only (no repo file changes): vitus now has LSD 3.5.3 and a pinned environment identical to Sheldon's, and parity passes without any waiver.

## What was done

- **LSD 3.5.3:** tarball copied from Sheldon to `~/opt/lsd-3.5.3-src/`, md5 `31e6288c...` verified, built with the tarball's own `install.sh` (MacOSX Makefile, system clang/gcc, 10 s, only compiler warnings, no flag change needed). Banner `LSD-3.5.3`. Old links kept as `~/.local/bin/LSD.3.4.9-link` and `outlsd.3.4.9-link`; new symlinks point into the build. `ailsa lsd check` exit 0; fingerprint reports lsd 3.5.3. LSD runner/integration/regression/CLI tests: 61 passed in 17 s under 3.5.3.
- **Pinned env** `~/.venvs/ailsa-pinned` (micromamba, built in a herdr pane, EXIT=0): Python 3.12.12, rdkit 2026.3.3, numpy 2.5.0, scipy 1.18.0, pydantic 2.13.4, click 8.4.2, nmrglue 0.12 (PyPI, no-deps), hosegen at the same git commit as the old env, editable ailsa. No solver conflict. Other conda-forge packages (jsonschema, requests, tqdm, pytest, pytest-cov, ruff, mypy, pandas, matplotlib, pillow) unpinned at current versions (not parity-compared). Libraries object and python.version identical to Sheldon's. Quick test set (cli_check, lsd_validate, detection_hhb, fragment_searcher, sanitise): 116 passed in 2 s. `~/.local/bin/ailsa` switched (old link `ailsa.pre-108-link`); `ailsa check` exit 0. `~/.venvs/ailsa` untouched.
- **Skill:** src/ailsa trees equal on both hosts (`689d667c...`; Sheldon checkout HEAD `8affa2e`, vitus `faae82a` is docs-only on top). `ailsa skill install ailsa --target claude --link` run on both hosts (ailsa 0.2.1).
- **Parity** (`ailsa parity check --remote sheldon ...`, no `--waive`, local Claude Code 2.1.332 equal to Sheldon's pin): exit 0, `fail: []`, `waived: []`. WARN only: dirty local tree, empty `operation_checkpoint` table on both sides (as allowed). Evidence in private `~/Dropbox/develop/data/nmrdata/foundation-108/` (`parity-108-09.json`, both fingerprints, both freeze lists).

## Deviations from Plan

None of substance. Sheldon's pip freeze via `python -m pip` failed (uv venv has no pip); used `uv pip freeze` instead. The remote parity probe found LSD without a PATH tweak (it reports `~/.local/bin/lsd`).

## Owner follow-ups

- `.planning/config.json` `workflow.test_command` and the vitus workstation memory note still name the old env `~/.venvs/ailsa`; not changed here.
- The final parity run after the last code change is plan 108-11 (tree is dirty now by design).

## Known Stubs

None.

## Self-Check: PASSED

LSD 3.5.3 banner, links, env versions, parity exit 0 all checked in-run.
