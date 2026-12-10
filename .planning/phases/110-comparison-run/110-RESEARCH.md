# Phase 110: Comparison run - Research

**Researched:** 2026-12-10
**Domain:** operational measurement (unattended team-route CASE runs on the compute host, grading on the maintainer Mac, statistics, one docs section)
**Confidence:** HIGH for the runner chain, grading and mechanics tooling (read from the code and from Phase 109 records); MEDIUM for cost and duration (extrapolated from 8 + 1 runs); MEDIUM for the quota-snapshot behaviour over multi-day waits (read from code, never run for 50 runs)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** The bar is "not worse": rank-1 count does not fall below the old benchmark's result on the same 25 datasets by more than run-to-run noise. Old benchmark (Opus 5, paper skill, headless hub-and-spoke, final regrade of 2026-12-02): **12 of 25 at rank 1** (13 in the top 10); noise margin 2-3 datasets (docs/SKILLS.md rule). Concretely: **mean of the two passes >= 10 of 25 at rank 1, i.e. >= 20 rank-1 hits out of 50 runs.** Top 10 and the per-size view are reported, not a bar. The report states the confound: old runs used Opus 5, new runs Opus 5.5.
- **D-02:** Mechanics are reported, not a separate hurdle. A run without a result (time limit, inconclusive, no declared structure) counts as a miss. A run that fails for an **infrastructure** reason (host outage, quota stop, driver crash before the agent works) is re-run once and marked as such in the report; chemistry failures are never re-run.
- **D-03:** The roadmap goal and success criteria of Phase 110 are reworded to this bar ("not worse than the old configuration within run-to-run noise"; criterion 2 on ablations marked not chosen).
- **D-04:** Two full passes over all 25 datasets (50 runs). Variation read from the pairs (per dataset: rank 1 in both / one / neither; agreement rate); the bar is applied to the mean of the two passes. Both passes reported separately and as the mean.
- **D-05:** No ablation arms. MEAS-02 stays unticked with the note "not chosen in Phase 110".
- **D-06:** Per-run time limit 3 hours (10 800 s, watchdog `--deadline 10800`), same effective cap as the old benchmark. The coordinator's time budget (Phase 109 D-16) works against this limit.
- **D-07:** Quota watchdog ceiling 50 % per 7-day window for these series (standing default 30 % elsewhere). In practice one pass per week. All runs on Opus.
- **D-08:** If the bar is missed: the phase ends with the measurement and an analysis of every lost dataset (rank 1 in the old benchmark but not in the new mean, plus every dataset with no result); first place to look is the removal list of Phase 109 (`109-RULES.md`). The owner then decides on a repair phase.
- **D-09:** No tuning on the sample inside this phase. The skill is not changed between or during the passes; a runner/infrastructure defect may be fixed and is reported.
- **D-10:** Aggregate results (rank 1, top 10, by size stratum, run-to-run variation, confound note; **no dataset names**) go into the public `docs/BENCHMARK.md` as a new section, plus a note to the paper lane as a file in `~/Dropbox/develop/ailsa-paper/.planning/` ending with `END`. The 25 dataset names, per-dataset results, run records and the answer key stay private. The push happens in the final wave with the owner's yes (public repo).

### Claude's Discretion
- Grading: exactly the rules of the final benchmark (formula match, tautomers, private `truth_corrections.tsv`), on vitus only, with the existing grader. Old per-dataset results from `scorecard-final-2026-12-02.tsv` (they match the draw-time `sample.tsv`: 12 rank 1, 13 top 10, no row differs).
- Before pass 1: host parity check, Sheldon checkout fast-forwarded by bundle to the measured commit (recorded in the report), one smoke run on a dataset outside the sample under the full conditions.
- Runner: team route as in Phase 109 (`scripts/uat_watchdog.py --route team`, `team_driver.py`, `blind_case_team.sh`), one run at a time; strict gate `ailsa run mechanics --gate --flow` per run. Parallel runs only if research shows them safe; default sequential.
- Order: pass 2 starts after pass 1 finished; dataset order within a pass may be shuffled with a recorded seed.
- Report structure: phase report (e.g. `110-COMPARISON.md`, labels only) with per-pass and mean figures, paired table against the old results (both directions), per-size view, variation, mechanics per run, cost, confound; private per-dataset table next to the sample.
- Watchdog panes: close the herdr panes this lane creates after each pass.
- Small Phase 109 leftovers (ELIM > 3 warning, `ailsa run budget` exit 1 outside a run, 34 aromatic-perception fragments): not part of this phase.

### Deferred Ideas (OUT OF SCOPE)
- No-team / no-statistics ablation arm (own phase later, if the owner decides).
- Repair phase if the bar is missed.
- Small Phase 109 leftovers after the measurement.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MEAS-01 | The reworked skill (full system) has run on the evaluation sample and is compared at rank 1 and top 10 with the old configuration, with run-to-run variation stated. | Sections "Runner chain", "Grading", "Statistics", "Plan structure": two passes of 25, graded on vitus, paired against `sample.tsv` old columns, variation from per-dataset pairs. |
| MEAS-02 | Ablation arms if the user decides so. | Decided: not chosen (D-05). Record "not chosen in Phase 110" in REQUIREMENTS.md as a note (not ticked); no ablation run is planned. The no-statistics arm would need a switch that does not exist; the no-team arm would be the headless route that already exists. Both are out of scope. |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Compute only on Sheldon (or Ponder/Draco/Ara); nothing over one minute runs on vitus. The quota watchdog and a herdr pane are allowed (long-lived, non-computing); a local `sleep` loop waiting on a log is a waiter, not a job.
- Answer key and grading only on vitus; nothing answer-bearing on Sheldon or in the repo. The repo is public: no dataset names of the sample, no compound identities, no vendor names (the shift-prediction vendor is never named), no private access details (relay addresses, ports, user names) in any tracked file, including PLAN/SUMMARY/RESEARCH files.
- HOSE codes: no explicit hydrogens (irrelevant here, skill and tools are frozen).
- The skill and its tools are not changed during the measurement (D-09). `tests/test_skill_files_unchanged.py` / `tests/skill_files.sha256` guard the skill files.
- Subagents never push, never use `rm`, `sed -i` or `git stash`, never tick REQUIREMENTS.md. Pytest files from `tests/` and `tests/record/` are not mixed on one command line.
- Short, reviewable commands: one thing per call; fresh folders instead of deleting.
- Owner actions last: everything that needs Christoph (push yes, any upload) goes into the final wave; no mid-phase stop for him.
- No orphaned processes: after each pass check the compute host for leftover `claude`/solver/driver processes and close the watchdog pane.
- Back up expensive run data at once on a second host (Phase 109 copied results to Ponder and compared file counts and byte sizes).
- All commands in plans use the `/gsd-<command>` hyphen form when addressed to the owner.

## Summary

The whole phase is an operational loop around tooling that already exists and was proven in Phase 109 (8-run rounds, a proof run, strict gate with `--flow`). **No new code is needed for the runs.** Per pass: start `scripts/uat_watchdog.py --route team --cases <25> --results-dir <new folder on Sheldon> --deadline 10800 --seven-day-max 50` in a herdr pane on vitus; it drives `team_driver.py` on Sheldon one case at a time, pauses by itself when the 7-day quota reaches the ceiling and resumes when the window turns over, and on restart with the same command skips every case that already has a `meta.json`/terminal `driver.json`. Per-run output lands in `<results>/<CASE>/` with `meta.json`, `driver.json`, `mechanics.json/.md`, `ailsa-runs/<run>/` and, if a candidate was declared, `analysis/final_results.md`. Grading takes only `meta.json` + `analysis/final_results.md` per case, so only that answer-free subset needs to travel to vitus; mechanics can be produced on Sheldon for the whole tree in one call.

The sample's 25 datasets are **already on Sheldon** in the benchmark data folder (the same folder the old benchmark used; verified: 25 of 25 present, none holds a leftover `analysis/final_results.md`), so no copying is needed. The pinned Claude Code 2.1.332 exists on Sheldon, the reference DB and fragment DB paths the watchdog uses exist, Sheldon's checkout is at `1ddc0660`; the 13 local commits since are documentation only (no change under `src/`, `scripts/`, `tests/`, `pyproject.toml`), so the measured code and skill (0.3.2) already equal local. The planner should still record both HEADs and the skill hash in the report.

The honest risks are not technical but about waiting and statistics: (1) the watchdog reads the quota snapshot that only refreshes while an interactive Claude Code session on vitus renders its statusline, so a multi-day wait needs the lane to touch the snapshot regularly; (2) the quota is shared with the owner's own use (7-day at 33 % on 2026-12-10, resets 2026-12-15 03:00 UTC), so pass 1 is best started right after that reset; (3) the bar "mean >= 10/25" is lenient by design (if the true rate equalled the old one, about 90 % chance to pass; at 10/25 true rate about 55 %), the report must say so.

**Primary recommendation:** Run exactly the Phase 109 runner chain with `--deadline 10800 --seven-day-max 50 --chunk 1`, one new results folder per pass, grade on vitus with `grade_blind.py` against the private truth, and compute the paired and variation statistics with a small private script (exact sign test + per-dataset agreement); publish only aggregates.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Launching/pausing runs by quota | vitus (watchdog in herdr pane) | Sheldon (driver) | Quota snapshot exists only on vitus; driver and runs live on Sheldon |
| Running a CASE run (team route) | Sheldon (tmux + Claude Code + LSD) | - | Compute rule; blind datasets and DB are there |
| Mechanics report + strict gate | Sheldon (reads records in place) | vitus (copy of small outputs) | Run records are large (about 0.7 GB per run incl. transcripts); report files are tiny |
| Grading against the answer key | vitus | - | Answer key never on Sheldon |
| Statistics, report, docs section | vitus | - | Private per-dataset data; public output is aggregate only |
| Backup of run trees | Ponder (second uni host) | - | Expensive, non-reproducible data |

## Standard Stack

No new packages. Everything is in the repo and in the existing environments.

### Core
| Tool | Where | Purpose |
|------|-------|---------|
| `scripts/uat_watchdog.py` | vitus, herdr pane | quota-gated launcher, parity preflight, resume on restart |
| `tests/case-benchmark/team_driver.py`, `blind_case_team.sh` | Sheldon (started by the watchdog over ssh) | one interactive team session per case, nudges, forced exit, sweeps, writes `driver.json`/`mechanics.json` |
| `ailsa run mechanics --results ... --cases-file ... --gate --flow --expect-model claude-opus-5-5 --out DIR` | Sheldon | whole-tree mechanics + strict gate + `table.md/json` |
| `ailsa parity check` | vitus (called by the watchdog; also stand-alone) | host parity |
| `tests/case-benchmark/grade_blind.py` | vitus, with `CASE_GROUNDTRUTH` | verdict + rank per run |
| Python 3 + RDKit (`~/.venvs/ailsa-pinned`) | vitus | grader dependency; the statistics script needs only the standard library (`math.comb`) |

### Package Legitimacy Audit
No external packages are installed in this phase. Packages removed: none. Packages flagged: none.

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `--route team` one at a time | parallel `-k 2` | Not tested in Phase 109/107 for 3 h runs; shared 80-thread host at load about 30; quota burns twice as fast against the same ceiling; default stays `-k 1`. |
| `scripts/build_benchmark_table.py` | private script | The table builder writes the **public** per-dataset table into `docs/BENCHMARK.md`; it must not be used for the sample (per-dataset results private). Use `grade_blind.py` plus a private script. |

## Runner chain (item 1)

**Invocation** [VERIFIED: scripts/uat_watchdog.py, scripts/README.md, 109-TEST-ROUND-2.md, 109-PROOF-RUN.md]:

```bash
herdr pane split --current --direction down --cwd "$PWD" --no-focus     # then note the pane id
herdr pane run <pane> "python3 -u scripts/uat_watchdog.py --route team \
  --cases $(cat <private ordered case list>) \
  --results-dir /mnt/raid_drive/chris/<new pass folder> \
  --deadline 10800 --seven-day-max 50 --chunk 1 --poll 120 2>&1 | tee <private log file>"
```

Facts the planner needs:
- `--results-dir` is required, absolute, no spaces; the four paper folders are refused; a folder already holding runs of another model (or no model) is refused. Use one **new** folder per pass (e.g. `...-110-pass1`, `...-110-pass2`) and a third fresh one for infrastructure re-runs. Sheldon already has `case-uat-results-106` (an older series) - do not reuse.
- **`--deadline 10800`** for the team route sets `CASE_RUN_TIME_LIMIT_S=10800` (watchdog `launch()`; for headless routes it would set `CASE_RUN_DEADLINE_S`). **Without `--deadline` the default is 9000 s** (`blind_case_team.sh`, `team_driver.py`): D-06 requires passing it explicitly. Verify per run in the launch record: `ailsa run budget` on a finished run (source `record`, limit 10800) or `time_budget.limit_s` in `mechanics.json`. [VERIFIED: code + 109-PROOF-RUN used the same check for 2700 s.] No other change is needed.
- `--seven-day-max 50` sets the ceiling (default 30). Behaviour [VERIFIED: gate(), main loop]: the watchdog **holds** (logs `holding: 7-day window at N %`) and re-polls every `--poll` seconds (default 300); it resumes by itself when the reading falls below the ceiling (window turnover). It never stops by itself for quota. A running chunk is left alone until the 7-day figure is `ceiling + 5` points (here 55 %), then it SIGTERMs the series' batch (150 s grace) and the in-flight run becomes `aborted`.
- **Use `--chunk 1`** (Phase 109 proof run used chunk 1): at chunk 4 an abort could kill the case in flight and the three after it never start; at chunk 1 a quota decision is taken before every case and at most one run is exposed to the abort margin. An aborted case "cannot simply be run again in the same results folder" (record makes the blind check refuse); it goes into a fresh folder.
- `--poll`: with chunk 1 the launcher starts the next case within one poll after the previous driver exits; Phase 109 reported "within one watchdog poll". A shorter `--poll 120` loses less time between cases than the 300 s default (25 cases x up to 5 min = up to 2 h otherwise). Cheap (one ssh per poll).
- **Resume after interruption:** re-running the identical command skips every case with `meta.json`, a terminal `driver.json`/`postcheck.json`, or `analysis/final_results.md` (`pending_cases`; logged as `SKIPPING` / `ended without a settled result ... not relaunched, the gate judges it`). Cases stopped by a signal are listed as `aborted` and not relaunched. With `--cases` the watchdog exits 0 with "every requested case already has a result ... nothing to do" when finished.
- **Early-failure halt:** two launched cases in a row that end before their run starts (`no_start`/`error`) raise `Halt`; the main loop only logs `HALT: ...` and keeps polling, so a halted watchdog still looks alive. Waiters must treat a persistent `HALT:` line as a stop condition to inspect (transient halts also occur: `ssh failed`, stale snapshot).
- **Parity preflight** runs once per watchdog start before the first launch (`ailsa parity check` against Sheldon; halts on FAIL fields, saved JSON under `~/.local/state/ailsa-bench/parity/`). A restart re-runs it (fine). `--parity-waive` only with an explicit, reported reason; Phase 109 rounds ran clean except known warnings (one empty table per reference DB, dirty local tree).
- Pinned binary `~/opt/claude-2.1.332/claude` on Sheldon exists [VERIFIED: ls on Sheldon]; model pinned `claude-opus-5-5` in the watchdog's `REMOTE_ENV`; `LUCY_DATABASE`/`LUCY_FRAGMENTS_DATABASE` set there and exist.
- Case names are passed on the ssh command line and appear in Sheldon's chunk log and process list. They are labels (`CASE<number>`), Sheldon already holds all 260; acceptable. They must not be echoed into tracked files or plan text: plans read them from the private file (`$(cat ...)`) and never print them.
- Order: shuffle with a recorded seed in a private helper (Python `random.Random(seed).shuffle`), write the order to the private folder. Pass 2 may reuse or reshuffle; record both. The sample's own `cases.txt` is stratum-ordered (shuffling avoids all large cases bunching in one quota stretch).
- Per-run results in `<results>/<CASE>/`: `meta.json` (model, claude_version, launcher reason), `driver.json` (terminal marker, `end_reason`, nudges), `mechanics.json`/`mechanics.md`, `launch` info, `ailsa-runs/<run>/` (events, manifest, transcripts), `analysis/final_results.md` and `CASE-PROGRESS.md` only when a candidate was declared. A run that stops without declaring a result leaves no `final_results.md` (grades as `NO_RESULT`, counted as a miss per D-02).

## Datasets and the sample (item 2)

- Private sample: `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/` holds `cases.txt` (one case folder name per line, 25 lines, no header), `sample.tsv` (columns: `case, formula, heavy_atoms, stratum, old_verdict_kind, old_verdict, old_rank, old_arm`; `stratum` values `le20`, `21-25`, `26-30`, `ge31`), `seed.txt`, `draw.log`, plus the 3 spike datasets (`spike*`), which are not part of the 25. Old outcome in the sample: 12 rank 1, 1 rank 2, 12 not in top 10 (kinds: 12 solved, 13 unsolved). Strata counts: 4 / 6 / 7 / 8. [VERIFIED: read of column names and aggregate counts only]
- Datasets live in `/mnt/raid_drive/chris/case-data/` on Sheldon, the same folder the old benchmark and the watchdog (`REMOTE_DATA`) use: all 25 present, none leaky (no `analysis/final_results.md` inside a dataset folder; the watchdog also checks this and would label such a case `leaky`). They are the same blind-form data the old benchmark read; Phase 109's own test set uses the same folder. No transfer step is needed. The planner should still include a pre-flight count check (present 25 / leaky 0) printing only numbers.
- No sample dataset is on the list of 14 non-blind datasets (CONTEXT, checked 2026-12-09).
- Smoke run dataset: one small dataset **outside** the sample from `~/Dropbox/develop/data/nmrdata/phase109-testset/` (`smoke.txt`, `cases.txt`, `labels.tsv`; smoke runs there took 13-14 minutes). Run it with `--cases <that case> --limit 1 --results-dir <fresh smoke folder> --deadline 10800 --seven-day-max 50` and judge it with the same gate. It also proves the 10800 s limit reaches the record.

## Grading on vitus (item 3)

[VERIFIED: tests/case-benchmark/grade_blind.py, scripts/build_benchmark_table.py, file headers of the private grading set]

- Grader rules (already implemented, no change): only reported structures with the answer's molecular formula count (formula from the truth table `mf` or the SMILES, else the run's `meta.json` `mf`); a structure is the answer when the first InChIKey block matches or its RDKit canonical tautomer matches; the candidate list is capped at 25; verdicts `SOLVED_TOP1`, `CORRECT_RANK_n`, `WRONG`, `NO_RESULT`, `UNGRADED(no-truth)`; the corrections file `truth_corrections.tsv` next to `truth.tsv` (or `$CASE_GROUNDTRUTH_CORRECTIONS`) is applied automatically and the grader prints "applied N answer-key correction(s)" on stderr - the planner should require that line to appear.
- Truth: `~/Dropbox/develop/data/nmrdata/benchmark-grading-2026-10-01/truth.tsv` (columns `case, smiles, mf, inchikey, name, verdict`) and `truth_corrections.tsv` (`case, smiles, mf, inchikey, name, reason`). Old scorecards: `<arm dir>/scorecard-final-2026-12-02.tsv` (columns `case, verdict, matched_rank, true_name, true_ik, top_ik`). Scorecards contain names and keys: never copy any row into a tracked file.
- What comes back to vitus (answer-free): per case `meta.json`, `driver.json`, `analysis/final_results.md`, `mechanics.json`, `mechanics.md`, plus the tree-level gate report and `table.*` produced on Sheldon. Do **not** pull whole trees: round 2 of Phase 109 (8 runs) was 5.5 GB / 1964 files; a pass of 25 would be about 15 GB, mostly transcripts. Pull with `rsync` include/exclude patterns (an include list of those files, exclude the rest) into a private folder, e.g. `~/Dropbox/develop/data/nmrdata/phase110-comparison/pass1/` (Dropbox sync of large trees is undesirable: keep only the small subset there). Note the memory rule "nothing temporary in the Dropbox root": use that named subfolder.
- Command (vitus, short): `CASE_GROUNDTRUTH=<truth.tsv> ~/.venvs/ailsa-pinned/bin/python tests/case-benchmark/grade_blind.py --results <private pass folder> --out <private pass folder>/scorecard-pass1.tsv`. It globs `CASE*` folders that have `meta.json`; a case that never started has no folder (count it as a miss and name it as infra or not from `driver.json`).
- Per-pass counts: rank 1 = rows with `matched_rank == 1`, top 10 = `matched_rank` in 1..10, no result = `NO_RESULT`. Denominator for the bar is **25 per pass, with no-result as a miss**. Also report the share among runs with a result (the old benchmark also reported "of reported", e.g. 77.9 % of 231), because that is the figure the old 70.3 % is partly quoted on.
- Old results per dataset: use `sample.tsv` columns `old_verdict`/`old_rank` (identical to the final scorecards; 12 rank 1, 13 top 10). Join on `case`. Old `NO_RESULT` also counts as a miss.
- Private statistics script (new, small, in the private folder, not in the repo, or in `scripts/` only if free of names): inputs = the two pass scorecards + `sample.tsv`; outputs = the tables below. The existing `stats.py` of the grading set is a model for style (reads CSV, prints counts).
- Strata: group by `sample.tsv` `stratum`. Rank-1 counts per stratum per pass and mean, old beside them. Cells are small (4/6/7/8): report counts, no percentages with intervals, and say that strata are descriptive.

## Mechanics report (item 4)

[VERIFIED: src/ailsa/cli/run.py `mechanics_cmd`, src/ailsa/record/mechanics.py]

- One call per pass on Sheldon, after the pass: `ailsa run mechanics --results <pass folder> --cases-file <the 25, one per line> --gate --flow --expect-model claude-opus-5-5 --out <report folder outside the run folders>`. The cases file makes a missing run folder a gate failure instead of a silent gap. The call exits 1 if any run fails the gate - expected (D-02 says mechanics are reported, not a hurdle); the plan must not treat exit 1 as an error of the phase, and must record it as such. Gate caps stay at the strict defaults (no nudge, no resume), as in Phase 109.
- `table.md`/`table.json` columns: `case, state, outcome, runtime_s, tokens_in/out/cache_read, attempts, nudges, specialists, direct_messages, unusable_tools, permission_waits, review_loop, copies, unrecorded_results, gate_refusals, identity_unavailable, claude_code, models`.
- Not in the table but in each `mechanics.json`: `time_budget.{limit_s, settled_by, settled_s, margin_s, closed_s}` (time-budget outcome), `termination_reason`, `gates.solver_starts`, `gates.solver_passes`, `gates.identity_unavailable`, `runtime.seconds`, `closed_by`, `outcome`, per-criterion `gate` block. The aggregate mechanics table for the report needs a small private script reading the 25 JSONs per pass (rows: runtime, output tokens, solver starts/passes, gate pass/fail per criterion, time-budget outcome, identity-review-unavailable). In the public section only aggregates (median/max runtime, number of runs ending by declaration vs time limit, gate passes out of 25) may appear.
- Labels: in the report use a per-pass label (`a01`..`a25` mapped privately) rather than case numbers.
- Time-budget behaviour at 10 800 s: reserve 1260 s, closing 720 s (constants confirmed in 109-34): the coordinator works normally until minute 159, closes out from minute 168; the proof run showed a declaration before the limit at a 45-minute limit. A run with outcome `inconclusive` is a miss.

## Pre-pass checks (item 5)

1. **Code on Sheldon = measured code.** Local HEAD is `869e8b94`; Sheldon `lucy-ng` checkout HEAD `1ddc0660`. `git diff --stat 1ddc0660 HEAD -- src scripts tests pyproject.toml` is empty (13 documentation-only commits). Phase 109 proof run saw parity clean with later documentation-only local commits. Recommendation: do **not** bundle just for docs; record both hashes and the skill version (0.3.2) and the output of `tests/skill_files.sha256` check in the report. If any commit touching those paths appears before the start (check again at plan time), use the established procedure: `git bundle create <file> <old>..HEAD`, copy to Sheldon, `git fetch <bundle>` + `git merge --ff-only FETCH_HEAD` in **both** Sheldon checkouts (the case-run checkout and the second one 109-34 mentions), then re-link the skill and run `ailsa check --require-accurate`. Never push to Sheldon.
2. **Parity:** the watchdog runs it automatically; additionally run once stand-alone before the smoke run (`ailsa parity check --remote sheldon --remote-ailsa <abs path> --remote-database <...> --remote-fragments <...> --remote-claude-bin <...>`; options as in docs/BENCHMARK.md "Parity check"). Expect exit 0 with only the known warnings. Fields to check by name: accurate shiftpred tier, DB v6 fingerprint, fragment DB present, Claude Code 2.1.332, LSD 3.5.3.
3. **Full suite on Sheldon (optional here):** nothing changes, so a repeat of 109-34's full suite adds no information; a short re-check of the touched-skill tests (`tests/test_skill_frontier.py tests/test_skill_files_unchanged.py` on one command line, none from `tests/record/`) is enough. If the planner wants the full suite, it is niced on Sheldon (about 3570 passed, known failure `test_console_script_entry_points_registered`, mypy 121 / ruff 267 baselines). Do not run it on vitus.
4. **Smoke run** outside the sample (see item 2), gate `--gate --flow --expect-model claude-opus-5-5` must give exit 0 and the record must show limit 10800. A failing smoke run is an infrastructure/skill finding, not something to fix by changing the skill (D-09): report, stop, ask.
5. **Host state:** `uptime`/`nvidia-smi` on Sheldon (load was about 29 of 80 on 2026-12-10; other users present), free disk (14 TB free on the RAID), no stale processes of the previous series, `~/.claude/usage-snapshot.json` age and `claude-hud` write path set (present on vitus: `externalUsageWritePath` is configured; snapshot had 7-day 33 %, 5-hour `null`; the gate handles a missing 5-hour figure).

## Cost and duration (item 6)

Basis [CITED: 109-TEST-ROUND-2.md, 109-PROOF-RUN.md]: small and spike datasets 11-18 min per run (13-15 min in round 2); large datasets 44-72 min when they converge, 240 min (the limit) for two that never settled before the time budget existed; output tokens 67-91k (small) and 214-494k (large); quota: 8 runs moved the 7-day figure 11 % -> 23 % (about 1.5 points per run average, dominated by the two 4-hour runs); the 28-minute proof run moved 24 -> 26 %.

Projection for one pass of 25 (4 `le20`, 6 `21-25`, 7 `26-30`, 8 `ge31`; the CONTEXT counts 15 with >= 26 heavy atoms):
- 10 runs up to 25 heavy atoms: about 15 min each = about 2.5 h.
- 15 runs with >= 26 heavy atoms: 45-170 min each. Median guess 60-90 min, tail to the closing stage (limit 10 800 s; closing begins at 168 min). Sum about 11-30 h. Sample selection puts 13 old-unsolved datasets in, so more of them will be slow.
- **One pass: about 14-33 h of Sheldon time (planning value 24 h), plus up to about 1 h of poll gaps; quota about 25-45 % of a 7-day window** (CONTEXT: 35-40 %). With the ceiling at 50 %, the abort margin 55 %, and the owner's own use in the same window (33 % on 2026-12-10), a pass started inside a nearly half-used window pauses repeatedly. **Recommendation: start pass 1 after the reset on 2026-12-15 03:00 UTC** (04:00 local time) and expect pass 2 to begin in the following window (about 2026-12-22 03:00 UTC), unless the quota reading is low enough at that time. The planner should make "start of each pass" conditional on the actual reading, not on a fixed date, and keep the report's cost section in quota points and wall hours.
- Pre-pass work (smoke, parity, shuffle, report scaffolding) can use the days before 15 December: it is cheap (one 15-minute run, about 2 %).

## Statistics for the report (item 7)

Definitions (labels only): `H1, H2` = rank-1 hits of pass 1 and 2 (out of 25); `T1, T2` top 10; `O` = old rank-1 count (12) and `OT` old top-10 (13).

- **Bar (D-01):** `H1 + H2 >= 20`. Report `H1`, `H2`, mean `(H1+H2)/2`, and a Wilson 95 % interval for `(H1+H2)/50` (exact, binomial, using the 50 runs as the unit; state that runs on the same dataset are not independent, so the interval is optimistic). Report top 10 and the per-stratum counts alongside; no bar.
- **How lenient the bar is** [VERIFIED: computed 2026-12-10, binomial n = 50]: probability of >= 20 hits if the true per-run rate is 0.48 (equal to the old 12/25): 0.90; 0.44: 0.76; 0.40 (10/25, the bar's edge): 0.55; 0.36: 0.33; 0.32 (8/25): 0.15. The report should say that passing the bar means "no evidence of being worse by more than about 2 datasets", not "equal or better".
- **Run-to-run variation (pairs):** per dataset class `both` / `one` / `neither` for rank 1 (counts add to 25); agreement rate `(both + neither) / 25`; the benchmark's earlier repeat agreed on 11 of 15 (docs/SKILLS.md) for orientation. Also the same for top 10, and mean absolute difference of the two pass counts is just `|H1-H2|`. Optionally Cohen's kappa; with 25 pairs it is descriptive only.
- **Paired comparison with the old results:** for each pass separately, a 2x2 (old hit/miss x new hit/miss) with the two discordant counts `b` (old hit, new miss) and `c` (old miss, new hit); exact two-sided sign test (McNemar exact) = `min(1, 2 * sum_{i<=min(b,c)} C(b+c, i) / 2^(b+c))` (e.g. b=2, c=6 -> p = 0.289; b=3, c=3 -> p = 1; computed with `math.comb`). For the mean: per dataset the new score is 0, 0.5 or 1 (hits in two passes / 2); count datasets as `lost` (old hit, new score < 0.5), `gained` (old miss, new score > 0.5) and `unclear` (new score exactly 0.5), and list the counts both directions as the CONTEXT demands; the lost set feeds D-08. Use the same table style as docs/BENCHMARK.md ("0 / 6, p 0.031").
- **Honest caveats to write into the report** (the planner should include them as required sentences): (a) the old result is a single run per dataset, so its own noise is not known; (b) the sample was drawn stratified with 13 of 25 chosen from datasets the old run did **not** solve, so old 12/25 is not the benchmark-wide rate (70.3 %) and regression toward the mean works in both directions (the old solved ones tend to lose, the old unsolved ones tend to gain); (c) model confound (Opus 5 vs 5.5), skill confound (hub-and-spoke headless vs team route, new rules), Claude Code version difference (2.1.205 vs 2.1.332), reference database and ranking changed (shiftpred, DB v6) - a difference is not the skill's alone; (d) 3-hour cap equal, but the new skill has a time budget that ends runs earlier by declaration, so "inconclusive" outcomes are new in kind; (e) n = 25 per pass, differences of 2-3 datasets are noise.
- **Infrastructure re-runs (D-02):** counted once in a separate column ("re-run, infrastructure"), original failure named with its cause; the re-run's result replaces the failed run in the pass; chemistry failures are never re-run. Decide "infrastructure" only from `driver.json`/`meta.json` end reasons and the host (`no_start`, `error`, `aborted` by quota, host outage), never from the graded verdict - decision rule written down before grading.

## Docs target (item 8)

- File: `docs/BENCHMARK.md`. New `###` section placed in `## Results`, after "### Reference database version 6 (COCONUT 2.0 structures): DB-dependent measurements" and before the closing `---` / "## The datasets". Suggested title: "The reworked skill on the evaluation sample". The "Evaluation sample (from Phase 107)" section (line 185) says old results are orientation only: the new section links to it. Note the opening of `## Results` says "All figures in this section were measured in the restricted configuration" - the new section must state that it is **not** the restricted configuration (full system, team route, 3-hour cap, Opus 5.5, Claude Code 2.1.332) so the sentence is either qualified or the section says so explicitly.
- Content allowed: aggregates only: pass rank 1/top 10, mean, interval, per-stratum counts, agreement counts (both/one/neither), discordant counts and p-values, mechanics aggregates (median/max minutes, outcomes by declaration vs time limit, gate passes), cost (quota points, wall hours), confound note, conditions (skill 0.3.2, `claude-opus-5-5`, Claude Code 2.1.332, limit 10 800 s, ceiling 50 %). Counts per stratum are fine (strata are public).
- Content forbidden in any tracked file: the 25 case names or numbers, any per-dataset result (including "dataset X lost"), compound identities or names, shift-prediction vendor names, relay address/port/user names, private folder contents. The loss analysis (D-08) stays in the private folder; the tracked phase report `110-COMPARISON.md` uses labels `a01..a25` only. The `.planning/` tree is tracked in the public repo, so the same rules apply to PLAN/SUMMARY/REPORT files. A grep guard (names from `cases.txt` not present in `git diff` / tracked files) must run before the final commit; see Validation Architecture.
- `python scripts/coconut_credit.py check --group docs` **does** cover `docs/BENCHMARK.md` (listed in `scripts/coconut_credit.py`). It must exit 0 after the edit: do not remove or reword the credit sentence and version-history sentence in BENCHMARK.md; the new section does not need to repeat them.
- Paper-lane note: a file `~/Dropbox/develop/ailsa-paper/.planning/answers-from-lucy-ng-<date>-comparison-run.md` (existing files there follow the pattern `answers-from-lucy-ng-YYYY-MM-DD-<topic>.md`), aggregates only plus the pointer to the private folder, last line `END`. Check the newest existing note for the exact ending convention before writing.
- The roadmap/requirements rewording (D-03/D-05): edit `.planning/ROADMAP.md` Phase 110 goal and success criteria (and the Phase 110 line of the phase list: "ablations per open decision 2"), and add the "not chosen in Phase 110" note to MEAS-02 in `.planning/REQUIREMENTS.md` without ticking either box. Ticking MEAS-01 is done by the orchestrator/owner after verification, not by an executor subagent.

## Long waits in execution (item 9)

Facts from Phase 109 [CITED: 109-TEST-ROUND-2.md, 109-34/35 summaries, private test-set folder listing]: rounds ran through the watchdog in a herdr pane with the watchdog's output tee'd to a log (`round2-watchdog.log` etc.); each round was started, verified once, and the report was written after the watchdog exited by itself; results were backed up to Ponder with file counts and bytes compared; the Phase 109 agent worked in-session (no multi-day waits: rounds took hours).

Mechanism for waiting without local polling work:
- The only long-lived local process is the watchdog in its own herdr pane (allowed: it does not compute; it makes one ssh call per poll). Its output is tee'd to a private log.
- The waiter is a **background shell command** that ends when the watchdog has finished: `until grep -qE "benchmark complete|nothing to do" <log>; do sleep 300; done` (re-invokes the lane when it exits) or the equivalent with `Monitor`. Cap each wait (for example 8 h per loop) and then re-evaluate: print the last log lines, count cases done on Sheldon with one cheap ssh (`ls <results>/*/meta.json | wc -l`), check for `HALT:` lines, then re-arm. Nothing in this loop computes.
- Stop conditions to wire in besides success: a `HALT:` line that repeats on two consecutive checks; no new case finished for more than 4 h while the log says `chunk still running` (a hung run, the driver itself has stall rules but the watchdog does not); the watchdog process no longer exists (vitus rebooted -> restart with the identical command, it resumes).
- **Quota-snapshot risk (important):** the watchdog's quota figure comes from `~/.claude/usage-snapshot.json`, which is rewritten only while an interactive Claude Code session on vitus renders its statusline. When the snapshot is older than 15 minutes the watchdog extrapolates `+2 points/hour` from the last real reading, and after 12 hours without a fresh reading it stops launching ("waiting for a real reading"). At 33 % real and +2/h the estimate reaches the 50 % ceiling after about 8.5 h even if the real figure is lower, so the pass would pause overnight when nobody is typing. Consequence for plans: the wait loop must wake **at least every 2-4 hours** and produce lane activity (a turn in the interactive lane) so the snapshot refreshes, and each wake-up should print `updated_at` and the 7-day figure. If the lane runs as a non-interactive subagent there may be no statusline render at all; the plan should say that the pass plans are executed in the main interactive lane (inline), not delegated to a background subagent. Do not change the watchdog to avoid this (it is infrastructure, a fix would be allowed but must be reported and is not needed).
- The second pass may sit in a hold for days ("holding: 7-day window at N %" with the reset time). That is the designed behaviour; the wait loop's cap and status line are enough.

**Recommended plan structure (sequential waves, one executor at a time, no checkpoint inside a pass; the owner is needed only at the very end):**
1. **110-01 Wording and scaffolding** (docs only): reword roadmap Phase 110 per D-03; MEAS-02 note; create private working folder `~/Dropbox/develop/data/nmrdata/phase110-comparison/` with shuffled order files (seed recorded), pass folders, label map; pre-flight counts (25 present / 0 leaky), record HEADs, skill hash, parity stand-alone, smoke run + gate (exit 0 required; if not, stop and report).
2. **110-02 Pass 1 run:** start watchdog (own herdr pane), verify first case started and the 10 800 s limit in the first launch record, wait loop (capped waits, snapshot refresh), end when "benchmark complete"; then orphan check on Sheldon, close pane, mechanics `--gate --flow` over the tree on Sheldon, backup to Ponder (counts and bytes equal), pull the answer-free subset to vitus. Infrastructure failures re-run once in a fresh folder, same plan, decided from end reasons.
3. **110-03 Grade pass 1** (vitus, short commands): scorecard, per-pass counts into the private table. Informational only: no skill or runner change follows from it (D-09). (Could be folded into 110-02's tail; a separate plan keeps the long run and the answer-key work apart.)
4. **110-04 Pass 2 run** (identical to 110-02, new results folder, new shuffle or the same order, recorded).
5. **110-05 Grade pass 2 + statistics:** pair tables, bar, variation, discordant counts, strata, mechanics aggregates (private script), private per-dataset table next to the sample.
6. **110-06 Report and loss analysis:** `110-COMPARISON.md` (labels only). If the bar is missed (or regardless: the loss list is cheap), the analysis of every lost dataset and every no-result dataset against `109-RULES.md` (removed rules first) goes into the private folder, with only aggregate reasons in the tracked report.
7. **110-07 Publication preparation:** `docs/BENCHMARK.md` section, paper-lane note, `coconut_credit.py check --group docs`, name-leak grep, skill-hash test, commit (no push).
8. **Final wave (owner):** one yes for the push of the public repo. This is the only owner action; it comes last.

## Architecture Patterns

### System Architecture (data flow of one pass)

```
vitus (herdr pane)                         Sheldon                                   Ponder
 usage-snapshot.json --+                   case-data/<25 blind datasets>
                       v                         |
 uat_watchdog.py --ssh--> parity preflight       v
   gate(7d<50%,5h<70%) --launch(chunk 1)--> team_driver.py -> tmux -> blind_case_team.sh
   poll every 120 s <---- pending_cases()          -> claude 2.1.332 (Opus 5.5) team of 4-5 agents
   abort at >=55 %  ----> SIGTERM (150 s)          -> ailsa tools, LSD, DB v6, fragment DB
                                                  -> <results>/<CASE>/{meta,driver,mechanics}.json,
                                                     ailsa-runs/<run>/, analysis/final_results.md
 after pass:                                           |
  ailsa run mechanics --results ... --gate --flow -----+ (on Sheldon) -> reports/table.*
  rsync answer-free subset  <---------------------------+          rsync full tree --------> backup
 grade_blind.py (truth on vitus only) -> scorecard-passN.tsv
 stats script (+ sample.tsv old columns) -> private per-dataset table, public aggregates
```

### Anti-Patterns to Avoid
- **Re-running a chemistry failure** or an inconclusive/no-result run "because it looks like a fluke" (D-02): never.
- **Reusing a results folder** for an aborted case or for pass 2: always a fresh folder (blind check refuses; model/series mixing refused).
- **Changing skill, tool or runner defaults between passes** because of what pass 1 shows (D-09). A runner defect (for example a driver crash) may be fixed, committed, bundled and reported; the report names it.
- **Using `build_benchmark_table.py --out docs/BENCHMARK.md`** or `--fragment` for the sample: it would publish per-dataset rows.
- **Pulling whole result trees to vitus** (15 GB per pass, Dropbox sync): pull the subset.
- **Putting case names into a plan, summary, log excerpt or commit message.** Plans refer to "the private ordered list".
- Starting the watchdog from a Claude subagent that has no interactive statusline (stale snapshot, see above).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Quota pacing and resume | own scheduler/cron | `uat_watchdog.py` | handles stale snapshots, window turnover, abort margin, pending/skip logic |
| Per-run success of mechanics | ad-hoc log reading | `ailsa run mechanics --gate --flow` | 18 criteria already defined and replayed in 109-34 |
| Grading rules | own InChIKey/tautomer matching | `grade_blind.py` | formula filter, tautomers, corrections already identical to the final benchmark |
| Exact tests | scipy dependency | `math.comb` | the exact sign test and binomial tail are a few lines; Wilson interval is a formula |
| Host parity | manual comparison | `ailsa parity check` | fingerprint of code, skill, LSD, DB, versions |

## Common Pitfalls

1. **Forgetting `--deadline 10800`.** Default is 9000 s; the report would then not match D-06. Verify in the first run's record (`time_budget.limit_s == 10800`).
2. **Watchdog "alive but halted".** `Halt` inside the loop only logs; early-failure halt, parity FAIL at start (exits? at start it raises Halt in the loop and keeps polling), stale snapshot all look like silence. Wake-ups must read the log tail.
3. **Snapshot staleness over long unattended stretches** (see item 9). Warning sign: log lines `estimated 7d N % (last measured ...)` and then `holding`.
4. **Quota exhaustion by the owner's own use** pauses a pass for days; plan for it, do not raise the ceiling beyond 50 without the owner (the loan history in the watchdog source shows why).
5. **Aborted case in the same folder.** Needs a fresh folder; the report must label the replaced run.
6. **Runs that pass the gate but are inconclusive** (round 2 t8-style): the gate does not judge content; the grade is what counts, and the report keeps gate and grade columns separate.
7. **Gate exit 1 read as phase failure.** It means at least one run failed a mechanics criterion; it is reported, not a hurdle.
8. **Name leakage into tracked text** via copy-pasted logs (watchdog logs contain case names, ssh command lines show them). Logs stay in the private folder; excerpts are relabelled.
9. **Dropbox sync of the private pass folders**: keep them small (subset only) and do not delete anything (no-delete rule; Dropbox may restore deleted files).
10. **Leftovers on Sheldon** after a pass: tmux sessions per case (19 empty socket files remained after round 2 per the no-delete rule; acceptable), orphaned `claude`/solver/`lsd wait`/pool workers: check with `pgrep` before and after each pass.
11. **Phase 111 dependency:** host paths (Sheldon checkout, data folder, results folders, DB) must not move while runs read them; no rename work in this phase.
12. **Time-budget interplay:** with a 10 800 s limit the coordinator's reserve starts at minute 159; runs that were fast in Phase 109 are unaffected, but large datasets may end "inconclusive" by declaration near minute 160-168 rather than at the hard limit - that is expected behaviour, count as miss.

## Code Examples

Short, one-thing-per-call forms for plans (paths abbreviated; real values live in the private folder):

```bash
# 1. numbers only: are all 25 present and not leaky?   (ssh sheldon, loop over the private list)
# 2. whole-tree mechanics on Sheldon after a pass
ailsa run mechanics --results <pass folder> --cases-file <25 names, one per line> \
    --gate --flow --expect-model claude-opus-5-5 --out <report folder>
# 3. answer-free subset to vitus (rsync with an include list)
rsync -a --include='*/' --include='*/meta.json' --include='*/driver.json' \
    --include='*/mechanics.json' --include='*/mechanics.md' --include='*/analysis/final_results.md' \
    --exclude='*' sheldon:<pass folder>/ <private pass folder>/
# 4. grade on vitus
CASE_GROUNDTRUTH=<truth.tsv> ~/.venvs/ailsa-pinned/bin/python tests/case-benchmark/grade_blind.py \
    --results <private pass folder> --out <private pass folder>/scorecard.tsv
# 5. exact sign test (standard library only)
python3 -c "from math import comb; b,c=2,6; n=b+c; print(min(1,2*sum(comb(n,i) for i in range(min(b,c)+1))/2**n))"
```

## State of the Art

| Old | Current | When | Impact |
|-----|---------|------|--------|
| Headless hub-and-spoke, Claude Code 2.1.205, Opus 5, 3 h cap via `claude -p` calls | Interactive team route, Claude Code 2.1.332, Opus 5.5, time budget in the skill (reserve/closing), 3 h cap | Phases 106-109 | outcomes and mechanics differ in kind; confound statement required |
| Hand-judged runs | strict gate `--gate --flow` | Phase 107-109 | gate result per run is reported next to the grade |
| 4 h limit in test round 2 | 10 800 s | D-06 | time-budget stop at about 160-168 min |

## Runtime State Inventory
Not a rename/refactor phase; omitted. (Phase 111 later renames; this phase must leave host paths where they are.)

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Median large-dataset run lasts 60-90 min under the new skill; the projected pass of 14-33 h and 25-45 % quota | Cost | Passes take longer or burn more quota; more waiting only, no change of design |
| A2 | A non-interactive subagent does not refresh the usage snapshot, so pass plans should run in the main interactive lane | Item 9 | If the snapshot refreshes anyway, the 2-4 h wake-ups are merely harmless |
| A3 | The paper-lane note naming convention `answers-from-lucy-ng-<date>-<topic>.md` and the `END` ending are right | Docs target | Executor checks the newest note and copies its convention |
| A4 | The second Sheldon checkout mentioned in 109-34 still exists and also needs the fast-forward if code changes | Pre-pass | Only relevant if a code change appears before the start |
| A5 | `ailsa parity check` ignores documentation-only commits (inferred from the Phase 109 proof run) | Pre-pass | Parity could report a code-tree difference for docs commits; then bundle and fast-forward |
| A6 | Wilson interval and exact sign test are accepted as "simple and honest" by the owner (same style as existing BENCHMARK.md tables) | Statistics | Report format only |

## Open Questions (RESOLVED)

1. **Does the first interactive wake-up from the lane really refresh the snapshot?**
   - Known: the snapshot is written by claude-hud only while a statusline renders; it was fresh (08:10 local) while this session ran.
   - Unclear: behaviour of a lane that is idle between wake-ups.
   - Recommendation: in the pass plan's first wait, record `updated_at` before and after one wake-up and note it in the pass log; adapt the wake interval.
   - RESOLVED: handled in plans 110-03 and 110-04 (first wake records `updated_at`; stale-snapshot holds are treated as holds).
2. **Do both Sheldon checkouts matter for the team route?** 109-34 fast-forwarded two. The watchdog's `REMOTE_REPO` is `/mnt/raid_drive/chris/lucy-ng`. Recommendation: parity check passing is the criterion; no action unless it fails.
   - RESOLVED: handled in plan 110-02 (parity check is the criterion; both checkouts bundled only if code differs).
3. **Order of passes vs owner's quota use.** Recommendation: decide at start from the live 7-day reading (start when <= about 15 %); the plan should not fix dates.
   - RESOLVED: handled in plans 110-03 and 110-04 (start right after the smoke run; the watchdog holds at the 50 % ceiling and resumes when the window turns over; no fixed dates).

## Environment Availability

| Dependency | Required By | Available | Version / state | Fallback |
|------------|------------|-----------|-----------------|----------|
| Sheldon (ssh alias) | all runs | yes | up 5 d, load about 29 of 80 (2026-12-10) | wait; other hosts not set up for this |
| Sample datasets on Sheldon | passes | yes | 25 of 25 present, 0 leaky | - |
| Pinned Claude Code on Sheldon | runs | yes | `~/opt/claude-2.1.332/claude` | copy command in scripts/README.md |
| Reference DB v6 + fragment DB on Sheldon | runs | yes | `ailsa-derep.db`, `ailsa-fragments.db` in the DB folder | - |
| Disk on Sheldon RAID | results (about 15 GB per pass) | yes | 14 TB free | - |
| Quota snapshot on vitus | watchdog | yes | `updated_at` fresh, 7-day 33 %, reset 2026-12-15 03:00 UTC, 5-hour null | hold; owner types |
| herdr on vitus | watchdog pane | yes (used in Phase 109) | - | tmux not allowed for this by the lane rule |
| Ponder (second copy) | backup | yes in Phase 109 (not re-probed here) | - | Draco/Ara storage with the same count check |
| RDKit in `~/.venvs/ailsa-pinned` on vitus | grading | assumed (used in 2026-12-02 regrade) | - | install into that env |
| Private grading set on vitus | grading | yes | `truth.tsv`, `truth_corrections.tsv`, scorecards present | - |

Missing with no fallback: none found.

## Validation Architecture

Framework: this phase measures; it adds no feature code. Verification is by commands and checked artefacts, not by a new pytest suite. The existing guards stay green (they prove the skill is unchanged).

| Property | Value |
|----------|-------|
| Framework | pytest (existing) for the unchanged-skill guard; command checks for the measurement |
| Config | `.planning/config.json` `workflow.test_command` (skill/guard tests) |
| Quick run | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_files_unchanged.py tests/test_skill_frontier.py -q` |
| Full suite | not required here (nothing in `src/` changes); if a runner fix is made, run the touched tests (`tests/test_benchmark_scripts.py`) on one command line, never mixing `tests/` and `tests/record/` |

### Phase requirements to checks

| Req | Behaviour | Check | Command / artefact |
|-----|-----------|-------|--------------------|
| MEAS-01 | 50 runs happened under the stated conditions | per pass: 25 case folders with `meta.json`; all `model == claude-opus-5-5`, `claude_version == 2.1.332`; `time_budget.limit_s == 10800` in every run | `ailsa run mechanics --results ... --cases-file ... --gate --flow --expect-model claude-opus-5-5 --out ...` (exit code recorded, 0 not required) and a count of `meta.json` files = 25 |
| MEAS-01 | grades exist for 50 runs | two scorecards with 25 rows each, correction line printed | `grade_blind.py` stderr "applied N answer-key correction(s)", row count 25 per scorecard |
| MEAS-01 | bar evaluated | H1, H2, `H1+H2 >= 20` stated; paired and variation tables present | `110-COMPARISON.md` sections; private stats output file |
| MEAS-01 | variation stated | both/one/neither counts sum to 25, agreement rate | report table |
| MEAS-02 | not chosen | REQUIREMENTS.md note present, box unticked | `grep -n "MEAS-02" .planning/REQUIREMENTS.md` |
| D-03 | roadmap reworded | Phase 110 goal and criteria mention "not worse ... within run-to-run noise"; criterion 2 marked not chosen | `grep` in ROADMAP.md |
| D-09 | skill and tools unchanged | `git diff <start commit> HEAD -- src scripts tests pyproject.toml` shows only reported runner fixes (ideally empty); skill hash guard passes | quick pytest line above + the git diff |
| D-02 | infrastructure re-runs documented | each re-run listed with its end reason and the fresh folder | report table |
| D-10 | docs section public-safe | no case name from `cases.txt` appears in any tracked file; no vendor name; no relay/port/user | name-leak check: read names from the private `cases.txt` and `git grep -n -w -F -f` them against tracked files and the diff (must return nothing); `git grep -n -i` for the vendor name and relay terms; `python scripts/coconut_credit.py check --group docs` exit 0 |
| Hygiene | no leftovers, backup made | `pgrep` check on Sheldon (no `claude`, `lsd`, driver, `ailsa run` of the series); herdr panes of the lane closed; Ponder copy with equal file count and byte sum | counts recorded in the pass summary |
| Publication | push only with owner's yes | no `git push` in any plan before the final owner step | final wave checkpoint |

### Sampling Rate
- After each task that edits a tracked file: the name-leak grep and (docs) `coconut_credit.py check --group docs`.
- Per pass: the table above, rows 1-2 and Hygiene.
- Phase gate: both scorecards, statistics output, `110-COMPARISON.md`, docs section, paper note, leak checks, guard tests green.

### Wave 0 Gaps
- [ ] Private statistics script (pairs, sign test, Wilson, strata, mechanics aggregates) - new, standard library only; lives in the private folder (or in `scripts/` if it holds no names and is covered by a small unit test on synthetic data).
- [ ] Private ordered case lists (two passes) with the seed in the private folder.
- [ ] Name-leak check command prepared once (reads `cases.txt`, prints only a count).
- No new framework install.

## Security Domain

`security_enforcement` is not set to false, so the relevant controls are listed. This phase handles private data rather than application inputs.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|------------------|
| V2/V3/V4 Auth, session, access | no (no service) | - |
| V5 Input Validation | limited | the watchdog already validates paths, model id and glob (`_refuse_options`); do not pass unvalidated strings into ssh commands |
| V6 Cryptography | no | - |
| V8 Data Protection | yes | answer key only on vitus; nothing answer-bearing on Sheldon or in the repo; private folders for per-dataset results; public text aggregates only |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Answer leakage into the public repo (names, identities, per-dataset results) | Information disclosure | label-only reports, name-leak grep before every commit, push only with owner's yes |
| Answer key reaching Sheldon (e.g. by rsyncing a grading folder) | Information disclosure | rsync only from Sheldon to vitus with include lists; never the reverse for private folders |
| Runner executing with permission bypass | Elevation | existing design (prompt fence + absence of key); unchanged |
| Subagent pushing or deleting | Tampering | no push, no `rm`, `sed -i`, `git stash` in plan text; fresh folders instead of deletion |
| Stale/forged quota reading | - | watchdog's `implausible()` check exists; not modified |

## Sources

### Primary (HIGH confidence)
- `scripts/uat_watchdog.py` (gate, stale_gate, abort_overshoot, launch, pending_cases, main loop), `scripts/README.md`
- `tests/case-benchmark/README.md`, `team_driver.py` / `blind_case_team.sh` (limit defaults 9000 s), `grade_blind.py`
- `src/ailsa/cli/run.py` (`mechanics_cmd`), `src/ailsa/record/mechanics.py` (`sample_table`, `_time_budget`, gates)
- `.planning/phases/109-rework-the-case-workflow/109-TEST-ROUND-2.md`, `109-PROOF-RUN.md`, `109-34-SUMMARY.md`, `109-35-SUMMARY.md`
- `docs/BENCHMARK.md` (structure, parity section, evaluation-sample section), `docs/SKILLS.md` (noise rule)
- Direct probes on 2026-12-10: Sheldon dataset presence/leak count, pinned binary, DB files, git HEAD, load; vitus usage snapshot; private folder listings and file headers (column names and aggregate counts only)

### Secondary (MEDIUM)
- Binomial tail probabilities and exact sign-test values computed locally (standard library).

### Tertiary (LOW)
- Cost projection for large datasets (A1) is an extrapolation from 8 + 1 runs.

## Metadata

**Confidence breakdown:**
- Standard stack / runner chain: HIGH, read from code and used successfully in Phase 109.
- Architecture (pass flow, plan structure): MEDIUM-HIGH; the wait mechanism and snapshot refresh are the one untested piece.
- Pitfalls: HIGH for those taken from code and Phase 109 records; MEDIUM for quota interplay with the owner's own use.

**Research date:** 2026-12-10
**Valid until:** 2026-12-24 (the quota reset date and Sheldon load change; the code state is stable while D-09 holds)
