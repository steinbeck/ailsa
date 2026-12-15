---
phase: 110-comparison-run
verified: 2026-12-15T00:00:00Z
status: passed
score: 6/6 must-haves verified
overrides_applied: 0
---

# Phase 110: Comparison run, Verification Report

**Phase goal:** It is known, with data, whether the reworked skill (full system) is good, meaning not worse than the old configuration on the evaluation sample within run-to-run noise.
**Status:** passed (two bookkeeping warnings, no gaps)
**Re-verification:** No, initial verification.

Labels and counts only. No dataset names, sample CASE numbers or compound identities appear here.

## Observable truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | The full system ran on all 25 sample datasets in two passes (50 runs) | VERIFIED | Both private scorecards have 25 rows each (pass 1: 19 solved at rank 1, 4 wrong, 2 no result; pass 2: 19 solved, 2 wrong, 4 no result). The pass folders and conditions files exist privately. |
| 2 | The pre-registered bar (H1 + H2 >= 20 of 50) was met | VERIFIED | The scorecard counts give 19 + 19 = 38. The private `aggregates.md` agrees (bar 20, met). The report counts runs without a result as misses, as D-01 requires. |
| 3 | Rank 1 and top 10 are compared with the old configuration, with run-to-run variation stated | VERIFIED | The report has a per-pass table with Wilson intervals, sign tests against the old reference (0/6 p 0.031; 1/7 p 0.070), and agreement (both 18, one 2, neither 5, kappa 0.78). All of these match `aggregates.md`. |
| 4 | Confounds are stated | VERIFIED | Caveats (a) to (e) cover single old run, stratified draw, model/route/Claude Code/database changes, time budget, and n = 25. |
| 5 | D-09 no tuning: skill and code unchanged during the passes | VERIFIED | `git diff fb9dc277 HEAD -- src/ailsa scripts tests pyproject.toml` gives no output. `tests/skill_files.sha256` is `dc47dae9...fee51`, the same as in the pre-flight record. |
| 6 | The loss analysis was done and the public text stays private-safe (D-08, D-10) | VERIFIED | The report holds the loss classes (0 lost in both passes, 1 lost in one), 6 no-result runs analysed, and the Phase 109 rules checked. It uses labels `a01` to `a25` only, with no names or per-dataset grades. |

**Score:** 6/6

## Decisions honoured

- D-01 (bar): fixed at 20 and kept after the answer-key correction. The correction raised the old reference from 12 to 13 of 25. The owner's choice to keep the bar is documented, and the report shows the margin of 18 hits.
- D-02 (infrastructure rule): no case needed a re-run; this is stated, with a classification script and files present privately.
- D-05: no ablation arms. MEAS-02 is deliberately not chosen, so the unticked box with its note is correct.
- D-07: the quota ceiling was raised by the owner several times (50 to 60/70 in pass 1; 70 to 85/90/95 in pass 2). The report discloses this as a deviation. A ceiling only gates the start of the next case, not a run's conditions, so the measurement is unaffected.
- D-04/D-06: two shuffled passes with recorded seeds, and a limit of 10 800 s. No run ended by the limit.

## Requirements coverage

| Requirement | Status | Evidence |
|-------------|--------|----------|
| MEAS-01 | SATISFIED in substance | See truths 1 to 4. The traceability table maps it to Phase 110. |
| MEAS-02 | Correctly open | The note records the owner decision of 2026-12-09, D-05. This is not a gap. |

No orphaned requirement IDs. Every ID in the plans is accounted for.

## Artifacts

- `110-COMPARISON.md`: substantive, internally consistent, and its figures match the private aggregates.
- `docs/BENCHMARK.md` section "The reworked skill on the evaluation sample" (line 412): present, with figures identical to the report.
- `README.md`: has only a forward-looking mention of Phase 110; no results are claimed there. This is not required by the goal.

## Anti-patterns

No TBD, FIXME or XXX markers in the report. There are no code changes in this phase.

## Warnings (non-blocking)

1. `.planning/REQUIREMENTS.md` line 77: the MEAS-01 box is still `[ ]`, and the traceability table has no status column for it. Tick it at phase close.
2. `.planning/STATE.md` is stale. It says "Current focus: Phase 110" and "Next step: discuss Phase 110". ROADMAP already marks Phase 110 complete (2026-12-15). Update STATE at close.

## Human verification

None required. The result is a measurement, and the owner decisions are recorded.

## Gaps summary

No gaps. The phase goal is met with data. 38 of 50 rank-1 hits against a bar of 20, 19 of 25 per pass against 13 of 25 for the old configuration, within the stated confounds. The report is honest that the gain is not attributable to the skill alone.

---

_Verified: 2026-12-15_
_Verifier: Claude (gsd-verifier)_
