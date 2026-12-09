# Phase 110: Comparison run - Context

**Gathered:** 2026-12-09
**Status:** Ready for planning

<domain>
## Phase Boundary

The reworked frontier skill (skill 0.3.2, Phase 109), full system, runs on the fixed private
25-dataset evaluation sample (Phase 107, EVAL-01) along the team route, and the phase states with
data whether it is good by the bar below (MEAS-01): rank 1 and top 10, compared per dataset with
the old benchmark's results on the same 25, with run-to-run variation measured.

Not in this phase: ablation arms (no-team, no-statistics; MEAS-02 not chosen, see D-05), any change
to the skill driven by the sample's results (D-09), re-running the old skill (Phase 107 D-01), the
repository rename (Phase 111). Host paths must not move while the runs read from them (Phase 111
depends on this phase).

</domain>

<decisions>
## Implementation Decisions

### What counts as good (owner, 2026-12-09; settles Phase 107 D-04)
- **D-01:** The bar is **"not worse"**: the reworked skill is good if its rank-1 count does not
  fall below the old benchmark's result on the same 25 datasets by more than run-to-run noise. The
  old benchmark (Opus 5, paper skill, headless hub-and-spoke, final regrade of 2026-12-02) has
  **12 of 25 at rank 1** (13 in the top 10); the noise margin is 2–3 datasets (docs/SKILLS.md rule
  for skill changes). Concretely: **mean of the two passes ≥ 10 of 25 at rank 1, i.e. ≥ 20 rank-1
  hits out of 50 runs.** Top 10 and the per-size view are reported, not a bar. The report states
  the confound: old runs used Opus 5, new runs Opus 5.5, so a difference is not the skill's alone.
- **D-02:** Mechanics are **reported, not a separate hurdle**. A run without a result (time limit,
  inconclusive, no declared structure) counts as a miss, the strict reading of the old benchmark.
  A run that fails for an **infrastructure** reason (host outage, quota stop, driver crash before
  the agent works) is re-run once and marked as such in the report; chemistry failures are never
  re-run.
- **D-03:** The roadmap goal and success criteria of Phase 110 are reworded to this bar ("not worse
  than the old configuration within run-to-run noise"; criterion 2 on ablations marked not chosen).

### Repeats (owner, 2026-12-09)
- **D-04:** **Two full passes** over all 25 datasets (50 runs). Run-to-run variation is read
  directly from the pairs (per dataset: rank-1 in both / one / neither; agreement rate), and the
  bar (D-01) is applied to the mean of the two passes. Both passes are reported separately as well
  as the mean.

### Ablation arms (owner, 2026-12-09) — MEAS-02
- **D-05:** **No ablation arms in this phase.** Only the full system is measured. After the result
  the owner decides whether the paper needs the no-team comparison (and possibly no-statistics);
  if so, it runs as its own small phase. MEAS-02 stays unticked with the note "not chosen in
  Phase 110".

### Run conditions (owner, 2026-12-09)
- **D-06:** Per-run time limit **3 hours** (10 800 s, watchdog `--deadline 10800`), the same
  effective cap as the old benchmark (each `claude -p` call capped at 3 600 s, no new call after
  9 000 s, so runs stopped at 10 800 s). The coordinator's time budget (Phase 109 D-16) works
  against this limit.
- **D-07:** Quota watchdog ceiling **50 % per 7-day window** for these series (standing default
  30 % elsewhere). In practice one pass per week; the two passes take about two weeks. All runs
  on Opus (owner rule 2026-11-29).

### If the bar is missed (owner, 2026-12-09)
- **D-08:** The phase **ends with the measurement and an analysis of every lost dataset** (lost =
  rank 1 in the old benchmark but not in the new mean, plus every dataset with no result); the
  first place to look is the removal list of Phase 109 (`109-RULES.md`, removed rules). The owner
  then decides on a repair phase.
- **D-09:** **No tuning on the sample inside this phase.** The skill is not changed between or
  during the passes because of what the sample shows; a defect found in the runner or the
  infrastructure may be fixed (it is not the skill), and such a fix is reported. Reason: the sample
  is the measuring instrument for every later change (Phase 107 D-02); adjusting the skill to it
  before the result stands would inflate the figure.

### Publication (owner, 2026-12-09)
- **D-10:** Aggregate results (rank 1, top 10, by size stratum, run-to-run variation, the
  confound note; **no dataset names**) go into the public `docs/BENCHMARK.md` as a new section for
  the reworked skill, plus a note to the paper lane as a file in
  `~/Dropbox/develop/ailsa-paper/.planning/` ending with `END`. The 25 dataset names, per-dataset
  results, run records and the answer key stay private (`~/Dropbox/develop/data/nmrdata/`), so
  the sample stays an unspent instrument. The push happens in the final wave with the owner's yes
  (public repo).

### Claude's Discretion
- **Grading:** exactly the rules of the final benchmark: only structures with the answer's formula
  count, tautomers match, the private `truth_corrections.tsv` applies; grading on vitus only with
  the existing grader (`tests/case-benchmark/grade_blind.py` / the private grading set). Old
  per-dataset results come from `scorecard-final-2026-12-02.tsv` (opus5-baseline / opus5-rest
  per the sample's `old_arm`); they match the draw-time `sample.tsv` (12 rank 1, 13 top 10, no
  row differs).
- **Before pass 1:** host parity check (vitus vs Sheldon, accurate shiftpred tier, DB v6, fragment
  DB, Claude Code pin 2.1.332), Sheldon checkout fast-forwarded by bundle to the commit that is
  measured (recorded in the report), and one smoke run on a dataset **outside** the sample (a
  Phase 109 test-set or spike dataset) under the full conditions.
- **Runner:** team route as in Phase 109 (`scripts/uat_watchdog.py --route team`,
  `tests/case-benchmark/team_driver.py`, `blind_case_team.sh`), one run at a time as tested; the
  strict gate `ailsa run mechanics --gate --flow` per run for the mechanics report. Parallel runs
  only if research shows them safe; the default is sequential.
- **Order:** pass 2 starts after pass 1 has finished (not interleaved per dataset); the dataset
  order within a pass may be shuffled with a recorded seed.
- **Report structure:** a phase report (e.g. `110-COMPARISON.md`, labels only, no names) with
  per-pass and mean figures, a paired table against the old results (both directions), the
  per-size view, variation, mechanics per run (time, tokens, solver runs, gate/flow results,
  time-budget outcomes, identity-review-unavailable count), cost (quota, hours), and the
  confound; private per-dataset table next to the sample.
- **Watchdog panes:** close the herdr panes this lane creates after each pass (owner's
  readability rule).
- **Small open items from Phase 109** (ELIM > 3 warning in `ailsa lsd validate`, `ailsa run budget`
  exit 1 outside a run, 34 aromatic-perception fragments): not part of this phase; touching the
  skill or its tools before the measurement would change what is measured. Leave them for after.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase scope and requirements
- `.planning/ROADMAP.md` § Phase 110 — goal and success criteria (to be reworded per D-03)
- `.planning/REQUIREMENTS.md` — MEAS-01 (this phase), MEAS-02 (not chosen, D-05)

### Evaluation sample and bench (Phase 107)
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-CONTEXT.md` — D-01..D-03 (no
  old re-run, sample as instrument, old results as orientation), D-04 (settled here), private-data
  rules
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-SPIKE.md` — team route (b), strict
  gate criteria
- Private, never in the repo or on Sheldon next to answers:
  `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/` (`sample.tsv`, `cases.txt`, `seed.txt`)

### Workflow as measured (Phase 109)
- `.planning/phases/109-rework-the-case-workflow/109-CONTEXT.md` — D-01..D-16 (channels, gates,
  time budget, test-run rules)
- `.planning/phases/109-rework-the-case-workflow/109-TEST-ROUND-2.md` — runtimes, tokens, quota per
  run (basis of the cost estimate), runner conditions
- `.planning/phases/109-rework-the-case-workflow/109-PROOF-RUN.md` — time-budget behaviour
- `.planning/phases/109-rework-the-case-workflow/109-VERIFICATION.md` — notes for later (open,
  non-blocking)
- `.planning/phases/109-rework-the-case-workflow/109-RULES.md` — kept/replaced/removed rules; first
  place to look for regressions (D-08)

### Benchmark, grading and documentation
- `docs/BENCHMARK.md` — old benchmark figures and conditions (time limit, 14 non-blind datasets,
  grading rules); target of D-10
- `docs/SKILLS.md` § "Measuring both skills" — the "not worse beyond noise" rule (D-01)
- `docs/RUN-RECORD.md` — record layout, mechanics report, time budget
- `tests/case-benchmark/README.md` — runner usage, results layout, grading
- Private grading set: `~/Dropbox/develop/data/nmrdata/benchmark-grading-2026-10-01/`
  (`truth.tsv`, `truth_corrections.tsv`, `*/scorecard-final-2026-12-02.tsv`)

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scripts/uat_watchdog.py` (`--route team`, `--deadline`, ceiling): quota watchdog and batch
  driver for the team route.
- `tests/case-benchmark/team_driver.py`, `blind_case_team.sh`: drive one interactive team session
  per dataset on Sheldon.
- `tests/case-benchmark/grade_blind.py`, `build_benchmark_table.py`: grading (vitus only) and
  benchmark tables.
- `src/ailsa/record/mechanics.py` (`ailsa run mechanics --gate --flow`): per-run mechanics and the
  strict gate; termination reason and time-budget position.
- `src/ailsa/record/parity.py` (`ailsa parity check`): host parity before the passes.
- `tests/case-benchmark/draw_eval_sample.py`: how the sample was drawn (seed, strata).

### Established Patterns
- Compute only on Sheldon; code reaches it by git bundle + `merge --ff-only`, never by push.
- Answer key and grading only on vitus; nothing answer-bearing in the repo or on Sheldon.
- The repo is public: no dataset names of the sample, no compound identities, no vendor names, no
  private access details in tracked files.
- Subagents never push, never use `rm`, `sed -i` or `git stash`, never tick REQUIREMENTS.md.
- pytest files from `tests/` and `tests/record/` are not mixed on one command line.

### Integration Points
- Results land under the Sheldon results directory per pass; grading reads them on vitus after
  transfer of answer-free artefacts.
- `docs/BENCHMARK.md` gets the new section (D-10); the paper lane gets a file note.

</code_context>

<specifics>
## Specific Ideas

- The owner's framing holds: "Eigentlich wollen wir nur, dass Ailsa erfolgreich ist." The phase
  establishes whether the reworked skill is good, not that it beats the old one.
- Cost basis (Phase 109 round 2): small molecules about 15 minutes per run, large ones 45 minutes
  up to the limit; 8 runs used 12 % of the weekly quota. Estimate per pass of 25 (15 with ≥ 26
  heavy atoms): about 35–40 % of the weekly quota and about a day of Sheldon time.
- Sample composition: 4 datasets ≤ 20 heavy atoms, 6 with 21–25, 7 with 26–30, 8 with ≥ 31; none
  is on the list of 14 non-blind datasets (checked 2026-12-09).

</specifics>

<deferred>
## Deferred Ideas

- No-team ablation arm (and possibly no-statistics, which needs a switch that does not exist yet)
  as its own phase, if the owner decides after Phase 110 that the paper needs it (D-05).
- Repair phase if the bar is missed (D-08), driven by the per-dataset loss analysis.
- Small Phase 109 leftovers (ELIM warning, `run budget` exit code outside a run, aromatic-perception
  fragments) after the measurement.

### Reviewed Todos (not folded)
- `2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md` — matched on keywords only; a
  structure-generation gap, not a measurement task (also not folded in Phases 107 and 109).

</deferred>

---

*Phase: 110-comparison-run*
*Context gathered: 2026-12-09*
