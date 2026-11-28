---
phase: 107-evaluation-bench-and-team-mode-spike
plan: 03
subsystem: record
tags: [parity, evaluation, fingerprint, ssh]
requires: []
provides:
  - "fingerprint(): one host's code tree, Python, libraries, tools, skill hashes, reference DB and fragment DB facts"
  - "compare()/warnings()/result_exit_code(): named FAIL, WAIVED and WARN lines, exit 0/1/2"
  - "check_remote(): remote fingerprint over ssh with an absolute remote ailsa path"
  - "ailsa parity fingerprint | check"
affects: [107-07]
tech-stack:
  added: []
  patterns: ["immutable read-only SQLite access with sampled-row checksums instead of a full file hash"]
key-files:
  created:
    - src/ailsa/record/parity.py
    - src/ailsa/cli/parity.py
    - tests/record/test_parity.py
  modified:
    - src/ailsa/cli/main.py
    - src/ailsa/record/toolrec.py
    - tests/test_cli_main.py
key-decisions:
  - "No tolerance in code: library patch levels and the Python patch level are compared in full; a difference passes only through --waive <field>, shown as WAIVED and stored in the JSON"
  - "skill.files and database.schema_meta are compared and reported as one field each"
  - "An unknown --waive field is refused with a usage error (exit 2)"
requirements-completed: [EVAL-03]
duration: 25min
completed: 2026-11-28
---

# Phase 107 Plan 03: Parity check Summary

`ailsa parity check --remote <alias> --remote-ailsa <abs path>` fingerprints this host and the compute host and prints one FAIL line per difference, with waivers only by explicit field name; this plan touches no real remote host (the first real run is Plan 07).

## Tasks

1. Fingerprint (`a5de2c2`): code tree hash and dirty flag, Python version and executable, key library versions, Claude Code / LSD / outlsd, installed skill hashes, reference DB (user_version, page size and count, schema_meta, DDL hash, max rowid per table, sampled-row checksums, empty tables, unsafe table names listed only) and fragment DB. DB opened `mode=ro&immutable=1`; full hash only with `--deep`.
2. Comparison and remote leg (`eba7d08`): must-equal and information-only field rules as a documented contract, WARN rules, exit-code function, `check_remote` through `_ssh` with `validate_alias`, `shlex.join` and an absolute-path requirement.
3. CLI (`3ee3249`): `parity fingerprint` and `parity check` (text or JSON, `--out`, `--waive`, `--deep`, remote path overrides), registry entry and help line, `parity` added to the tool-recording exclusion.

## Deviations from Plan

- `check_remote` has no `local_kwargs` parameter (the plan's signature listed one): the caller computes the local fingerprint, so the parameter would have been unused.
- Tasks 1 and 2 share one source file; the whole module went into the first commit and the second commit added the comparison tests, so the commit split follows the tests rather than the source lines.

## Verification

- `tests/record/test_parity.py`, `test_remote.py`, `tests/test_cli_main.py`, `tests/test_startup_cost.py`, `tests/record/test_tool_recording.py`: passed; skill guard tests (340) passed; `ruff check` clean on touched files. mypy and the real vitus-Sheldon run are left to Plan 07.

## Known Stubs

None.

## Threat Flags

None beyond the plan's threat model (alias validated, `shlex.join`, table names filtered and quoted, DB opened read-only, paths home-relative, hashes only).

## Self-Check: PASSED
