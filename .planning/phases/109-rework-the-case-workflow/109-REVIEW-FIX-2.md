---
phase: 109-rework-the-case-workflow
fixed_at: 2026-12-09
review_path: .planning/phases/109-rework-the-case-workflow/109-REVIEW-2.md
iteration: 2
findings_in_scope: 6
fixed: 6
skipped: 0
status: all_fixed
---

# Phase 109: Code Review Fix Report (second pass)

Six warnings, no critical findings. Each fix has its own commit; every test was written first and
confirmed failing on the old code (WR-02 and WR-03 were checked against the previous source). Info
items were left alone. Not pushed. The work was done in the main working tree, not a separate
worktree, because the standing rules forbid `rm`/`git clean` and the worktree cleanup needs them.

| Finding | Status | Commit | What changed |
|---|---|---|---|
| WR-01 | fixed | 8ab02de5 | `solverwait`: each sleep is `min(poll, time left)` (in the grace branch: left until the grace end or the max wait). `--poll` is limited to 0.1..60. Tests: large poll with small max-wait and with grace only, CLI rejects `--poll 3600`. |
| WR-02 | fixed | 894e7516 | `snapshot()` re-reads the events once when a round would be `ended-unrecorded`, so a `solver.finished` appended between read and liveness check is picked up. Test: liveness probe that appends the finish before it answers "gone". |
| WR-03 | fixed | 671ac099 | New wait state `ended-unrecorded` (JSON `state` and first text line) when any watched round has that status; per-round status unchanged. The old test that expected `finished` now expects the new state. |
| WR-04 | fixed | 9531ee08 | `_review_cycles`: an untagged cycle now hands over only its own record (`carry = cur`), not an accumulation. Tests: record, record-less cycle, tagged cycle without record counts as unrecorded; the immediately following cycle still takes the carried record (the situation of the t8 replay in 109-29-SUMMARY: the advocate's record before a repeated engineer request counts for the next reply). The replay itself was not re-run (Sheldon). |
| WR-05 | fixed | 338ff20c | `ailsa run budget` exits 1 with `ailsa: no active run (no budget can be read)` on stderr and prints nothing on stdout when no run resolves (text and JSON). A run without a limit still prints `budget: no limit` / stage `no_limit`, exit 0. `ailsa run status` is unchanged (it still uses the no-limit fallback with `budget_error`). `docs/RUN-RECORD.md` updated. |
| WR-06 | fixed | 1ddc0660 | `read_snapshot` (the reviewer cited `check_snapshot`; the code is at the cited lines) treats a naive `updated_at` as UTC. Test with a naive timestamp in the watchdog test file. |

## Decisions

- **WR-05, `CASE_RUN_TIME_LIMIT_S` without a run:** not applied. The elapsed time needs a start
  (the record's `run.created` or the launcher event), so a limit alone would give a remaining
  time that cannot be computed honestly. The command now fails instead, which an agent cannot
  mistake for "no limit". `read_budget(None)` itself is unchanged because `run status` uses it as
  fallback.
- **Possible follow-up (skill text, not touched):** the coordinator and engineer texts say to read
  `ailsa run budget`; they do not say what to do when it exits 1 (no run). If wanted, one sentence
  in `commands/case.md` and `references/monitoring.md`. Changing skill text requires regenerating
  `tests/skill_files.sha256`.
- **WR-03 skill text:** the skill files do not mention the `state` values of `lsd wait`, so no
  skill change is needed for the new state.

## Verification

`tests/test_lsd_wait.py`, `tests/test_skill_flow.py`, `tests/test_uat_watchdog_stale_gate.py`
(94 passed); `tests/record/test_mechanics.py`, `test_run_commands.py`, `test_budget.py`
(155 passed). File-scoped ruff clean on the changed test files, `solverwait.py`, `mechanics.py`,
`run.py`. `ruff check src/ailsa/cli/lsd.py` reports 14 older findings (E501, B904) in lines not
touched here. No mypy and no full suite (laptop rule).

---

_Fixed: 2026-12-09_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 2_
