# Phase 109: Check after the second review fixes

Labels only (t1..t8 for the two rounds, p1 for the proof run). Mapping to datasets stays private. Nothing graded.

Code under test: `fb9dc277` (the six fixes of `109-REVIEW-FIX-2.md`), on Sheldon in both checkouts by bundle, fetch and `merge --ff-only` (previous state `d2b71779`). Nothing pushed.

## Suite, lint, types (Sheldon, niced)

| check | result | baseline |
|---|---|---|
| full suite | 3578 passed, 28 skipped, 1 xfailed, 1 failed | the one failure is the known environmental `test_console_script_entry_points_registered` |
| ruff | 267 | 267 |
| mypy | 121 errors in 33 files | 121 |

Three tests more than at `d2b71779` (3570 passed before, 3578 now) from the new fix tests.

## Gate replay (`ailsa run mechanics --gate --flow`, fresh output folders, original records read only)

Each replay was compared with the last stored report of the same run (round 1: the replay after the copy-criterion fix; round 2: the replay after the time-budget work; proof: the original report). Compared: all gate criteria, the gate verdict and all channel counts.

Result: **no gate verdict changed, no criterion changed, no channel count changed** in any of the 17 runs.

### Round 1 (8 runs)

| label | gate | failing criteria |
|---|---|---|
| t1 | pass | none |
| t2 | pass | none (copy criterion passes under the record rule, as in the earlier replay; its original failure was the copy criterion only) |
| t3 | pass | none |
| t4 | pass | none |
| t5 | FAIL | clean exit, copy, time limit, nudges, settled by agent |
| t6 | FAIL | nudges |
| t7 | pass | none |
| t8 | FAIL | nudges only (copy criterion passes under the record rule, as in the earlier replay) |

Note on the expectation in the task: t2 passes the whole gate in the replay, not only its copy criterion; this is identical to the stored replay before the fix and equal to the original report once the copy criterion is read under the record rule. t5 still has one unrecorded review result (copy criterion fails), as before; t6 fails only on nudges (round 1), not on copy.

### Round 2 (8 runs)

6 of 8 pass: t1, t2, t3, t4, t7, t8. t5 fails clean exit, time limit and settled by agent. t6 fails the same three plus the copy criterion (one unrecorded review result). Identical to the stored round-2 replay and to the round-2 report.

### Proof run

p1: pass, all criteria true, copy criterion true (3 review results, 3 recorded, 0 unrecorded).

## Why no verdict moves

WR-04 narrows the record carry-over to the immediately following review cycle. The replay shows that no recorded result in the 17 runs needed a carry across more than one cycle (inferred from the unchanged counts; the cycle structure of each run was not inspected separately). The one genuinely missing record in round 1 (t5) and the one in round 2 (t6) stay missing.

## Housekeeping

- Fresh private replay folders on Sheldon under the phase work folder (`fix2-check`); original reports and run folders untouched.
- Nothing left running. No SUMMARY, STATE or ROADMAP change.
