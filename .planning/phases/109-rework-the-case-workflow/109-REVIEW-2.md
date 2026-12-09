---
phase: 109-rework-the-case-workflow
reviewed: 2026-12-09T00:00:00Z
depth: standard
files_reviewed: 28
files_reviewed_list:
  - scripts/uat_watchdog.py
  - src/ailsa/cli/lsd.py
  - src/ailsa/cli/run.py
  - src/ailsa/database/manager.py
  - src/ailsa/record/budget.py
  - src/ailsa/record/finalize.py
  - src/ailsa/record/gates.py
  - src/ailsa/record/lsdrec.py
  - src/ailsa/record/mechanics.py
  - src/ailsa/record/render.py
  - src/ailsa/record/solverwait.py
  - tests/case-benchmark/team_driver.py
  - tests/record/test_budget.py
  - tests/record/test_finalize_gates.py
  - tests/record/test_gate_coordinator.py
  - tests/record/test_gates.py
  - tests/record/test_mechanics.py
  - tests/record/test_render.py
  - tests/record/test_run_commands.py
  - tests/record/test_run_gate_cmd.py
  - tests/test_atom_index_base.py
  - tests/test_cli_skill.py
  - tests/test_lsd_run_gate.py
  - tests/test_lsd_validate.py
  - tests/test_lsd_wait.py
  - tests/test_skill_flow.py
  - tests/test_team_driver.py
  - tests/test_uat_watchdog_stale_gate.py
findings:
  critical: 0
  warning: 6
  info: 5
  total: 11
status: issues_found
---

# Phase 109: Code Review Report (second pass)

**Reviewed:** 2026-12-09
**Depth:** standard (source files read in full, diff since 5285d2f4 read; the test files were not read line by line)
**Files Reviewed:** 28
**Status:** issues_found

## Summary

The fixes from the first review hold:

- CR-01: `identity_verdict_for` only counts `passed`/`flagged` from the devil's advocate and `unavailable` from the coordinator. A `refused` event, or an event from the wrong role, is skipped and does not hide an earlier valid verdict. `unavailable_evidence` counts only non-`[COPY]` replies to the coordinator and only identity verdicts of the same structure.
- CR-02: `approval_for` filters to `approved` events. The gate's own `passed` and any `refused` for the same hash leave the approval in force. No path voids a valid approval.
- WR-01: replies are restricted to DA-to-coordinator messages that are not copies.
- Writer roles for approvals, identity and coverage are enforced when the event is written, in `_record_validation`, `gate_identity_cmd` and `gate_coverage_cmd`. Readers apply the same rule again.
- The readers (`solverwait`, `budget`, `mechanics`) take no lock and append nothing.

No blocker found. The remaining problems are in the new wait command, the cycle carry rule, the budget reader's failure mode and one sibling of IN-01 that was not fixed.

## Warnings

### WR-01: `ailsa lsd wait` can block beyond `--max-wait` (`--poll` has no upper bound, sleep is not clamped)

**File:** `src/ailsa/record/solverwait.py:143-168`, `src/ailsa/cli/lsd.py` (option `--poll`, `FloatRange(min=0.1)`)
**Issue:** The loop checks `elapsed >= max_wait_s` and then calls `sleep(poll_s)` with the full poll interval. At elapsed 569.9 s with the default poll, the call returns at about 575 s. `--poll 3600 --max-wait 10` sleeps one hour. The documented guarantee ("one call stays under the Bash tool's time limit") only holds for the defaults.
**Fix:**
```python
remaining = max_wait_s - (clock() - t0)
sleep(max(0.0, min(poll_s, remaining)))
```
Also give `--poll` an upper bound (for example `FloatRange(0.1, 60)`). In the not-yet-known branch also clamp to the remaining grace.

### WR-02: A round that finished between the event read and the liveness check is reported as `ended-unrecorded`

**File:** `src/ailsa/record/solverwait.py:64-112` (called from `snapshot()` at 132-133)
**Issue:** `_rounds` builds the round state from events read earlier and then calls `alive(pid)`. The writer appends `solver.finished` and exits right after. If it exits between the read and the `kill(pid, 0)`, the round has no `solver.finished` in the snapshot but its process is `gone`. It is classified `ended-unrecorded` and, because that status is not `running`, the wait returns `finished` without outcome or count. That is exactly the "missed finished round, reported as a dead process" case.
**Fix:** When `process == "gone"` and the status is still `running`, re-read the events once and rebuild before declaring `ended-unrecorded` (for example `if gone: events = read_events(path)["events"]; recheck for solver.finished`). A short grace (one poll) before the classification would also do.

### WR-03: `state: finished` is also returned for rounds that ended without a record

**File:** `src/ailsa/record/solverwait.py:153-157`, `src/ailsa/cli/lsd.py` (`lsd_wait` text output)
**Issue:** `running` only contains rounds with status `running`. A round with status `ended-unrecorded` (process dead, no `solver.finished`) therefore ends the wait with `state: finished`. The top line (`state: finished`) and the JSON `state` field read like a normal completion; only the per-round `status` differs. An agent that reads only `state` will take the round as done and look for output that does not exist.
**Fix:** Add a distinct state, for example `ended-unrecorded`, whenever any watched round has that status, or at least print it in the first line.

### WR-04: The "carry into the next cycle once" rule carries without limit across untagged cycles

**File:** `src/ailsa/record/mechanics.py:417-474` (`close()` at 424-436)
**Issue:** In the untagged branch the code does `carry = carry or cur` (accumulate). `carry` is only cleared when a tagged cycle consumes it. A validation or approval of cycle 1 (untagged reply) therefore survives any number of record-less untagged cycles and is credited to a later tagged cycle that has no record of its own. The documented rule is "the engineer asks again before the advocate replies": only the immediately preceding cycle should carry. The effect is a false pass of `da_results_copied`.
**Fix:** Replace the accumulate with a hand-over of the previous cycle only:
```python
else:
    carry["validated"] = cur["validated"]
    carry["approved"] = cur["approved"]
```
Add a test: cycle 1 untagged with a record, cycle 2 untagged without, cycle 3 tagged without a record must count as unrecorded.

### WR-05: `ailsa run budget` and the status line report "no limit" when the run cannot be resolved

**File:** `src/ailsa/cli/run.py` (`budget_cmd`, `read_budget(ref.run_dir if ref else None)`), `src/ailsa/record/budget.py:145-147`
**Issue:** With no resolvable active run (lost session pointer, wrong cwd, run already finished and not found) the command exits 0 with `budget: no limit` and `run_id: null`. An agent cannot tell this from a run that really has no limit, and will keep working without a reserve. For `run_dir is None` the exported `CASE_RUN_TIME_LIMIT_S` is also ignored, although it is documented as the fallback source.
**Fix:** For `ref is None` exit non-zero with `ailsa: no active run` (like `lsd wait` does), or at least return the env limit with `source: "env"` and no start time and mark `run_id: null` prominently in the text line (`budget: no run found, no limit known`).

### WR-06: `check_snapshot` still crashes on a naive `updated_at` (sibling of IN-01)

**File:** `scripts/uat_watchdog.py:260-263`
**Issue:** IN-01 was fixed for `resets_at` only. `updated` is parsed with `fromisoformat` and then used in `datetime.now(timezone.utc) - updated` outside the `try`. A snapshot timestamp without an offset raises an uncaught `TypeError` and takes the watchdog down.
**Fix:**
```python
if updated.tzinfo is None:
    updated = updated.replace(tzinfo=timezone.utc)
```
Put it inside the `try` or right after it, and add a test beside `test_uat_watchdog_stale_gate.py`.

## Info

### IN-01: Budget reader and mechanics disagree on which `run.finished` counts

**File:** `src/ailsa/record/budget.py:97-99` against `src/ailsa/record/mechanics.py:86-91, 193`
**Issue:** `budget_from_events` overwrites `finished_at` with every `run.finished` event, so the last one wins, and it also accepts `run.attempt.started` events written after the first `run.finished`. Mechanics cuts at the first one. For a record with after-finish events the elapsed time and the limit/start can differ between `ailsa run budget` and the mechanics `time_budget`.
**Fix:** In `budget_from_events` ignore events after the first `run.finished` (`if closed: continue` for attempt events, set `finished_at` only once).

### IN-02: Mechanics asymmetry for an unattributed devil's advocate

**File:** `src/ailsa/record/mechanics.py:454-465`
**Issue:** An approval without agent id counts (`by_da or not aid`), a `validation.result` without agent id never does (`by_da` needs an id). A DA that runs without `AILSA_AGENT_ID` gets every cycle marked unrecorded although the approval is accepted by the gate. Probably acceptable (the `gate_unattributed` warning is counted), but the asymmetry is undocumented.
**Fix:** Treat unattributed `validation.result` like the unattributed approval, or document the choice in the docstring.

### IN-03: "Solver round started" is printed before the hash-race check can refuse the run

**File:** `src/ailsa/cli/lsd.py` (lsd_run, echo before `_solver_gate_after`)
**Issue:** The message appears even when `_solver_gate_after` then refuses with exit 3. The accepted dangling `solver.started` already covers the record side; the console text is misleading as well.
**Fix:** Print after `_solver_gate_after` returns.

### IN-04: `wait` without a running round always waits the whole grace period

**File:** `src/ailsa/record/solverwait.py:135-140, 158-163`
**Issue:** When no round is unfinished at the first snapshot, `watched` is empty, `known` is False and the call sleeps up to `grace_s` (30 s default) before it returns `none`. An agent that calls `lsd wait` right after a round finished loses 30 s per call. Also `pid_alive` cannot tell a reused pid from the solver, and a killed CLI process may leave an orphaned LSD child; `process: gone` then says only that the CLI process is gone.
**Fix:** Return `none` at once when a finished round exists and the caller did not name an iteration (or document the delay); mention the CLI-process meaning of `process` in the command help.

### IN-05: `_same_path` resolves relative argv elements against the driver's cwd; naive timestamps in `solverwait`

**File:** `tests/case-benchmark/team_driver.py` (`_same_path`), `src/ailsa/record/solverwait.py:55-61`
**Issue:** A relative element in the launcher's argv is resolved against the driver's working directory, not the launcher's, so it can match or miss the wrong folder. `solverwait._parse_utc` (unlike `budget._parse_utc`) does not add a timezone to a naive stamp, which would make `now - started` raise in `_rounds`; the log writer always writes `Z`, so only a hand-edited log is affected.
**Fix:** Compare only absolute, normalised elements (the runner passes an absolute case directory). Give `solverwait._parse_utc` the same `tzinfo` default as `budget._parse_utc`.

---

_Reviewed: 2026-12-09_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
