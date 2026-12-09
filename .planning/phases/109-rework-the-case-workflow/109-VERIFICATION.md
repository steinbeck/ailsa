---
phase: 109-rework-the-case-workflow
verified: 2026-12-09T00:00:00Z
status: gaps_found
score: 2/3 roadmap truths verified (FLOW-01 partial; FLOW-02 and FLOW-03 verified)
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 2/3
  gaps_closed:
    - "Stall gap (D-13): engineer stays in its turn until its solver has finished; nudge text no longer says 'do the step yourself'; round 2 shows 0 nudges, 0 gate stalls"
    - "Copy-criterion gap (D-14): da_results_copied now counts recorded review results; t2 and t8 now pass"
    - "Code review findings CR-01, CR-02, WR-01 to WR-04, IN-01, IN-02 (plans 22 and 24)"
  gaps_remaining:
    - "Time budget (D-16): coordinator does not know its time limit, so long runs end at the limit without a declaration"
  regressions: []
gaps:
  - truth: "The workflow runs unattended to an end on every dataset (D-11): each run finishes by its own declaration or clean close, not by the time limit"
    status: failed
    reason: "In round 2, t5 and t6 (large molecules) worked without a pause for the full 4 hours and were ended by the launcher at the time limit. Neither reached the identity or final-checks gate, neither declared a result or closed the record itself. Failing criteria: clean exit, no time limit reached, settled by the agent (both), plus one unrecorded review result (t6). The skill and the coordinator contain no notion of the run's time limit: the runner exports CASE_RUN_TIME_LIMIT_S to the harness, but nothing in src/ailsa (skill texts, ailsa run commands, mechanics) reads it, and case.md says only 'the run is done when you have declared the result yourself'."
    artifacts:
      - path: "src/ailsa/skills/ailsa/commands/case.md"
        issue: "Done-condition (line ~260) has no time reserve, no rule to stop starting iterations, no rule to declare best-so-far or inconclusive near the limit. grep for time budget finds nothing in the skill."
      - path: "src/ailsa/cli/run.py"
        issue: "No command that tells the coordinator the limit, elapsed time and remaining time (run.attempt.started carries time_limit_s in the record, but is only written by the launcher, not exposed to the agent)."
      - path: "src/ailsa/record/mechanics.py"
        issue: "no_time_limit, clean_exit and settled_by_agent criteria correctly fail these runs; no check yet that a short-limit run ends with a declared result or a closed record before the limit."
      - path: "tests/case-benchmark/team_driver.py"
        issue: "Exports CASE_RUN_TIME_LIMIT_S (line 993) but the nudge and the prompt never tell the coordinator the value."
    missing:
      - "Tests first: contract/unit tests for a time-budget reader (limit, elapsed, remaining, reserve) and for the skill text rule"
      - "Expose the budget to the coordinator: read CASE_RUN_TIME_LIMIT_S (or the run.attempt.started record) through a small ailsa run command, e.g. a status line with elapsed and remaining; the budget is stated in the coordinator's start"
      - "Skill rule in case.md (and loop-patterns/monitoring where the loop is described), with the failure it prevents: near the end of the budget start no new iteration, declare the best result reached (proposal, under-determined proposal, or inconclusive), run the usual final checks (identity review; coverage where needed), then ailsa run finalize and ailsa run close yourself"
      - "Reserve before the limit long enough for the final checks to complete (round-2 evidence: identity review plus final checks in small runs took a few minutes; large runs have ~9 minute gaps from a single bounded solver wait, so the reserve must exceed one wait plus the checks); no new solver round may be approved when it cannot finish inside the reserve"
      - "Regenerate tests/skill_files.sha256 in the same commit as the skill text change"
      - "Proof run (D-16): one run with an artificially short limit (about 30 minutes) on t5 or t6, strict gate with --flow, must end with a declared result or a cleanly closed record before the limit. The two 4-hour runs are not repeated."
deferred: []
human_verification: []
---

# Phase 109: Rework the CASE workflow, re-verification report

**Phase Goal:** The skill describes and runs the designed team workflow on the route chosen in Phase 107, using the toolchain as repaired in Phase 108.
**Verified:** 2026-12-09
**Status:** gaps_found
**Re-verification:** Yes, after gap closure (plans 22 to 29) and the second test round (plan 30)
**Scope note:** Plan 21 (close folded todos, push scans, owner push question) is pending by design and not counted as a gap. The full suite was not re-run here (rule: nothing over a minute on this machine); plan 29 ran it on the compute host. Private run records were not read; round 2 is judged from the labels-only report `109-TEST-ROUND-2.md` and from the repository.

## Previous gaps

| Earlier gap | Status now | Evidence |
|---|---|---|
| A: stall, engineer ends its turn with a solver running (D-13) | CLOSED | `ailsa-lsd-engineer.md` lines 67 to 83: "Stay in your turn until every solver round you started has finished", `ailsa lsd wait --iteration itNN --max-wait 540`, never end the turn with a round running. `@lsd.command("wait")` exists in `cli/lsd.py` (line 432), core in `record/solverwait.py`. Nudge text in `team_driver.py` line 77 now says "Specialist steps stay with the specialists" (no "do the step yourself"). Round 2: 0 nudges, 0 resumes, no gate stall in all 8 runs; `lsd wait` used 45, 46 and 3 times in t5, t6, t8; longest event gap 9.3 min (one bounded wait). |
| B: copy criterion (D-14) | CLOSED | `mechanics.py` line 879: `da_results_copied` requires `review_results >= 1` and `unrecorded_results == 0`, i.e. recorded results, not `[COPY]` messages. Round 2: fails only in t6 (one genuinely unrecorded result in a run that hit the limit), t2 and t8 pass. |
| Code review CR-01, CR-02 (blockers), WR-01 to WR-04, IN-01, IN-02 | CLOSED | Commits `e051156d` (identity and coverage gates count only recording verdicts, CR-01), `c4558483` (re-hash right before launch, CR-02 and WR-02), `fc32201c` (dispatcher command word, WR-03), `7c1b70c8` (launcher check by normalised path, WR-04), `df804a57` (naive reset read as UTC, no negative atom index, IN-01 and IN-02), `385bcbd5` (advocate record before repeated request, WR-01 follow-up). Round 2: 0 gate errors, 0 unattributed calls, 1 refusal (t7) resolved by the named step. |

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1a | Gates are hard, recorded refusals | VERIFIED (regression check) | `record/gates.py`, `_solver_gate` in `cli/lsd.py`, `ailsa run gate`; round 2: every solver pass preceded by an approval, identity and final-checks gates passed in all runs that reached them. |
| 1b | Direct channels used and logged | VERIFIED | Round 2 channel table: review requests and replies in all 8 runs, chemist channel in t5 to t8, 0 off-route messages; review loop and direct-specialist criteria pass 8 of 8. |
| 1c | Workflow runs unattended to its own end on this route (D-11) | FAILED (BLOCKER) | 6 of 8 pass the strict gate with `--flow` (t1, t2, t3, t4, t7, t8). t5 and t6 ended at the 4-hour limit with no declaration (see gap). The idle stall is gone; the failure is now a loop that does not know when to stop. |
| 2 | Detection, fragment search, ranking in the skill match Phases 108 to 108.2 | VERIFIED | Unchanged from the previous verification; round 2 accurate-tier runs reached identity and final-checks gates. |
| 3 | Kept rules state the failure they prevent; unevidenced rules removed | VERIFIED | `109-RULES.md`; the new engineer wait rule itself carries its failure ("the whole team sat idle until someone outside stepped in"). |

**Score:** 2 of 3 roadmap truths verified.

### Requirements Coverage

| Requirement | Plans | Status | Evidence |
|---|---|---|---|
| FLOW-01 | 01, 05, 08, 09, 11 to 16, 20 to 30 | PARTIAL / BLOCKED | Gates, channels, stall fix and copy criterion work; two of eight runs do not end by their own declaration. Stays unticked. |
| FLOW-02 | 02, 03, 04, 10, 17, 18 | SATISFIED | See truth 2. |
| FLOW-03 | 07, 10, 12 to 18 | SATISFIED | See truth 3. |

All three IDs are in the plan frontmatter and in REQUIREMENTS.md (lines 71 to 73; traceability lines 139 to 141); no orphaned requirements. REQUIREMENTS.md was not edited.

### Key Link Verification

| From | To | Status | Details |
|---|---|---|---|
| `ailsa lsd run` | approval gate | WIRED | unchanged |
| `ailsa run finalize` | identity and coverage gate | WIRED | verdict-only counting after CR-01 fix |
| engineer solver start | wake on solver end | WIRED | `ailsa lsd wait` plus turn rule |
| `da_results_copied` | recorded review results | WIRED | `mechanics.py` line 879 |
| run time limit | coordinator behaviour | NOT WIRED | `CASE_RUN_TIME_LIMIT_S` reaches only the driver/harness environment; the skill, `ailsa run` commands and the nudge never carry it to the coordinator |

### Anti-Patterns

| File | Pattern | Severity | Impact |
|---|---|---|---|
| `commands/case.md` (~line 260) | Done-condition without any time reserve | Blocker (the gap) | Productive-looking loops run until the launcher stops them |
| `.planning` | Debt markers (TBD/FIXME/XXX) not scanned file by file | Info | Scan belongs to plan 21 |

### Behavioral Spot-Checks

Skipped by rule (nothing over one minute here). Behavioural evidence is the real round 2: negative for t5 and t6 on the unattended-end criterion, positive for all stall and copy criteria.

### Notes (not gaps)

- t8 passes the gate with outcome "inconclusive" and no final-checks pass in its record; the criteria set does not require a final-checks pass for an inconclusive close. The D-16 proof run should be judged so that an inconclusive declaration is accepted only if the record is cleanly closed. Consider whether the gate should require a recorded final-checks pass or an explicit inconclusive close reason; decide in the gap plan.
- The one unrecorded review result in t6 is a possible side effect of the limit cut-off, not a separate defect; recheck it in the proof run.
- Remaining stall recovery in `monitoring.md` is a backstop only and can stay.

### Human Verification Required

None beyond the owner decisions already taken (D-13 to D-16).

## Gaps Summary

One gap remains: the time budget (D-16). Round 2 shows the earlier two blockers closed and the review findings fixed, but t5 and t6 ran 4 hours of real work (19 and 30 solver passes, 17 and 20 review cycles) and were killed at the limit with no declared result, because the coordinator is never told how long it has. The fix per D-16: let the coordinator know the limit and the time used, stop starting iterations near the end, declare the best result reached (proposal, under-determined proposal or inconclusive) with the usual identity and coverage checks, and close the run itself, with a reserve long enough for those checks. Acceptance of the phase then rests on round 2 (6 of 8, mechanics clean) plus one proof run with a limit of about 30 minutes on t5 or t6 under the strict gate with `--flow`; the 4-hour runs are not repeated. Plan 21 follows after the proof run passes.

Plan hint for `/gsd-plan-phase 109 --gaps`: wave 1 tests first, then the budget reader and `ailsa run` exposure plus skill text and hash file; wave 2 the 30-minute proof run and its labels-only report; then plan 21.

---

_Verified: 2026-12-09_
_Verifier: Claude (gsd-verifier)_
