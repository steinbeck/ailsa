---
phase: 109-rework-the-case-workflow
plan: 09
subsystem: run-record
tags: [gates, finalize, identity-review, coverage, devils-advocate]
requires: ["109-01"]
provides:
  - "gate 2: `ailsa run finalize` refuses (exit 3) a proposal in frontier runs without an identity verdict for the declared structure and, where multiplicity was ambiguous, a coverage PASS"
  - "`ailsa run gate identity|coverage` record the verdicts, with role rules and the D-12 evidence check for `unavailable`"
affects: [109-12, 109-13, 109-15]
tech-stack:
  added: []
  patterns: ["verdict bound to canonical SMILES, not to a ranking id", "gate read errors fail open with gate_error; the refusal itself is never wrapped"]
key-files:
  created:
    - tests/record/test_finalize_gates.py
    - tests/record/test_run_gate_cmd.py
  modified:
    - src/ailsa/record/finalize.py
    - src/ailsa/cli/run.py
key-decisions:
  - "New helper finalize.ranking_candidate reads one candidate's SMILES from a ranking artefact; the verdict command uses it instead of duplicating the parser"
  - "A flagged verdict never blocks; an unavailable verdict passes the gate only while unavailable_evidence still holds at finalize time, and then adds the automatic caveat plus warning identity_review_unavailable"
requirements-completed: []
duration: 20min
completed: 2026-12-07
---

# Phase 109 Plan 09: Final-checks gate and verdict commands Summary

In frontier runs a proposal can only be declared after the devil's advocate recorded an identity verdict for that structure (or the coordinator recorded an evidenced "unavailable"), and after a coverage PASS when a multiplicity-ambiguous record exists.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 tests (red) | ba3747ff | 13 failing tests of the verdict commands |
| 1 impl | 8ae6cf27 | `ailsa run gate identity` and `coverage`, `ranking_candidate` helper |
| 2 tests (red) | 1780de33 | 7 failing and 8 baseline gate-2 tests |
| 2 impl | 2752a658 | `_final_checks` in `finalize_run`, exit 3 in `finalize_cmd` |

## Verification

- tests/record/test_finalize_gates.py, test_run_gate_cmd.py, test_finalize.py, test_run_commands.py: 116 passed
- ruff clean on all touched files

## Deviations from Plan

None in behaviour. mypy cannot run on vitus (broken rdkit stubs); type hints written for strict mode but unchecked.

## Known Stubs

None.

## Threat Flags

None. T-109-35 to T-109-39 handled as planned (role rule, evidence for unavailable, SMILES binding, fail open).

## Self-Check: PASSED

Files tests/record/test_finalize_gates.py, tests/record/test_run_gate_cmd.py exist; commits ba3747ff, 8ae6cf27, 1780de33, 2752a658 exist.
