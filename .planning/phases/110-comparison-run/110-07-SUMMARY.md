---
phase: 110-comparison-run
plan: 07
subsystem: measurement
tags: [benchmark, report, publication, answer-key-correction]
requires: [110-06]
provides:
  - 110-COMPARISON.md complete (labels only)
  - public aggregates section in docs/BENCHMARK.md
  - paper-lane note (outside this repository, not committed there)
  - closed-benchmark figures in README.md and docs/BENCHMARK.md aligned with the seven corrected answer keys
affects: [110-08]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-07-SUMMARY.md
  modified:
    - .planning/phases/110-comparison-run/110-COMPARISON.md
    - docs/BENCHMARK.md
    - README.md
decisions:
  - "Bar result worded as: no evidence of being worse, a clear gain on this sample, with the confounds (model, route and skill, Claude Code, database and ranking, time budget, single old run, stratified draw, n = 25)"
  - "The pass-level paired test uses the corrected old reference (13 of 25); the uncorrected one is given in one line"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 110 Plan 07: Report and publication text

Aggregates and labels only; nothing pushed.

## Result written up

- Bar met: H1 = 19, H2 = 19, sum 38 of 50 against 20; top 10 equal to rank 1; old reference on the same 25 datasets 13 rank 1 / 14 top 10 after the 2026-12-14 answer-key correction (20 stated as the lower edge of the noise range, bar kept by the owner).
- Paired: pass 1 0 / 6, p 0.031; pass 2 1 / 7, p 0.070. Variation both 18 / one 2 / neither 5, agreement 0.92.
- 110-COMPARISON.md has all eleven sections, a labelled per-run mechanics table without a grade column, the conditions deviations (ceiling raises, one case under a foreign quota reading, watchdog as background process), and states that skill and agent-called code are unchanged (checksum equal to the pre-flight value, `git diff` of the measured commit against HEAD over `src`, `scripts`, `tests`, `pyproject.toml` empty, 340 guard tests passed).

## Closed-benchmark alignment (Task 3)

`scripts/build_benchmark_table.py` was timed on one results folder (3 s for 15 datasets), so the full run (about 1 to 2 minutes) ran as a background process with a log on vitus; a second background run recomputed the arm, size and paired figures with the same grader functions. Result: Opus 5 182 / 256 at rank 1 (71.1 %), 193 in the top 10 (75.4 %); 78.8 % and 83.5 % of the 231 runs with a report; without the fourteen non-blind datasets 171 / 242 (70.7 %) and 181 / 242 (74.8 %); 37 missed, 25 no report. This equals the paper's round-21 figures and the public explorer; no difference found. Opus 4.8 unchanged (40 / 44). Only two table rows changed (two runs moved up); the other three newly corrected keys change no result.

Derived figures updated: size band 21 to 25 now 53 / 70; truth present in 194 reports, 193 in the top 10; arms main campaign 112 / 138 (121 top 10) and re-run 70 / 93 (72); paired Opus 4.8 against Opus 5 on 101 datasets 39 vs 69 (3 : 33, p 2.3e-7; on the 92 with both reports 33 : 1, p 4.1e-9). README and the BENCHMARK status note, correction paragraph (seven keys, one sentence each, no structures) and tables were updated.

## Commits

- 59ec86a4 docs(110-07): comparison report
- 8e46efdf docs(110-07): benchmark section for the reworked skill on the evaluation sample
- fa85e010 docs(110-07): align benchmark figures with the corrected answer key

The paper-lane note `answers-from-lucy-ng-2026-12-15-comparison-run.md` (German, aggregates only, last line END, leak check file counts 0) was written in the paper repository and not committed there.

## Deviations from Plan

None to the plan text. Notes:

- The plan's "Task 3" was added on the owner's request; as asked, the paper note mentions both results.
- The leak check prints non-zero `sample_names` / `added_case_numbers` after Task 3 because the corrected cases appear by number in the correction paragraph and the dataset table (allowed by the owner's rule); the lines were inspected and contain no sample marking. The correction paragraph does not say which two runs moved.
- Not done (out of scope): the slide deck under `docs/infographics/` still shows 180 / 256 and 191 / 256; refresh at milestone close (`build.py`). The tool-level re-ranking section in BENCHMARK.md is a separate measurement on the 2026-12-02 keys and was left unchanged.

## Known Stubs

None.

## Self-Check: PASSED
