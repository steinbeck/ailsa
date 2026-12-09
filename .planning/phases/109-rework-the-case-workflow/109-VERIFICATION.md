---
phase: 109-rework-the-case-workflow
verified: 2026-12-09T00:00:00Z
status: passed
score: 3/3 roadmap truths verified
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 2/3
  gaps_closed:
    - "Time budget (D-16): coordinator now knows limit, elapsed and remaining; reserve and closing stages; proof run ended with a declaration 17.2 min before the limit under the strict gate with --flow"
    - "Second code review: 0 critical, 6 warnings (WR-01..WR-06), all fixed; replay shows no gate verdict changed"
  gaps_remaining: []
  regressions: []
gaps: []
deferred: []
human_verification: []
---

# Phase 109: Rework the CASE workflow, final re-verification

**Phase Goal:** The skill describes and runs the designed team workflow on the route chosen in Phase 107, using the toolchain as repaired in Phase 108.
**Verified:** 2026-12-09
**Status:** passed
**Re-verification:** Yes, after the time-budget closure (plans 31 to 35) and the second review fixes
**Scope note:** Plan 21 (close folded todos, push scans, owner push question) is pending by design, not a gap. Nothing over one minute was run here; the full suite ran on Sheldon (see below). Private run records were not read; round 2 and the proof run are judged from the labels-only reports and from the repository.

## Acceptance (D-16)

FLOW-01 is judged against D-16: round 2 (6 of 8, mechanics clean) plus one short-limit proof run that ends before the limit under the strict gate with `--flow`; the two 4-hour runs are not repeated.

| Condition | Evidence | Status |
|---|---|---|
| Round 2: 6 of 8 pass the gate with `--flow`, mechanics clean | `109-TEST-ROUND-2.md` and the replay in `109-REVIEW-FIX-2-CHECK.md`: t1, t2, t3, t4, t7, t8 pass; t5 and t6 (large) end at the 4-hour limit, the exact case D-16 replaces by the proof run | MET |
| Time budget exists in the code | `src/ailsa/record/budget.py`, `ailsa run budget` and the budget line in `ailsa run status` (`src/ailsa/cli/run.py`), `solverwait.py`; targeted tests (budget, skill-file hashes, skill-frontier) 436 passed here in 2 s | MET |
| Skill carries the rule and the failure it prevents | `commands/case.md`: start note after the record exists (line 142), engineer reads the budget before each solver start (202), monitor step "Time budget" (371), declaration at stage reserve/closing with a "time budget" reason (464 to 469); `references/monitoring.md` section "Time budget" (line 99). The skill text names the failure ("two large runs kept iterating until the launcher stopped them") | MET |
| Proof run p1 (45 min limit, on the dataset that hit the limit in both earlier rounds) | `109-PROOF-RUN.md`: start note recorded, reserve message at minute 24.7, third solver capped at 120 s, result declared at minute 27.9 (outcome inconclusive, declared not merely closed), `closed_by` agent, margin 1029 s; gate `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`: exit 0, all 18 criteria true; 0 nudges, 0 resumes, 0 refusals, 0 unrecorded review results | MET |
| Limit variation 45 instead of about 30 min | Documented in D-16 implementation note (a 30 min limit would put the reserve before the first approval and exercise only the empty-close branch); accepted as part of the amended acceptance by the orchestrator | Noted, not a deviation that breaks the goal |
| Review gate | `109-REVIEW-2.md`: 0 critical, 6 warnings, all fixed; `109-REVIEW-FIX-2-CHECK.md`: 3578 passed, 1 known environmental failure, ruff 267 and mypy 121 unchanged; replay of 17 runs, no gate verdict, criterion or channel count changed | MET |

## Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1a | Gates are hard, recorded refusals | VERIFIED | `record/gates.py`, solver gate in `cli/lsd.py`, `ailsa run gate`; every solver pass in round 2 and p1 preceded by an approval; identity and final-checks gates enforced in `finalize` (verdict-only counting, CR-01 fix) |
| 1b | Direct channels used and logged | VERIFIED | Review loop and direct-specialist criteria 8 of 8 in round 2, true in p1 (3 requests, 3 replies, 3 recorded results); 0 off-route messages |
| 1c | Workflow runs unattended to its own end (D-11, as amended by D-16) | VERIFIED | Stall gone (D-13), copy criterion on recorded results (D-14), time budget (D-16): p1 declared and closed by the agent before the limit; the large-molecule limit failures of round 2 are the case the proof run supersedes by decision |
| 2 | Detection, fragment search, ranking match Phases 108 to 108.2 (FLOW-02) | VERIFIED | Unchanged from the earlier verification; accurate-tier runs reached the identity and final-checks gates in round 2 |
| 3 | Kept rules state the failure they prevent; unevidenced rules removed (FLOW-03) | VERIFIED | `109-RULES.md`; the new time-budget and engineer-wait rules carry their failures in the text |

**Score:** 3/3.

## Requirements Coverage

| Requirement | Plans | Status | Evidence |
|---|---|---|---|
| FLOW-01 | 01, 05, 08, 09, 11 to 16, 20 to 35 | SATISFIED (under D-16) | See acceptance table |
| FLOW-02 | 02, 03, 04, 10, 17, 18 and later touch-ups | SATISFIED | Truth 2 |
| FLOW-03 | 07, 10, 12 to 18 | SATISFIED | Truth 3 |

All three IDs appear in plan frontmatter (plans 30 to 35 carry FLOW-01, FLOW-02, FLOW-03 as well) and in REQUIREMENTS.md lines 71 to 73 and the traceability table (139 to 141). No orphaned requirements. REQUIREMENTS.md was not edited; the orchestrator ticks it.

## Key Links

| From | To | Status |
|---|---|---|
| run time limit (launcher record / `CASE_RUN_TIME_LIMIT_S`) | coordinator behaviour | WIRED: `ailsa run budget`, start note, per-wake read, stage rules in `case.md` and `monitoring.md`, engineer solver cap |
| `ailsa lsd run` | approval gate | WIRED |
| `ailsa run finalize` | identity and coverage gate | WIRED |
| solver start | wake on end | WIRED (`ailsa lsd wait`, bounded, WR-01 fix) |
| `da_results_copied` | recorded review results | WIRED |

## Anti-Patterns

Debt-marker scan (TBD, FIXME, XXX) over the files touched by plans 31 to 35 and the review fixes (`budget.py`, `solverwait.py`, `mechanics.py`, `cli/run.py`, `case.md`, agent texts): none found. No blockers.

## Notes for later (open, non-blocking, not gaps)

1. `ailsa lsd validate` still warns on a fixed ELIM ceiling that the skill no longer states; the skill texts do not say what to do with that warning. Add a line in the engineer text or relax the warning.
2. `ailsa run budget` now exits 1 when there is no active run (WR-05, deliberate). Skill texts that call it outside a run (smoke tests, standalone use) should expect exit 1, not "no limit".
3. One environmental test failure in Sheldon's checkout venv (`test_console_script_entry_points_registered`); fix the venv install, not the code.
4. 34 residual aromatic-perception fragments in the fragment data; low priority.
5. p1 ran at a 45 min limit, not 30; the closing stage (minute 33) was never reached, so the closing branch is evidenced by unit and skill-flow tests only, not by a live run. The reserve stage and the declaration branch are evidenced live.
6. p1 and t8 end "inconclusive" without a final-checks pass; the gate accepts this when the record is cleanly closed and the declaration names the budget. Consider whether the gate should require an explicit close reason for inconclusive runs.
7. The shell calls read by the budget reader are not attributed to an agent by the hook (19 budget reads in p1); harmless, attribution only.
8. Plan 21 (push scans, debt-marker scan across `.planning`, folded todos, owner push question) is still to run; it is the closing step and does not affect this verdict.

## Human Verification Required

None beyond the owner decisions already taken (D-13 to D-16).

## Gaps Summary

No gaps. The one remaining gap of the previous verification (the coordinator not knowing its time limit) is closed in code, skill text and a live proof run, and the second review's six warnings are fixed without changing any gate verdict. Phase goal achieved under the amended acceptance; ready to proceed to plan 21.

---

_Verified: 2026-12-09_
_Verifier: Claude (gsd-verifier)_
