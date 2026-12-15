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

## Result against the bar

H1 = 19, H2 = 19, H1 + H2 = 38 of 50 rank-1 hits against the bar of 20; the mean is 19.0 of 25 per pass. Runs without a result count as misses (2 in pass 1, 4 in pass 2). **The bar is met.**

Passing means no evidence of being worse by more than about two datasets, not that the new skill is equal or better. Read together with the confounds below, the result is: no evidence of being worse, and a clear gain on this sample (the paired tests below point the same way), but not a measured effect of the skill alone.

The Wilson 95 % interval for 38 of 50 is 62.6 to 85.7 %. The two passes ran on the same 25 datasets and are not independent, so this interval is optimistic.

Old reference correction (2026-12-14, after the sample was drawn and before grading): the paper lane's check of the closed benchmark's answer keys moved one sample dataset to rank 1 in the old results. The old reference on the sample is therefore **13 of 25 at rank 1 and 14 in the top 10**, not 12 and 13 as at the draw. The owner kept the pre-registered bar of 20 of 50. With the corrected reference the rule that produced the bar (old result minus a noise allowance of 2 to 3 datasets per pass) gives 20 to 22 of 50, so 20 lies at the lower edge of the noise range; the bar was cleared by 18 hits.

## Per pass and mean

Counts of 25 runs; intervals are Wilson 95 %.

| | rank 1 | top 10 | no result | rank 1 among runs with a result |
|---|---|---|---|---|
| old benchmark (single run, Opus 5, corrected key) | 13 (52.0 %, 33.5 to 70.0) | 14 (56.0 %, 37.1 to 73.3) | not tabulated | not tabulated |
| pass 1 | 19 (76.0 %, 56.6 to 88.5) | 19 (76.0 %) | 2 | 19 of 23 (82.6 %) |
| pass 2 | 19 (76.0 %, 56.6 to 88.5) | 19 (76.0 %) | 4 | 19 of 21 (90.5 %) |
| mean of the passes | 19.0 (76.0 %) | 19.0 (76.0 %) | 3.0 | 38 of 44 (86.4 %) |

Top 10 equals rank 1 in both passes: every run that had the answer in its list had it first. The probability of at least 20 of 50 at a true rank-1 rate p was fixed beforehand: 0.899 at p 0.48, 0.761 at 0.44, 0.554 at 0.40, 0.325 at 0.36, 0.145 at 0.32.

## Paired with the old results

Rank 1 against the corrected old reference, per dataset, exact sign test on the discordant pairs:

| | both | old only | new only | neither | b / c, p |
|---|---|---|---|---|---|
| pass 1 | 13 | 0 | 6 | 6 | 0 / 6, p 0.031 |
| pass 2 | 12 | 1 | 7 | 5 | 1 / 7, p 0.070 |

Classes over the 25 datasets, both passes together: lost in both passes 0, lost in one pass 1, gained in both passes 6, gained in one pass 1, kept 12, never solved 5. With the uncorrected draw-time reference (12 of 25) the same classes read 0 / 1 / 7 / 1 / 11 / 5 and the pass-2 test p 0.039; this is given for transparency only, the corrected reference is the one that applies. The tests assume independent datasets and a single old run per dataset whose own noise is unknown.

## Run-to-run variation

Rank 1 and top 10 alike: both passes right on 18 datasets, exactly one pass right on 2, neither on 5 (sum 25). Agreement 0.92, kappa 0.78 (descriptive), |H1 - H2| = 0. For orientation, the earlier repeat of 15 datasets (docs/SKILLS.md, "Measuring both skills") agreed on 11 of 15 (0.73); the 25 datasets here agree on 23. Two datasets flipped, in opposite directions, so the totals of the two passes are equal although the two runs differ on 2 datasets.

## By size

Rank 1 and top 10 per stratum of heavy atoms (old = corrected reference, single run).

| stratum | n | old rank 1 | H1 | H2 | mean | old top 10 | T1 | T2 |
|---|---|---|---|---|---|---|---|---|
| up to 20 | 4 | 3 | 4 | 4 | 4.0 | 3 | 4 | 4 |
| 21 to 25 | 6 | 4 | 5 | 5 | 5.0 | 4 | 5 | 5 |
| 26 to 30 | 7 | 3 | 6 | 6 | 6.0 | 4 | 6 | 6 |
| 31 and more | 8 | 3 | 4 | 4 | 4.0 | 3 | 4 | 4 |

Cells of 4 to 8 datasets are descriptive only; no stratum carries a test.

## Mechanics

Gate `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5`, once per pass. Exit code 1 in both passes (a finding, not a failure of the phase): 21 of 25 runs pass every criterion in each pass.

| | pass 1 | pass 2 |
|---|---|---|
| runs passing the gate | 21 of 25 | 21 of 25 |
| failing criteria (runs) | nudges within cap 3, DA results copied 2, gate decisions recorded 1, review loop in both directions 1 | nudges within cap 4, DA results copied 1 |
| minutes per run, median / maximum | 41.7 / 172.2 | 38.1 / 151.1 |
| output tokens per run, median / maximum | 181 445 / 423 218 | 207 209 / 380 532 |
| solver starts / passes | 353 / 351 | 287 / 287 |
| settled by declaration / agent close / neither | 25 / 0 / 0 | 24 / 1 / 0 |
| median margin to the limit (minutes) | 138.3 | 141.9 |
| identity reviews unavailable | 0 | 0 |
| driver nudges | 3 | 4 |

No run ended by the 10 800 s limit. Declared outcome classes (as declared, not graded): pass 1 proposal 18, under-determined proposal 5, inconclusive 1, no structure fits 1; pass 2 proposal 17, under-determined proposal 4, inconclusive 3, no declaration 1 (the agent-closed run).

Per run (label, size stratum, gate result, declared outcome class, end reason, minutes, output tokens, solver starts / passes, settled by, margin to the limit in minutes). The table has no grade column.

| run | stratum | gate | declared outcome | end reason | minutes | output tokens | solver starts / passes | settled by | margin (min) |
|---|---|---|---|---|---|---|---|---|---|
| p1-a01 | le20 | pass | proposal | declared | 12.7 | 75 672 | 2 / 2 | declaration | 167.3 |
| p1-a02 | 21-25 | pass | proposal | declared | 46.7 | 210 179 | 10 / 10 | declaration | 133.4 |
| p1-a03 | 21-25 | pass | proposal under determined | declared | 41.7 | 242 009 | 7 / 7 | declaration | 138.3 |
| p1-a04 | ge31 | pass | proposal | declared | 112.2 | 390 453 | 27 / 27 | declaration | 67.9 |
| p1-a05 | le20 | pass | proposal | declared | 15.3 | 99 268 | 4 / 4 | declaration | 164.8 |
| p1-a06 | 26-30 | pass | proposal | declared | 23.8 | 143 016 | 5 / 5 | declaration | 156.3 |
| p1-a07 | 26-30 | pass | proposal | declared | 62.6 | 423 218 | 29 / 29 | declaration | 117.5 |
| p1-a08 | 21-25 | pass | proposal | declared | 21.1 | 104 361 | 5 / 5 | declaration | 159.0 |
| p1-a09 | 26-30 | pass | proposal | declared | 24.1 | 117 232 | 4 / 4 | declaration | 156.0 |
| p1-a10 | 26-30 | pass | proposal | declared | 22.3 | 148 356 | 5 / 5 | declaration | 157.8 |
| p1-a11 | 21-25 | pass | proposal | declared | 29.0 | 124 581 | 4 / 4 | declaration | 151.1 |
| p1-a12 | 21-25 | pass | proposal | declared | 26.7 | 141 547 | 5 / 5 | declaration | 153.4 |
| p1-a13 | 26-30 | pass | proposal under determined | declared | 108.0 | 337 446 | 20 / 20 | declaration | 72.1 |
| p1-a14 | ge31 | pass | proposal under determined | declared | 53.8 | 271 324 | 16 / 16 | declaration | 126.2 |
| p1-a15 | 26-30 | fail | proposal | declared | 134.6 | 274 864 | 12 / 12 | declaration | 45.5 |
| p1-a16 | ge31 | fail | proposal under determined | declared | 143.6 | 363 366 | 20 / 20 | declaration | 36.4 |
| p1-a17 | le20 | pass | proposal | declared | 24.4 | 132 225 | 11 / 11 | declaration | 155.7 |
| p1-a18 | ge31 | pass | proposal | declared | 80.1 | 420 269 | 83 / 83 | declaration | 100.0 |
| p1-a19 | ge31 | pass | proposal | declared | 64.9 | 173 701 | 5 / 5 | declaration | 115.2 |
| p1-a20 | 26-30 | pass | proposal | declared | 36.0 | 181 445 | 4 / 4 | declaration | 144.1 |
| p1-a21 | le20 | pass | proposal | declared | 17.1 | 122 461 | 6 / 6 | declaration | 162.9 |
| p1-a22 | 21-25 | pass | inconclusive | declared | 134.6 | 359 682 | 17 / 17 | declaration | 45.5 |
| p1-a23 | ge31 | pass | proposal | declared | 69.5 | 343 144 | 34 / 34 | declaration | 110.5 |
| p1-a24 | ge31 | fail | no structure fits | declared | 21.8 | 153 092 | 0 / 0 | declaration | 158.3 |
| p1-a25 | ge31 | fail | proposal under determined | declared | 172.2 | 305 340 | 18 / 16 | declaration | 7.8 |
| p2-a01 | le20 | pass | proposal | declared | 14.6 | 98 203 | 6 / 6 | declaration | 165.4 |
| p2-a02 | 21-25 | pass | proposal | declared | 28.4 | 194 335 | 11 / 11 | declaration | 151.7 |
| p2-a03 | 21-25 | pass | proposal under determined | declared | 21.5 | 172 865 | 6 / 6 | declaration | 158.5 |
| p2-a04 | ge31 | fail | inconclusive | declared | 133.7 | 358 168 | 14 / 14 | declaration | 46.4 |
| p2-a05 | le20 | pass | proposal | declared | 18.7 | 143 157 | 6 / 6 | declaration | 161.3 |
| p2-a06 | 26-30 | pass | proposal | declared | 41.3 | 141 000 | 6 / 6 | declaration | 138.8 |
| p2-a07 | 26-30 | pass | proposal | declared | 38.1 | 291 962 | 23 / 23 | declaration | 141.9 |
| p2-a08 | 21-25 | pass | proposal | declared | 19.7 | 133 809 | 4 / 4 | declaration | 160.3 |
| p2-a09 | 26-30 | pass | proposal | declared | 29.2 | 171 100 | 6 / 6 | declaration | 150.8 |
| p2-a10 | 26-30 | pass | proposal | declared | 24.2 | 169 662 | 5 / 5 | declaration | 155.8 |
| p2-a11 | 21-25 | pass | proposal | declared | 22.7 | 119 625 | 5 / 5 | declaration | 157.3 |
| p2-a12 | 21-25 | pass | proposal | declared | 34.3 | 134 147 | 5 / 5 | declaration | 145.8 |
| p2-a13 | 26-30 | pass | proposal under determined | declared | 48.2 | 372 145 | 57 / 57 | declaration | 131.9 |
| p2-a14 | ge31 | pass | proposal under determined | declared | 69.2 | 317 168 | 24 / 24 | declaration | 110.9 |
| p2-a15 | 26-30 | fail | proposal | declared | 86.6 | 356 953 | 10 / 10 | declaration | 93.4 |
| p2-a16 | ge31 | fail | inconclusive | declared | 146.6 | 371 497 | 13 / 13 | declaration | 33.5 |
| p2-a17 | le20 | pass | proposal | declared | 26.3 | 158 747 | 7 / 7 | declaration | 153.7 |
| p2-a18 | ge31 | pass | proposal | declared | 42.4 | 207 209 | 5 / 5 | declaration | 137.7 |
| p2-a19 | ge31 | pass | proposal | declared | 30.7 | 211 184 | 6 / 6 | declaration | 149.4 |
| p2-a20 | 26-30 | pass | proposal | declared | 46.2 | 249 844 | 8 / 8 | declaration | 133.9 |
| p2-a21 | le20 | pass | proposal | declared | 20.5 | 148 277 | 11 / 11 | declaration | 159.5 |
| p2-a22 | 21-25 | pass | inconclusive | declared | 129.5 | 380 532 | 17 / 17 | declaration | 50.6 |
| p2-a23 | ge31 | pass | proposal | declared | 38.8 | 211 536 | 5 / 5 | declaration | 141.3 |
| p2-a24 | ge31 | pass | proposal under determined | declared | 106.0 | 283 159 | 13 / 13 | declaration | 74.1 |
| p2-a25 | ge31 | fail | None | closed | 151.1 | 313 476 | 14 / 14 | agent close | 28.9 |

## Infrastructure re-runs

None. In both passes every case was classified by the pre-fixed rule as having a result or as a miss (pass 1: 23 results, 2 misses; pass 2: 21 results, 4 misses), none as an infrastructure failure, so no case was re-run and no re-run folder exists.

Runner and host events during the passes, none of which changed a run's conditions (model, binary, limit and skill unchanged): the watchdog was moved from a terminal pane to a detached background process on the owner's instruction (2026-12-10); one pass-1 case was launched under a foreign quota reading (34 % shown instead of 52 %, source unknown) above the 50 % ceiling; two transient ssh failures in pass 2, continued by the watchdog without intervention. No runner or tool fix was made in either pass, so there is no fix commit to list.

## Cost

The 7-day quota readings include the owner's own use in the same windows (same account on both hosts).

| | pass 1 | pass 2 |
|---|---|---|
| first launch | 2026-12-10 | 2026-12-12 |
| last end | 2026-12-12 | 2026-12-15 |
| 7-day reading at first launch | 35 % | about 64 % |
| 7-day reading at the end | 64 % | about 94 % |
| ceilings (owner decisions) | 50 %, raised to 60 % then 70 % | 70 %, raised to 85 %, 90 %, 95 % |
| hold hours (quota) | about 28 | about 32 |
| wall hours | 56.5 | 56.4 |
| compute-host run hours | 25.0 | 22.8 |

Total compute-host run hours 47.8. Backup copies on a second host: pass 1 7 520 files (9.93 GB), pass 2 6 767 files (14.38 GB), plus the 52-file folders of gate reports; file counts and byte sums equal on both sides. The ceiling raises are deviations from the fixed 50 % ceiling (D-07), all owner decisions made to keep the weekend budget usable; a ceiling only decides when the next case may start and does not alter a run's conditions.

## Confounds and caveats

- (a) The old result is a single run per dataset; its own noise is unknown.
- (b) The sample was drawn stratified with 13 of the 25 datasets unsolved at rank 1 in the old benchmark at the draw (12 of 25 unsolved after the 2026-12-14 key correction), so the old rate on the sample is not the benchmark-wide rate (about 70 %), and regression toward the mean works in both directions.
- (c) A difference is not the skill's alone. Model: Opus 5 then, Opus 5.5 now. Route and skill: headless hub-and-spoke paper skill then, team route with skill 0.3.2 now. Claude Code: 2.1.205 then, 2.1.332 now. Reference database and ranking: shiftpred ranking and database version 6 now, the earlier database and ranking then.
- (d) The 3-hour cap is equal, but the new skill's own time budget (no new iteration from minute 159, closing from minute 168) ends runs earlier by declaration, so inconclusive outcomes are new in kind.
- (e) n = 25 per pass: differences of 2 to 3 datasets are noise.

## Losses

Analysed against the corrected old reference: 0 datasets lost in both passes, 1 lost in exactly one pass, 5 datasets with at least one run without a result (the one lost in a single pass is among them). 10 final runs; 6 of them ended without a result (2 in pass 1, 4 in pass 2).

| Category (first match wins) | Runs |
|---|---|
| solved (the other pass of a dataset lost or without a result in one pass) | 2 |
| no result, answer generated (older ranking held it, the newer decisive ranking lacked it, declared inconclusive) | 1 |
| no result, answer not generated or not shown generated | 5 |
| declared a wrong candidate, answer not generated | 2 |
| infrastructure twice | 0 |
| declared other / ranked below 1 | 0 |

Of the 5 runs without a result and an answer not generated, 1 stopped before any solver round (the setup stage judged the data inconsistent with the formula, at minute 22 of 180) and 4 ran the solver.

By dataset (both passes combined): the answer was never generated in either pass for 3 datasets (structure-generation limit with capped enumerations; for 2 of them, 3 or more rounds could not be read back, so "not generated" means in no ranking and no readable set); generated but not chosen in the losing pass for 1; no search run in the losing pass, solved in the other pass, for 1. By stratum, 0 of the 5 datasets are up to 20 atoms, 1 is 21 to 25, 0 is 26 to 30 and 4 are 31 and more.

Endings: 9 declarations and 1 agent close (the conversion of an oversized solution set timed out). None ended by the time limit; 1 run declared inside the closing window (minute 172 of 180); 2 declaration texts cite the time budget. The 6 runs without a result ended around minute 135 of 180 on median, 5 of them with 29 to 51 minutes unused. One termination text names the ten-iteration cap; a single re-examination cycle preceded the end in 6 runs.

Implicated rules of Phase 109 (removed or replaced rules first; verdicts are readings of the records, no run was repeated): the removed conversion-size rules match the situation in 4 runs (14 failed conversions of oversized sets), plausible for 2 runs that ended without a ranking or on a capped sample, not proven; the removed solution-count bands are context in the 9 runs that ran the solver (cap reached in 6 to 17 rounds), not shown to matter; the removed elimination ceiling, the replaced fixed shift-error values and fixed one-bond window, the replaced text rules (now gates) and the removed chemist threshold numbers are not implicated in any run. Kept rules that ended runs, as candidate repair points rather than regressions: the ten-iteration cap and single re-examination rule (6 runs) and declaration against the explicit decisive ranking (1 run).

Solver facts: 6 to 17 rounds at the 20 000 cap per run that ran the solver; 2 to 8 rounds per such run ended by timeout without a solution; 0 to 18 rounds per run whose output the converter could not read back.

The per-dataset analysis is private.

## Verdict

The bar is met: H1 + H2 = 38 of 50 against 20, with 19 of 25 in each pass against an old 13 of 25 on the corrected reference. This is no evidence of being worse and a clear gain on this sample, within the confounds of model, route, Claude Code version, database and ranking, time budget, single old run and the stratified draw.

D-09: the skill was not changed. `tests/skill_files.sha256` has the same checksum as in the pre-flight record (`dc47dae9...fee51`), and `git diff fb9dc277 HEAD -- src/ailsa scripts tests pyproject.toml` (measured commit against the current head) is empty; no runner fix was made, so none is listed.

What follows: the bar is met, so it triggers no repair phase (D-08); the 6 runs without a result and the kept rules that ended runs are listed above for the owner to decide whether a repair phase is still worth it. Ablation arms for the paper (D-05) were not chosen in this phase; the owner decides about them.
