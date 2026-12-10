# Phase 110: comparison run, report

Labels only. No dataset names, no compound identities, no per-dataset grades; those stay private (D-10).

## Conditions

- Route: team (`scripts/uat_watchdog.py --route team`, `tests/case-benchmark/team_driver.py`, `blind_case_team.sh`), one run at a time (`--chunk 1 -k 1`, `--poll 120`).
- Model: `claude-opus-5-5` for every agent. Claude Code 2.1.332 on the compute host. Frontier skill 0.3.2.
- Per-run limit: 10 800 s (`--deadline 10800`, D-06). The skill's own time budget works inside it: reserve 1260 s, closing time 720 s, so no new iteration from minute 159 and closing out from minute 168.
- Quota ceiling: 50 % of the 7-day window (`--seven-day-max 50`, D-07).
- Datasets: the 25 datasets of the private evaluation sample (heavy-atom strata 4 / 6 / 7 / 8; none on the list of 14 non-blind datasets).
- Passes: two, pass 2 after pass 1 has finished, each in its own shuffled order; the seeds are recorded privately (D-04).

## Decision rules fixed before the first run

**The bar (D-01).** H1 + H2 >= 20 rank-1 hits out of 50 runs, with 25 runs per pass; a run without a result counts as a miss. Reference: the old configuration has 12 rank 1 and 13 top 10 on the same 25 datasets (final regrade of 2026-12-02; old runs: Opus 5, paper skill, headless hub-and-spoke). The report states the confound: old runs used Opus 5, new runs Opus 5.5, so a difference is not the skill's alone. Top 10 and the size strata are reported, not a bar.

**What passing means.** Passing means no evidence of being worse by more than about two datasets, not that the new skill is equal or better. The probability of reaching at least 20 of 50 if the true rank-1 rate is p:

| true rate p | P(X >= 20 of 50) |
|---|---|
| 0.48 | 0.899 |
| 0.44 | 0.761 |
| 0.40 | 0.554 |
| 0.36 | 0.325 |
| 0.32 | 0.145 |

**Grading.** On vitus only, with `tests/case-benchmark/grade_blind.py`. Only structures with the answer's formula count, tautomers match, the private answer-key corrections apply and the grader must report applying them, the candidate list is capped at 25.

**Infrastructure rule (D-02).** Decided from `driver.json` and `meta.json` end reasons and the presence of `analysis/final_results.md`, never from a grade. Per case, first match wins:

1. `analysis/final_results.md` is present: the run has a result and is graded as it is, never re-run, whatever the end reason.
2. A terminal `driver.json` with end reason `declared`, `deadline`, `forced` or `closed`: a miss (chemistry or time limit), never re-run.
3. Otherwise (end reason `aborted`, `no_start` or `error`, no terminal `driver.json`, or no case folder at all, which also covers a host outage that killed the driver): infrastructure failure. The case is re-run once in a fresh folder; the re-run's result replaces the original; a second infrastructure failure counts as a miss and is not re-run again.

**Mechanics are reported, not a hurdle.** The gate `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5` runs once per pass. Its exit 1 is a finding in the report, not a failure of the phase.

**No tuning (D-09).** The skill (`src/ailsa/skills/`) and the `ailsa` code the agents call stay unchanged during both passes. A defect in the runner (`scripts/uat_watchdog.py`, `tests/case-benchmark/`) or on the host may be fixed and is reported here.

**Loss definition (D-08).** Lost in both passes: old rank 1 and rank 1 in neither pass. Lost in one pass: old rank 1 and rank 1 in exactly one pass. Every run without a result is analysed too. The removed rules of `109-RULES.md` are checked first.

**Labels.** Datasets carry `a01` to `a25` from a seeded random permutation; runs are `p1-aNN` and `p2-aNN`. Per-dataset grades and the label map stay private.

Pre-flight and smoke-run facts are added by plan 110-02; results, variation, strata, mechanics, cost, confounds and the loss summary by plan 110-06.

## Pre-flight and smoke run (before pass 1)

Recorded on 2026-12-10, before the first sample run.

- **Measured state.** Both compute-host checkouts at `fb9dc27722eb4467a83457410b27f6129481feef` (the measured commit); local HEAD `568fdc69` differs from it only in planning documents (`git diff` over `src`, `scripts`, `tests` and `pyproject.toml` empty for both checkouts, so no bundle was needed). Skill 0.3.2; `shasum -a 256 tests/skill_files.sha256` = `dc47dae9dd68322b70cc6ac49f40368a2a5e408d51a09ee7599a07a5413fee51`; skill guard tests passed (340).
- **Host parity** (stand-alone `ailsa parity check`): exit 0. Accurate shiftpred tier loads on both hosts (shiftpred 1.2.0); reference database fingerprint equal (DDL hash, row ids, page count, sample rows); fragment database equal; code tree hash equal; Claude Code 2.1.332 and LSD 3.5.3 on both hosts. Warnings, all known: an empty table in each reference database, dirty local tree. A first attempt failed on the LSD version only because the maintainer shell lacked the AILSA tool folder at the front of its `PATH` (an older LSD copy came first); with the tool folder first it passed, and the watchdog is started the same way. The runs use the compute host's LSD.
- **Datasets.** All 25 sample datasets present on the compute host, none containing a result file (present 25, leaky 0). Pass orders copied as case lists (25 lines each, same set). Compute host load at the time about 30 of 80 threads (other users), RAID 60 % used. 7-day quota 34 % before the smoke run.
- **Smoke run** (one small blind dataset outside the sample, full pass conditions: team route, 10 800 s limit, 50 % ceiling, Opus 5.5): the watchdog's parity preflight was clean; the run's record shows limit 10 800 s from the record (`ailsa run budget`). It ended after 12 minutes by the agents' own declaration (outcome proposal, closed by the agent, margin to the limit 10 085 s). Gate `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`: exit 0, all 18 criteria true. 3 solver starts, each approved and passed; 0 nudges, 0 resumes; team formed with 4 specialists; one final-checks refusal, resolved by the agents. Infrastructure classifier: model, Claude Code version and limit as expected.
- **Grader.** `grade_blind.py` read the declared result of skill 0.3.2: 3 candidates extracted, a graded verdict produced (not reported here; the smoke dataset is not part of the measurement), answer-key corrections applied. Grader wall time 1 s for the smoke run, about 50 s extrapolated to all 50 runs, so grading of the passes runs in the foreground.
- **Cleanup and backup.** No leftover process or live tmux server on the compute host; the smoke watchdog pane closed; second copy on the backup host with equal file count (95) and byte sum.
- No fix was needed; pass 1 starts from this state.
