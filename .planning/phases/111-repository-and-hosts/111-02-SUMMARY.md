---
phase: 111-repository-and-hosts
plan: 02
subsystem: benchmark-tooling
tags: [harness, formula-file, case-insensitive]
requires: ["111-01"]
provides:
  - formula_file() / has_dataset() based on a directory listing
  - identical case-insensitive lookup block in both shell runners
affects: [tests/case-benchmark/blind_case_batch.py, tests/case-benchmark/blind_case_team.sh, tests/case-benchmark/blind_case_run.sh]
key-files:
  created:
    - tests/test_blind_case_batch.py
  modified:
    - tests/case-benchmark/blind_case_batch.py
    - tests/case-benchmark/blind_case_team.sh
    - tests/case-benchmark/blind_case_run.sh
decisions:
  - "Hyphenated name keeps precedence; only regular files count"
metrics:
  tasks: 2
  completed: 2026-12-15
---

# Phase 111 Plan 02: Case-insensitive formula-file lookup Summary

A dataset whose formula file is `MolecularFormula.txt` (any capitalisation) is now recognised by the batch, the team driver and both runners instead of being skipped or ending with `no_MF_file`.

## Commits

- b4b9dfed test(111-02): failing tests (15 failed before the fix)
- 602f94c5 fix(111-02): implementation

## What changed

- `blind_case_batch.py`: `FORMULA_FILE_NAMES`, `formula_file(cdir)` (lists the folder, regular files only, returns the real path, None on OSError), `has_dataset` = `formula_file(...) is not None`. The team driver's `bcb.has_dataset` call picks this up unchanged.
- `blind_case_team.sh`, `blind_case_run.sh`: identical block between `# >>> formula-file lookup` and `# <<< formula-file lookup`; lower-cased basename comparison, real name kept in `MF_FILE`, all expansions quoted.
- Tests assert the returned real name, so they fail with the old code on a case-insensitive Mac too; shell blocks are extracted from the scripts, checked for equality and executed with bash.

## Verification

`tests/test_blind_case_batch.py`, `tests/test_team_driver.py`, `tests/test_benchmark_scripts.py`: 169 passed, 1 skipped. `bash -n` clean on both scripts. Skill files and `tests/skill_files.sha256` untouched.

## Deviations from Plan

None.

## Out of scope (unchanged)

`src/ailsa/case/scan.py` FORMULA_FILES (lean skill) and the frontier skill's own sidecar loop in `case.md` (hash-guarded; harness runs pass the formula in the prompt).

## Known Stubs

None.

## Self-Check: PASSED
