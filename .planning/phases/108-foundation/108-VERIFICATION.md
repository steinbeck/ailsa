---
phase: 108-foundation
verified: 2026-12-01T18:00:00Z
status: passed
score: 6/6 requirements verified (6/6 ROADMAP success criteria)
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  gaps_closed:
    - "FOUND-06: Unicode NFC/NFD, UTF-32, xattrs (c0434af)"
    - "FOUND-04: exit 2 detail source and exit 127 branch in status.md and case.md (6a294d3)"
    - "FOUND-01: figshare version 4 published (human item resolved)"
  gaps_remaining: []
  regressions: []
gaps: []
deferred: []
---

# Phase 108: Foundation, final verification

**Goal:** Every tool the skill relies on works on every host it runs on, and failures are loud.
**Re-verification:** yes, after the two gap fixes and the figshare upload. Code, tests and host output were re-read or re-run; SUMMARY claims were not taken as evidence.

## Result per requirement

| Req | Status | Evidence |
|-----|--------|----------|
| FOUND-01 | SATISFIED | Sheldon DB 928,443 compounds, `bond_pair_stats` 37,506 rows (parity JSON `max_rowid`, same on the Knecht-2024 vitus). `figshare-api-after.json`: version 4, `ailsa-derep.db.zip`, md5 3761196282634119922ac6790dc6556c. Outdated public schema was established (version 3 file in `figshare-api-before.json`). The re-upload followed the owner's decision. `cli/database.py` downloads via the API with md5 check. |
| FOUND-02 | SATISFIED | `tests/test_detection_hhb.py` and `test_cli_database.py` pass (part of 266 passed). Pre-pass live check on Sheldon showed `has_data: true` with real counts only when data exists. |
| FOUND-03 | SATISFIED | Fragment DB installed and readable on Sheldon, `LUCY_FRAGMENTS_DATABASE` honoured, guard and mandatory `--formula` tested (`test_fragment_searcher.py`). Owner decision D-02: strict "< molecule" bound, no cap (WR-01 skipped by decision, not a gap). |
| FOUND-04 | SATISFIED | `ailsa check --format json` exits 0 live on Sheldon from `/tmp` (just re-run) and locally with the pinned venv. `status.md` line 20 and 42 and `case.md` lines 117-119 now cover exit 1, exit 2 (detail from the JSON, stderr only if no JSON) and exit 127 (CLI missing). The earlier IN-02 gap is closed. |
| FOUND-05 | SATISFIED | `ailsa lsd validate` exists and is tested (`test_lsd_validate.py` passes); the devil's-advocate text calls the CLI. |
| FOUND-06 | SATISFIED | `sanitise/tokens.py` matches NFC, NFD and mixed forms; `redact.py` handles UTF-16 and UTF-32 with byte-order marks; `scan.py` scans xattr names and values where Python exposes them (Linux; the limit is stated in the module docstring, not silent). `tests/test_sanitise.py` passes. The earlier IN-08 gap is closed. |

REQUIREMENTS.md: all six IDs map to phase 108 and are ticked; no orphaned IDs. Every ID appears in at least one plan.

## What I re-ran myself

| Check | Result |
|-------|--------|
| `pytest` on `test_sanitise`, `test_lsd_validate`, `test_cli_check`, `test_detection_hhb`, `test_cli_database`, `test_fragment_searcher` | 266 passed, 1 skipped |
| Sheldon: `cd /tmp && ailsa check --format json` | exit 0 |
| Local pinned `ailsa check --format json` | exit 0 |
| Sheldon checkout head | `624e7f0`, the final-gate commit; local HEAD `c02f46f` differs only by docs (CLAUDE.md, AILSA-LITE.md, plan docs) |
| `parity-108-final.json` | exit_code 0, `fail: []`, no waivers, DB schema hash and row counts equal; `parity-108-knecht2024.json` also exit 0 (local tree was dirty at that time; the final file has both trees clean) |
| `figshare-api-after.json` | version 4, md5 matches `DATABASE_MD5` |
| Plan 11 final gate (from SUMMARY, logs on Sheldon, not re-run: too long) | pytest 0 failed, hosegen-blocked 0 failed, ruff 267, mypy 121, real download md5 equal |

## Anti-patterns

No unreferenced TBD/FIXME/XXX debt markers in files touched by the phase (only an `XXXX` InChIKey format example, false positive).

## Non-blocking owner follow-ups (not gaps)

- Nothing is pushed to the public repository; that is the owner's decision.
- Figshare "Version 4" description paragraph not added yet.
- `.planning/config.json` test_command and the workstation memory note still name the old vitus env; `src/ailsa/identity.py` comment may still say ~830 MB.
- nmrpipe is a warn (NUS reconstruction only) on all hosts.

## Human verification

None outstanding. The one earlier human item (figshare upload) is done and confirmed through the API evidence.

_Verified: 2026-12-01_
_Verifier: Claude (gsd-verifier)_
