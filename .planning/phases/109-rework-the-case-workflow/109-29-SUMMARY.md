---
phase: 109-rework-the-case-workflow
plan: 29
subsystem: infra
tags: [sheldon, parity, replay, copy-criterion]
requires: ["109-22", "109-23", "109-24", "109-25", "109-26", "109-27", "109-28"]
provides:
  - "Sheldon (both checkouts) at the gap-closure state, frontier skill 0.3.1 linked"
  - "full suite, ruff and mypy within the plan 19 baselines"
  - "redefined copy criterion checked against the first round's real records"
affects: [109-30]
key-files:
  modified:
    - src/ailsa/record/mechanics.py
    - tests/record/test_mechanics.py
    - src/ailsa/record/solverwait.py
    - tests/test_skill_flow.py
key-decisions:
  - "An advocate record that precedes a repeated engineer request counts for the next tagged reply, once (definition artefact found by the replay); engineer records and reuse stay excluded"
requirements-completed: [FLOW-01, FLOW-02, FLOW-03]
duration: ~1h
completed: 2026-12-08
---

# Phase 109 Plan 29: Sheldon verified on the gap-closure state Summary

Sheldon runs exactly the gap-closure code and skill, the full suite, ruff and mypy are within the baselines, and the replay of the first round shows the new copy criterion reads the records correctly; one run still has a genuinely missing record.

## Task 1: code and skill on Sheldon

- Sheldon HEADs were `42358bcc` (main checkout) and `c8f89ea0` (mypy checkout, older, an ancestor of local master). Bundles from each one's HEAD, verified, `fetch` + `merge --ff-only`. Both checkouts are at `c2bff4fe` = local HEAD.
- Skill re-installed as a link: ailsa 0.3.1; the installed engineer agent resolves to the checkout file and contains `ailsa lsd wait`. `ailsa check --require-accurate` exit 0; `ailsa lsd wait --help` lists `--max-wait`.
- First suite run (code at `9b14e711`): 1 failed (the known environmental one), 3513 passed; ruff 269 and mypy 122, both one or two above baseline. Cause, from this phase: two over-long test lines in `tests/test_skill_flow.py` and one `set | None` argument plus an unused local in `record/solverwait.py`. Fixed (see below), re-bundled, and the whole suite re-run.
- Final run (code at `c2bff4fe`, niced, load about 33 of 80 at start): **3516 passed, 28 skipped, 1 xfailed, 1 failed**. The one failure is `test_console_script_entry_points_registered` (stale pre-rename distribution in the checkout venv, as named in plan 19). ruff **267** (limit 267), mypy **121 errors in 33 files** (limit 121, second checkout's environment). Status files: `suite-r2` (first run) and `suite-r2b` (final run) under the Sheldon work folder for this phase.

## Task 2: replay of the first round under the new copy criterion

Pure read of the copied records, run with the new code. First replay (before the definition fix) and second replay (after) both kept privately in the replay folder on vitus.

| Label | old copy criterion | review_results | recorded | unrecorded | new copy criterion |
|-------|--------------------|----------------|----------|-----------|--------------------|
| t1 | pass | 3 | 3 | 0 | pass |
| t2 | FAIL (2 copies of 3) | 3 | 3 | 0 | pass |
| t3 | pass | 2 | 2 | 0 | pass |
| t4 | pass | 3 | 3 | 0 | pass |
| t5 | FAIL | 17 | 16 | 1 | **FAIL** |
| t6 | pass | 10 | 10 | 0 | pass |
| t7 | pass | 11 | 11 | 0 | pass |
| t8 | FAIL | 10 | 10 (9 in first replay) | 0 (1 in first replay) | pass |

Classification of the unrecorded results found:

- **t8, first replay: definition artefact.** The advocate recorded its validation result and the solver-input approval after the engineer's request, the engineer then sent a second request before the reply came, and the tagged reply fell into the second cycle, which held no record. The record existed. Fixed test-first (commit `385bcbd5`): the advocate's record of an untagged cycle carries into the next tagged cycle once; engineer self-checks, records by other agents, and reuse of one record for two replies stay excluded (three new tests). After the fix t8 passes.
- **t5: genuinely missing.** One blocked reply of the advocate has no validation result of the advocate in its cycle (a block without a check run; engineer self-checks do not count, the earlier record had already been used for the preceding reply). It remains a finding for the second round's report; plan 27's advocate text addresses exactly this.
- t2: three reviews, all three recorded; the copy that was missing no longer decides (D-14).

Other criteria of the first round (idle nudges, t5's deadline) still fail in the replay as expected; only the copy criterion and channel fields were read. No grading, no structures read.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Copy criterion definition: record before a repeated request**
- **Found during:** Task 2 (replay), t8
- **Fix:** carry untagged cycle's advocate record to the next tagged cycle, once; tests added
- **Files:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`
- **Commit:** `385bcbd5`

**2. [Rule 1 - Bug] Lint and type findings of this phase's code**
- **Found during:** Task 1 (first suite run: ruff 269, mypy 122)
- **Fix:** wrapped two test lines, removed an unused local, used `{iteration}` directly in `record/solverwait.py`
- **Commit:** `c2bff4fe`

Also: the mypy checkout was behind the main checkout (an ancestor), so it needed its own bundle from its own HEAD.

## Known Stubs

None.

## Self-Check: PASSED

Both Sheldon HEADs equal local HEAD `c2bff4fe`; commits `385bcbd5`, `c2bff4fe` exist.
