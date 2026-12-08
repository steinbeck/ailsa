---
phase: 109-rework-the-case-workflow
verified: 2026-12-08T00:00:00Z
status: gaps_found
score: 2/3 roadmap truths verified (FLOW-01 partial, FLOW-02 and FLOW-03 verified)
overrides_applied: 0
gaps:
  - truth: "Coordinator and specialists coordinate along the Phase 107 route and the workflow runs unattended (D-11: every test-round run finishes with no nudge, no resume, clean exit)"
    status: failed
    reason: "First test round passed the strict gate in 4 of 8 runs. Three large runs needed a driver nudge after about 15 to 17 minutes of idle, one of them then ran to the 9000 s deadline without a result. Repo side: nothing in the skill tells the LSD engineer to stay in its turn until a solver it started has finished, and no blocking wait command exists."
    artifacts:
      - path: "src/ailsa/skills/ailsa/agents/ailsa-lsd-engineer.md"
        issue: "No rule against ending the turn with a background solver run pending (grep for background/nohup/stay finds nothing). Only a reference to [ITERATION-COMPLETE] as primary defence, which the engineer does not reach when it ends its turn."
      - path: "src/ailsa/cli/lsd.py"
        issue: "No blocking wait command (commands: check, run, import, validate-inventory, rank, analyze, validate)."
      - path: "tests/case-benchmark/team_driver.py"
        issue: "TEAM_NUDGE (line 77) still says 'or do the step yourself', which gate 3 (coordinator does not compute) forbids."
      - path: "src/ailsa/skills/ailsa/references/monitoring.md"
        issue: "Stall recovery section relies on the coordinator being woken; no wake exists when the solver ends."
    missing:
      - "D-13: engineer stays in its turn until its solver run has finished (skill rule with the failure it prevents, plus a small blocking wait command or equivalent, with tests)"
      - "D-13: nudge text without 'do the step yourself'"
      - "D-13: second test round on the same 8 datasets under the strict gate (50 % ceiling, all Opus) and a mechanics report"
  - truth: "The devil's advocate review result reaches the coordinator in the run (da_results_copied)"
    status: failed
    reason: "One review result had no copy in t2, t5 and t8. D-14 decided that the recorded validation.result / gate.result counts as the copy, but the criterion is not yet redefined."
    artifacts:
      - path: "src/ailsa/record/mechanics.py"
        issue: "Line ~815: da_results_copied still requires uncopied_results == 0 and copies >= 1, i.e. counts [COPY] messages, not recorded results."
      - path: "tests/record/test_mechanics.py"
        issue: "Tests (lines ~768, 838, 853) encode the old definition."
      - path: "docs/RUN-RECORD.md and skill texts on the copy rule"
        issue: "Describe the [COPY] message as required; must say the recorded result counts and [COPY] is welcome but not an acceptance condition (D-14)."
    missing:
      - "Redefine da_results_copied on recorded results (every review has a validation.result, approvals a gate.result), test first"
      - "Align the coordinator's loop-pattern text so recurring objections are detected from the record, not only from [COPY] messages"
      - "Regenerate tests/skill_files.sha256 in the same commit as any skill text change"
deferred: []
human_verification: []
---

# Phase 109: Rework the CASE workflow Verification Report

**Phase Goal:** The skill describes and runs the designed team workflow on the route chosen in Phase 107, using the toolchain as repaired in Phase 108.
**Verified:** 2026-12-08
**Status:** gaps_found
**Re-verification:** No, initial verification
**Scope note:** Plan 21 (close folded todos, push scans, owner push question) is pending by design and not counted as a gap. The full test suite was not re-run here (laptop rule); plan 19 SUMMARY is the record for it. Private run records were not available; the stall cause was checked from the repository side only.

## Goal Achievement

### Observable Truths (roadmap success criteria plus D-11 acceptance)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Coordinator and specialists coordinate along the Phase 107 route; direct channels described and logged; enforceable gates enforced by scripts/hooks | PARTIAL, see 1a to 1c | |
| 1a | Gates implemented as hard, recorded refusals | VERIFIED | `src/ailsa/record/gates.py` (`GateRefused`, exit code 3); `_solver_gate` in `cli/lsd.py` line 207; `ailsa run gate identity/coverage` and finalize gate in `cli/run.py` (lines ~440 to 485). Test round: solver runs always preceded by approval, 4 refusals each followed by the named step, 0 gate errors, 0 gate stalls, 0 unattributed calls. |
| 1b | Direct channels (review loop, chemist requests) used and logged | VERIFIED | Test-round channel table: review requests/replies in all 8 runs, chemist channel in the 4 large runs, 0 off-route messages; `review_loop_both_directions` and `direct_specialist_messages` pass 8/8. |
| 1c | Workflow runs unattended on this route (D-11 acceptance of the phase) | FAILED (BLOCKER) | 4 of 8 runs pass the strict gate (t1, t3, t4, t7). t5, t6, t8 failed `nudges_within_cap`; t5 also `clean_exit`, `no_time_limit`, `settled_by_agent` (ended at deadline, no result); t2, t5, t8 failed `da_results_copied`. Repo confirms the cause is unaddressed: the engineer file has no rule to stay in its turn, there is no wait command, and `case.md` line 251 ("Do not end a turn expecting to be woken") binds the coordinator only. D-13 and D-14 are decided but not implemented (no commit after `0ad49c69` changes code or skill). |
| 2 | Statistical detection, fragment search and ranking in the skill match what Phases 108 to 108.2 delivered | VERIFIED | `ailsa check --require-accurate` (`cli/check.py`), rank-1/rank-2 margin (`ranking/margin.py`, used in `cli/lsd.py`), accurate-tier directive in skill, atom-index fix plan 04 with positive-control measurement, parity without waivers (plan 19). Not re-run here; test round shows accurate-tier runs completing with identity and final-checks gates passing. |
| 3 | Kept rules state the failure they prevent; rules without evidence removed | VERIFIED | `109-RULES.md` (inventory and removal list, 357 lines); fixed ppm thresholds removed (grep for "MAE < 2" / "4.0 ppm" finds only one hit in `ailsa-diagnostic.md`, a count of 1, to be glanced at in the gap plan, not a blocker); plans 07 to 18 each carry the evidence rule. Skill hash guard present. |

**Score:** 2 of 3 roadmap truths verified; truth 1 fails on the acceptance part.

### Requirements Coverage

| Requirement | Plans | Status | Evidence |
|-------------|-------|--------|----------|
| FLOW-01 | 01, 05, 08, 09, 11 to 16, 20, 21 | PARTIAL / BLOCKED | Gates and channels exist and work; the runs are not reliably unattended (3 stalls) and the copy criterion is undefined per D-14. |
| FLOW-02 | 02, 03, 04, 10, 17, 18 | SATISFIED | See truth 2. |
| FLOW-03 | 07, 10, 12 to 18 | SATISFIED | See truth 3. |

All three IDs appear in the plan frontmatter and in REQUIREMENTS.md (lines 71 to 73, traceability lines 139 to 141); no orphaned requirements. REQUIREMENTS.md not edited; FLOW-01 must stay unticked.

### Key Link Verification

| From | To | Status | Details |
|------|----|--------|---------|
| `ailsa lsd run` | gate 1 (approval) | WIRED | `_solver_gate` in `cli/lsd.py` |
| `ailsa run finalize` | gate 2 (identity, coverage) | WIRED | `cli/run.py`, `run gate` group |
| mechanics `--gate --flow` | channel and gate records | WIRED | `record/mechanics.py`, 18 criteria reported in the round |
| engineer solver start | wake-up on solver end | NOT WIRED | No wait command, no turn rule; the end of a background solver wakes nobody |
| driver nudge | gate 3 compatibility | CONFLICT | `team_driver.py` line 77 tells the coordinator to "do the step yourself" |

### Anti-Patterns

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| `tests/case-benchmark/team_driver.py:77` | Nudge text contradicts gate 3 | Blocker (part of D-13) | A nudged coordinator may try the forbidden step |
| `src/ailsa/skills/ailsa/references/monitoring.md` ("Stall recovery") | Backstop depends on being woken | Warning | Does not cover the observed idle state; keep, but the primary fix is on the engineer side |
| Debt markers (TBD/FIXME/XXX) | Not scanned file by file | Info | Not found in the files read; run the scan in plan 21 |

### Behavioral Spot-Checks

Skipped by rule (laptop, nothing over one minute). The strict-gate result of the real round (4 of 8) is the behavioural evidence and it is negative for the acceptance criterion.

### Human Verification Required

None beyond the owner decisions already taken (D-13, D-14). The second test round is the verification of the fix.

## Gaps Summary

The gate machinery, direct channels, accurate-tier alignment and rule inventory are in place and worked in the test round (no gate stall, no gate error, all runs recorded cleanly). The phase goal "runs the designed team workflow" is not yet met because the owner's acceptance (D-11) failed on 4 of 8 runs, and the repository still contains the cause and the old copy definition.

Gap A, stall (D-13), one concern with three changes: engineer rule plus blocking wait command with tests; nudge text fix; second round on the same 8 datasets. Gap B, copy criterion (D-14): redefine `da_results_copied` on recorded results with tests and matching doc and skill text, regenerate the skill hash file in the same commit. Plan 21 follows after the second round passes. The repo-side check confirms the orchestrator's root cause as consistent with the code (no wake path, no turn rule); the run records themselves could not be read here.

Plan hint: do Gap A and B in one wave (small, test first), then the second round, then plan 21.

---

_Verified: 2026-12-08_
_Verifier: Claude (gsd-verifier)_
