---
phase: 109-rework-the-case-workflow
plan: 22
subsystem: record
tags: [gates, review-fixes, gap-closure]
requires: ["109-20"]
provides:
  - verdict- and role-filtered gate readers
  - approval that survives the gate's own decisions
  - re-hash of the solver input right before launch
affects: [src/ailsa/record/gates.py, src/ailsa/record/finalize.py, src/ailsa/cli/run.py, src/ailsa/cli/lsd.py]
key-files:
  modified:
    - src/ailsa/record/gates.py
    - src/ailsa/record/finalize.py
    - src/ailsa/cli/run.py
    - src/ailsa/cli/lsd.py
    - tests/record/test_gates.py
    - tests/record/test_finalize_gates.py
    - tests/record/test_run_gate_cmd.py
    - tests/test_lsd_run_gate.py
    - tests/record/test_gate_coordinator.py
decisions:
  - "approval_for counts only `approved` decisions; no revoke verdict is added (an edit changes the hash)"
  - "WR-03 argued away with guard tests, dispatcher unchanged"
metrics:
  tasks: 3
  completed: 2026-12-08
---

# Phase 109 Plan 22: Gate reader fixes Summary

The gate readers now count only recording verdicts from the right role, an approval of an exact file content survives the gate's own `passed`/`refused` decisions, and the solver input is re-hashed right before launch.

## Commits

- `e051156d` fix(109-22): identity and coverage gates count only recording verdicts (Task 1, plus the `approval_for` reader change of Task 2, which lives in the same file and was committed together)
- `c4558483` fix(109-22): re-hash the solver input right before launch, also without a record (Task 2, lsd.py)
- `fc32201c` test(109-22): pin the dispatcher's command-word assumption (Task 3)

## What changed

- **CR-01:** `identity_verdict_for` counts `passed`/`flagged` written by the devil's advocate and `unavailable` written by the coordinator (unattributed writers still count; their write already raises the unattributed warning). `latest_coverage` counts `pass`/`fail` from the coordinator or unattributed only. Refused attempts never count and never hide an earlier verdict.
- **CR-02:** `approval_for` returns the latest `approved` decision for the hash; `passed` and `refused` no longer void it. The "run twice on an unchanged approved file" test (`test_rerun_on_unchanged_approved_file`) and the reader tests `test_approval_survives_passed` / `test_approval_survives_refused` replace `test_approval_other_verdict_wins`.
- **WR-01:** `unavailable_evidence(run_dir, smiles=None)`: a reply is a devil's-advocate message to the coordinator not starting with `[COPY]`; verdicts count only `passed`/`flagged` by the DA, for the structure under review when given. Both callers (`_final_checks`, `gate_identity_cmd`) pass the structure.
- **WR-02:** `_solver_gate_after` re-reads and hashes the file right before returning to the solver call, also when `record is None`; a mismatch refuses with the existing text "the file changed after the approval check", and `passed` is recorded only for verified content. Residual window: the solver opens the file a moment after the last hash; the gates are a process guard (see the gates.py docstring). Copying the bytes into a run-owned file was not chosen because the solver writes its outputs next to its input and the output names follow the input stem.
- **WR-03:** not reachable. `pick`, `lsd`, `pylsd` and `case` are bare `@click.group()` with no group-level parameter, so any dash item before the subcommand is a click usage error before a command body runs. Guard tests: `test_gated_groups_take_no_group_level_options` (fails when a group gains an option) and `test_option_before_subcommand_is_a_usage_error` (exit 2, no `peaks.picked`). `dispatcher_gate` is unchanged.

## Test-first evidence

Failed before the fix (reason as stated): `test_approval_survives_passed`, `test_approval_survives_refused` (a later passed/refused voided the approval); `test_identity_refused_not_counted`, `test_identity_refused_after_passed_keeps_passed`, `test_identity_wrong_writer_role_not_counted`, `test_coverage_refused_after_pass_keeps_pass`, `test_coverage_specialist_pass_not_counted`; `test_unavailable_reply_to_other_agent_is_no_reply`, `test_unavailable_copy_is_no_reply`, `test_unavailable_verdict_for_other_structure_ignored`; finalize level `test_refused_identity_attempt_is_no_review`, `test_stray_refused_coverage_after_pass_does_not_block`, `test_unavailable_holds_when_da_only_copied`; command level `test_unavailable_holds_when_da_talks_to_others`; `test_record_missing_and_file_edited_is_refused`.

`test_rerun_on_unchanged_approved_file` was written in Task 2 but already passed, because the `approval_for` fix had been committed with Task 1; the reader-level tests above are the ones that failed beforehand.

## Deviations from Plan

- The `approval_for` change was committed with Task 1 instead of Task 2 (same file as the other gates.py readers). No behavior difference.
- Existing tests that used hand-written verdicts ("ok", "PASS"/"FAIL") were changed to the real vocabulary (`passed`, `pass`/`fail`), as the plan anticipated.

## Verification

- Passing locally: tests/record/test_gates.py, test_finalize_gates.py, test_run_gate_cmd.py, test_gate_coordinator.py, tests/test_lsd_run_gate.py, tests/test_lsd_validate.py.
- ruff clean on all changed files except pre-existing findings in src/ailsa/cli/lsd.py (E501, B904 in unrelated functions), which are out of scope.
- mypy not run (cannot run on vitus); full suite follows on Sheldon in plan 29.

## Known Stubs

None.

## Self-Check: PASSED
