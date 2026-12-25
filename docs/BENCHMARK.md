# Benchmark: blind evaluation on 258 NMR datasets

AILSA is evaluated **blind**. The system is handed nothing but a directory of
Bruker spectra and a molecular formula; it never sees the compound's name, structure or
database entry, and dereplication is forbidden. Everything below is measured that way.

> **Status: complete (2026-09-29), regraded 2026-12-02.** Every runnable dataset has been
> run on the current model, and the 102 datasets of the earlier model's arm have been run
> on both. Figures here are regenerated from the run artefacts with the grader in this
> repository, not transcribed. The regrade applies the rank rule below (only structures
> with the answer's formula count, tautomers match) and two corrected answer keys; it
> moved six Opus-5 runs up and nothing else. Five further corrected answer keys followed
> on 2026-12-14 (seven in total); they moved two more Opus-5 runs up. Since 2026-12-21 the
> figures count against the structures deposited at nmrXiv at the time of the benchmark, as the
> paper and its preprint ([doi:10.26434/chemrxiv.15014849/v1](https://doi.org/10.26434/chemrxiv.15014849/v1)) do; the figures with the seven corrected keys follow as an addendum.

---

## What counts as success

Two thresholds are reported, because they answer different questions.

**Rank 1** — the correct constitution is the top-ranked candidate. This is the strict
reading: the system got it right without a human choosing among alternatives.

**Top 10** — the correct constitution is somewhere in the first ten candidates. This is
the *useful* reading, and it is the more honest one for how CASE output is actually
consumed: a shortlist of ten is exactly the size that DP4/GIAO chemical-shift
calculations are run on to pick the winner. A result that puts the truth in the top ten
is one a spectroscopist can finish.

In practice the two are close to each other but far from a third number — "found
anywhere in the solution set". Across every arm, when the true structure appears at all,
it is almost always already within the top ten. The ranking is not the bottleneck; the
generation is.

**Matching is on the first InChIKey block** — constitution only — **or on the canonical
tautomer** (RDKit), so a keto/enol drawing of the answer counts as the answer.
Stereochemistry is **not** tested: a candidate without E/Z or R/S assignment counts as
correct if the skeleton and connectivity match. Read every figure below with that in mind.

**The rank counts only structures with the answer's molecular formula.** The grader reads
every structure in a run's final report, in order. Reports also name structures with
another formula — the free cation next to the salt it belongs to, or alternative scaffolds
the analyst weighed and set aside — and counting those pushed the answer down. Since
2026-12-02 the rank is the answer's position among the reported structures that have its
formula (`answer_rank` in `tests/case-benchmark/grade_blind.py`). This moved four Opus-5
runs: one from rank 2 to rank 1 (a salt whose free cation was listed first), and three
within the top ten (3 → 2, 3 → 2, 8 → 2).

**Two answer keys were wrong and have been corrected** (2026-12-02; the grader applies a
private corrections file next to the answer key, the reports are unchanged). For CASE180
the structure deposited at nmrXiv contradicts the depositors' own compound name and the
edited HSQC; the structure both point to is the run's first candidate. For CASE77 nmrXiv
corrected the record after the benchmark — the run had been handed the record's former
formula, replaced it, and put the corrected answer, drawn as its enol tautomer, at rank 1.
Both now count at rank 1. Opus 4.8 and the repeat sample are unchanged by the regrade.

**Five more answer keys were corrected on 2026-12-14** (seven in total), after a check of the keys against
the raw spectra by a co-author of the paper. In each case the structure deposited at nmrXiv contradicts the
dataset's own spectra, and the key was replaced by the structure that the spectra support: CASE259 and
CASE68 (the deposited structure contradicts the DEPT-90 and 1H spectra), and CASE202, CASE214 and CASE61
(the deposited record contradicts the 13C carbonyl and carbon census). The reports are unchanged. Of the
five, two runs now count at rank 1; the other three stay as they were. Opus 4.8 and the
repeat sample are unchanged. The figures on this page count against the structures deposited at
nmrXiv at the time of the benchmark, as the paper and its preprint do: 178 / 256 at rank 1 and
189 / 256 in the top 10 for Opus 5. With the seven corrections they are 182 / 256 and 193 / 256
(CASE68, CASE77, CASE180 and CASE259 move to rank 1). The public explorer reports both the same way.

---

## How a benchmark run executes

**Execution.** Each dataset is run unattended (`claude -p`) through the case command on its
sanitised data directory, with a three-hour wall-clock limit. Claude Code forms no agent team
in this mode, so the coordinator ran the specialists one at a time — NMR chemist, LSD engineer,
devil's advocate, solution analyst, with the diagnostic specialist only on escalation — checked
what each one returned, and wrote the progress log itself; the devil's advocate still validated
every LSD file before the solver ran. Evidence: 173 headless benchmark run folders show no team
creation, a median of six specialist spawns per run, and seven specialist-to-specialist messages
in total. The term "hub-and-spoke" is used here, and only here, as the name for this execution
pattern.

**Detection.** The reference database on the compute host had an outdated schema without the
current statistics tables, so the statistical detection commands returned no usable data in the
September runs; prediction, ranking and identity derivation worked normally.

Every figure below was therefore measured in a restricted configuration: without the agent team
and without statistical detection. The designed system — a coordinator with specialists that
coordinate with each other — is described in [The CASE agent layer](ARCHITECTURE.md#the-case-agent-layer).

---

## Benchmark environment and skill states

The benchmark ran the CASE skill in two states. The paper skill is checked out as described in
[SKILLS.md](SKILLS.md).

| Tag | Commit | Runs | Difference |
|---|---|---|---|
| `paper-skill-v1` | `f9aa7b3` | 45 (11-14 August 2026) | none |
| `paper-skill-v2` | `6d2d126` | 211 | adds the rule that an exchangeable OH/NH proton used in an HMBC line needs its own HSQC declaration (`d62d833`) |

Environment of the compute host:

| Item | Value |
|---|---|
| Claude Code | 2.1.205 (the 4.8 baseline arm used 2.1.204 and 2.1.205; the binary is no longer on the host) |
| LSD | 3.5.3 |
| Reference database | schema 3, 928 443 compounds; the detection statistics tables were absent, so statistical detection returned no data |
| Fragment database | not installed |
| Execution | headless (`claude -p`), no agent team; specialists inherited the coordinator's model through the `opus` alias |

Later runs (the Phase 106 acceptance run onward) use Claude Code 2.1.332 with Opus 5.5 and the
restructured skill, so they are not part of the paper benchmark.

### Environment from Phase 107 on

Phases 108 to 110 run on one pinned Claude Code release, **2.1.332**, the value of
`PINNED_CLI_VERSION` in `scripts/uat_watchdog.py`. Its path on the compute host is
`/home/chris/opt/claude-2.1.332/claude`, outside the folder the auto-updater prunes. The
runner's `CLAUDE_BIN` and the quota watchdog use that binary, and every `meta.json` records it
with its `--version`. The Phase 107 check for a newer release (decision D-06) found none: npm
stable was 2.1.326 and latest was 2.1.332 on the check date, so the pin stays and no comparison
run was needed. All Phase 107 runs used Opus (`claude-opus-5-5`).

From Phase 109 on both hosts also carry **torch 2.15.0**, the version pinned in `uv.lock`: the
compute host the CPU build (`2.15.0+cpu`, PyTorch CPU index), the editing host the PyPI wheel
whose hash matches the lock. No other library version changed. The skill ranks with the
shiftpred accurate tier (its ranking calls pass `--backend shiftpred-accurate`), while the CLI
default stays the fast tier. `ailsa check --require-accurate` is the skill's prerequisite check:
it fails when torch is missing or the accurate tier cannot predict, with no silent fallback.
The parity check reports `prediction.accurate_loads` and `prediction.torch_version`; it compares
the public version, so `2.15.0` and `2.15.0+cpu` are equal, and keeps the build label as
information under `host.torch_build`. Accurate-tier predictions of three generic molecules
(ethanol, toluene, a menthol-like alcohol) differ between the two hosts by at most
3.1e-5 ppm per carbon.

---

## Parity check

The evaluation bench runs on the compute host, the code is edited elsewhere. A result is only
comparable if both sides are the same, so `ailsa parity check` compares them and states every
difference:

```bash
ailsa parity check --remote sheldon --remote-ailsa <absolute path of ailsa on the host> \
    --remote-database <path> --remote-fragments <path> --remote-claude-bin <path> \
    [--waive FIELD ...]
```

The quota watchdog passes the fragment database to the runs and to the parity check. Since
the hosts were aligned (LSD 3.5.3 and the same pinned library versions on both), the parity
check is expected to pass without any waiver.

It compares the code tree, the installed skill, the LSD version, whether `outlsd` is present,
the Claude Code version, the Python and library versions to patch level, the reference database
fingerprint (schema and samples of its contents) and whether a fragment database is present and
how large it is.

- **Exit codes:** 0 all fields equal (or waived), 1 at least one difference, 2 a probe failed
  (never read as equal). A probe that failed on either host, for example a database or a
  single table that cannot be read, also gives exit 2 with the error text, even when both hosts
  failed the same way; so does an `ssh` that cannot be started. No reference database on either
  host is a FAIL on `database.present` (both sides would otherwise compare as equal).
- **No tolerance in code.** A difference is accepted only through an explicit `--waive FIELD`,
  and is then printed as WAIVED.
- **WARN lines** note things that are not differences but matter: empty tables in the database,
  a missing fragment database, a dirty local tree.
- The quota watchdog runs the check before every series (`--parity-waive FIELD`, repeatable;
  `--local-database` and `--local-claude-bin` name the local side).

The reference database it fingerprints is the pre-built one (DOI
[10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554)). COCONUT structures:
COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025),
doi:[10.1093/nar/gkae1063](https://doi.org/10.1093/nar/gkae1063); https://coconut.naturalproducts.net,
full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql;
licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts:
predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured.
Versions 1–5 used the structures of an earlier COCONUT release;
versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard
(doi:[10.5281/zenodo.6561449](https://doi.org/10.5281/zenodo.6561449)).
The NMRShiftDB shifts are experimental.

**Database and ranking behind the published figures.** The benchmark figures in this document
were produced with the earlier database (commercially predicted COCONUT shifts) and HOSE/MAE
ranking. A tool-level re-ranking of the same candidate sets with shiftpred is reported
separately (a section added after the measurement).

**Phase 107 result.** With the database fix, 11 fields differed and were waived for the spike,
all legitimate differences between the editing host and the compute host: five library versions
(click, numpy, pydantic, rdkit, scipy), the Python version, the LSD version (3.4.9 against 3.5.3)
and the presence and row counts of the fragment database. The spike ran only on the compute
host. Whether to align the two hosts is handed to Phase 108.

---

## Evaluation sample (from Phase 107)

Purpose: measuring the effect of every later skill change on blind data.

- **Size and strata.** About 25 blind datasets, stratified by heavy atoms counted from the
  molecular formula (up to 20, 21 to 25, 26 to 30, 31 and more), each stratum filled from solved
  and unsolved datasets in a fixed allocation. "Unsolved" means not at rank 1 in the closed
  Opus 5 benchmark; at most a third of the unsolved ones are datasets that ended without any
  result.
- **Exclusions.** Datasets are excluded that the paper repository's log check found not blind,
  that were retired, that leaked their identity without ever being run, and the early example
  datasets.
- **Spike datasets.** Three small datasets for the team-mode spike are drawn first and kept out
  of the sample.
- **Draw.** Seeded and reproducible, by `tests/case-benchmark/draw_eval_sample.py`, which reads
  only formula, experiments and verdict columns, never an answer column.
- **Old results are orientation only.** The old skill is not re-run; the closed benchmark results
  only show which datasets were hard.
- **Storage.** The list, the seeds and the old results are kept privately, outside this
  repository and never on the compute host together with answers.

---

## How blindness is enforced

Four mechanisms, because a prompt instruction alone is not evidence of anything:

1. **The datasets are sanitised.** Compound names are stripped from the Bruker metadata
   files: `pdata/*/title`, the free-text `$TI` parameter and embedded sample codes.
   Directory names are **not** renamed; the sanitiser only warns about them. Three
   datasets leaked their name that way and are counted as not blind (below).
   `ailsa sanitise run` and `ailsa sanitise check` are the mechanical final check: the names
   to look for are listed in a file and the commands scan contents, archives and file names
   for each of them, exiting 1 if one remains; the names themselves are never printed.
2. **A fence in the system prompt** forbids reading any ground-truth, answer-key or
   benchmark-results location, and forbids dereplication and lookup by name.
3. **A physical lockout.** Every file that maps a dataset to its answer is *moved* out
   of the filesystem for the duration of a batch and restored afterwards. Runs execute
   with `--dangerously-skip-permissions`, so the fence is advice; the move is the
   barrier.
4. **Grading is external and independent.** `tests/case-benchmark/grade_blind.py` parses
   each run's `final_results.md`, validates every candidate with RDKit, and compares
   InChIKeys against the answer key. The run's own claim about its result is never used.
   Runs from this version on are graded from the rendered `final_results.md` copied out of
   each run record; the frozen paper runs are unchanged.

An audit of the finished campaign read all 138 protocol/report pairs against a rubric
taken from the orchestrator's own rules, looking for short cuts to the answer. It raised
93 findings; 92 were refuted on inspection and **one stood** — a case where the solution
analyst swept the reference database for a replacement structure, which the coordinator
caught, demoted, and re-ran. A separate mechanical scan of all 258 datasets found **6
that still leaked a compound name** (3 through experiment directory names, 3 through
title text). The three title-text leaks were re-sanitised before the re-run, but their
identities had been public in this repository by then, so all six count as not blind.

---

## Results

All figures in this section were measured in the restricted configuration described in
[How a benchmark run executes](#how-a-benchmark-run-executes), except the last subsection, which
measures the reworked skill as a full system.

### The whole benchmark on the current model

256 datasets were run on Opus 5 (all 258 minus the two excluded below). Median size 24
heavy atoms, range 8–39.

| | Of all 256 datasets | Of the 231 runs that produced a report |
|---|---:|---:|
| Correct structure ranked **first** | **178 — 69.5 %** | **77.1 %** |
| Correct structure **within the top 10** | **189 — 73.8 %** | **81.8 %** |

The 25 runs without a report all ended at the time limit: each `claude -p` call is capped
at 3,600 s and no new call starts after 9,000 s, so these runs stopped at 10,800 s, three
timed-out calls. None failed for an infrastructure reason. The left column counts them as failures,
which is the strict reading and the one to cite. With the seven corrected answer keys the left
column reads 182 (71.1 %) and 193 (75.4 %), the right one 78.8 % and 83.5 %.

Fourteen of the 256 datasets are **not blind**:

- CASE119, CASE120 and CASE121 carried the compound name in their experiment directory
  names, and the run protocols noticed it.
- The identities of CASE86, CASE87 and CASE93 were in this public repository before they
  were run.
- The answer of CASE133 is the worked example in the agents' own instructions.
- CASE104 and CASE219 named the compound in the free-text title of their processing
  parameters (`##$TI`), a field the sanitiser did not clear for these runs.
- CASE117, CASE126, CASE131, CASE151 and CASE249 carried the compound name in a file name
  inside the dataset.

The last seven were found in an audit of the datasets after the benchmark; no run log or
artefact shows the leaked title, file or folder being used before the solution. Without all fourteen the figures are
167 / 242 = 69.0 % at rank 1 and 177 / 242 = 73.1 % in the top 10 (76.3 % and 80.8 % of the 219 runs
with a report). They do not move the result. One more dataset whose identity leaked, CASE265, has
not been run.

### By molecule size

Rank 1 of all runs, timeouts counted as failures:

| Heavy atoms | Datasets | Rank 1 | No report |
|---|---:|---:|---:|
| ≤ 15 | 40 | **40 — 100 %** | 0 |
| 16–20 | 32 | **28 — 88 %** | 0 |
| 21–25 | 70 | **49 — 70 %** | 5 |
| ≥ 26 | 114 | **61 — 54 %** | 20 |

The decline above 25 heavy atoms is not uniform. The large molecules of the main
campaign were solved at rank 1 in 77 % of the runs with a report; those of the
re-run set in 40 %. On the 34 large datasets run on both models, 20 are solved by
neither. And a failed run almost never had the truth further down its list: 190
datasets have the true structure somewhere in the report, 189 of them in the top ten.
When the system fails, the right structure is not among the candidates it reports at
all; ranking is not what limits it.

### The same molecules, both models

102 datasets have been run on both Opus 4.8 and Opus 5. One of them, CASE105, is left
out of this comparison: its run in the Opus-4.8 arm was in fact made with Opus 5. On the
remaining 101 each dataset is its own control, so the comparison is not confounded by
which molecules happened to land in which arm:

| | Opus 4.8 | Opus 5 |
|---|---:|---:|
| Rank 1 | 39 / 101 (38.6 %) | **67 / 101 (66.3 %)** |
| Won only by this model | 3 | **31** |

Exact two-sided McNemar over the 34 discordant pairs: **p = 7.7 · 10⁻⁷**. Runs without
a report count as failures; restricted to the 92 datasets where both runs produced a
report, it is 31 : 1, p = 1.5 · 10⁻⁸.

### The arms

The figures above combine two Opus-5 arms that do not overlap. For reference, every
arm separately (rank 1 and top 10 relative to the runs that produced a report):

| Arm | Datasets | With report | Rank 1 | Top 10 |
|---|---:|---:|---:|---:|
| Opus 5 — main campaign | 154 | 138 | 110 (79.7 %) | 119 (86.2 %) |
| Opus 5 — re-run of the 4.8 datasets | 102 | 93 | 68 (73.1 %) | 70 (75.3 %) |
| Opus 5 — earlier repeat sample | 15 | 12 | 8 (66.7 %) | 10 (83.3 %) |
| Opus 4.8 — historical arm | 102 | 102 | 40 (39.2 %) | 44 (43.1 %) |

The 15-dataset repeat sample was run on 8–9 August, a month before the re-run and on an
earlier revision of the skill; its datasets are part of the re-run. The two agree on 11
of 15; in the four where they differ the later run is the one at rank 1. That is the closest thing
here to a measure of run-to-run variation, and it is confounded with the skill change.

### What changed between the arms — and what that costs the comparison

The arms differ in **two** ways, not one: the model changed from Opus 4.8 to Opus 5,
**and** the orchestrator skill was revised in between. Nothing here separates the two.
The honest claim is "AILSA as it was then versus AILSA as it is now", and that is how
it should be cited.

The main campaign set is significantly *larger* and *more flexible* than the 4.8 set
(median 26 vs 22 heavy atoms, p = 0.014; 3 vs 1 rotatable bonds, p = 0.0003), with
rings, aromaticity and sp³ fraction indistinguishable. Yet the main campaign scores
higher than the re-run of the 4.8 set on the same model. Which molecules are hard is a
property of the individual datasets, not of size alone.

### A measurement error, and its correction

Until 2026-09-14 this project recorded the Opus-4.8 baseline as **21.8 %** at rank 1.
That figure was an artefact. The grader used at the time prepended `meta.json`'s
`top_smiles` field as candidate #1, and that field is produced by a shell regexp that
truncates any SMILES at its first closing parenthesis — so for most molecules candidate
#1 was unparseable and the real top candidate was scored as rank 2. Exactly 18 datasets
were displaced that way. Re-grading the identical run artefacts with the current grader
gives **39.2 %**; the count of wrong and no-result runs is unchanged, and the
"found anywhere" figure was never affected (43.1 % then and now). Every figure on this
page was graded with the corrected code.

### Re-ranking the same candidate sets with shiftpred (tool-level comparison)

This section is a separate measurement and is **not** comparable with the 178/256 above. The stored LSD
solution sets of the 256 runs were ranked again by the tool alone (no agent judgement, no choice of final
answer), once with the previous HOSE-statistics ranking and once with the licence-clean shiftpred shifts, and
graded with the benchmark rule (formula filter, tautomer match, corrected answer keys). 202 runs yield a
gradeable ranking (41 have none, 11 exceeded the solution caps, 2 have no set). Rank 1 of the last iteration, 95 %
Wilson intervals, paired exact test against the old ranking:

| ranking | rank 1 | top 10 | rank 1 gained / lost vs old |
|---|---|---|---|
| previous HOSE table | 139/202 (68.8 %, 62.1 to 74.8) | 151/202 (74.8 %, 68.3 to 80.2) | |
| shiftpred fast | 148/202 (73.3 %, 66.8 to 78.9) | 153/202 (75.7 %, 69.4 to 81.1) | 12 / 3, p 0.035 |
| shiftpred accurate | 148/202 (73.3 %, 66.8 to 78.9) | 155/202 (76.7 %, 70.4 to 82.0) | 13 / 4, p 0.049 |
| rebuilt HOSE table | 138/202 (68.3 %, 61.6 to 74.3) | 152/202 (75.2 %, 68.9 to 80.7) | 2 / 3, p 1.0 |

Without the two non-blind datasets that are in this sample the picture is the same (rank 1: 138, 146, 146 and 137 of 200;
p 0.057 and 0.077 for the two shiftpred tiers). The gain is about five points at rank 1 and none at the top 10; it is
modest and the p values sit near 0.05. Dereplication by shifts, constitution level over 234 runs: rank 1 94, 93 and 101
(old) against 97, 101 and 102 (shiftpred) at the three tolerance scales; the old database leaves 19 to 21 answers
stereo-unresolved, the shiftpred shifts 0 to 1. Details, weaknesses and the regressions:
[108.1-MEASUREMENT.md](https://github.com/steinbeck/ailsa/blob/62ba2f84/.planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MEASUREMENT.md).

### Reference database version 6 (COCONUT 2.0 structures): DB-dependent measurements

Version 6 of the reference database takes its COCONUT structures from a fresh export of the current COCONUT
(after the removal of entries flagged in the COCONUT curation issues and of structurally damaged entries) and
predicts their shifts again with shiftpred. Everything that reads the database was measured again against
version 5, with the same runs and the same grading rule as above. These are tool-level and database-level
comparisons, not a repeat of the agent benchmark. The default ranking uses shiftpred directly and does not read
the database, so it is unaffected; the database matters for dereplication and for the HOSE ranking path.

| measurement | version 5 | version 6 | paired exact test |
|---|---|---|---|
| dereplication rank 1, scale 1.0 (234 runs) | 97 (41.5 %, 35.3 to 47.9) | 103 (44.0 %, 37.8 to 50.4) | 0 / 6, p 0.031 |
| dereplication rank 1, scale 1.5 | 101 (43.2 %, 37.0 to 49.6) | 107 (45.7 %, 39.5 to 52.1) | 0 / 6, p 0.031 |
| dereplication rank 1, scale 2.0 | 102 (43.6 %, 37.4 to 50.0) | 108 (46.2 %, 39.9 to 52.6) | 0 / 6, p 0.031 |
| HOSE-path ranking rank 1 (202 runs) | 138 (68.3 %, 61.6 to 74.3) | 135 (66.8 %, 60.1 to 73.0) | 4 / 1, p 0.375 |
| HOSE-path ranking top 10 | 152 (75.2 %, 68.9 to 80.7) | 152 (75.2 %, 68.9 to 80.7) | 0 / 0, p 1.0 |

Dereplication gains six rank-1 answers because seven answers are newly present in version 6 and none that
was present is lost at rank 1. The HOSE path loses three net rank-1 runs, which is within chance. Details and
weaknesses: [108.2-MEASUREMENT.md](https://github.com/steinbeck/ailsa/blob/62ba2f84/.planning/phases/108.2-fresh-coconut-export-as-structure-source/108.2-MEASUREMENT.md).

### The reworked skill on the evaluation sample

**This is not the restricted configuration.** Here the reworked skill runs as a full system: the agent
team on the interactive team route, skill 0.3.2, model `claude-opus-5-5`, Claude Code 2.1.332, a limit of
3 hours per run as in the old benchmark. The 25 datasets of the
[evaluation sample](#evaluation-sample-from-phase-107) were run twice (two passes, each in its own random
order, one run at a time, 50 runs). The old benchmark's single result on the same 25 datasets (Opus 5, headless
hub-and-spoke paper skill) is the reference. Grading, rank rule and answer keys are as above; the reference
uses the answer keys as corrected on 2026-12-14. Runs that ended without a result count as misses.

| | rank 1 | top 10 | paired with old at rank 1 (old only / new only, exact p) |
|---|---|---|---|
| old benchmark, same 25 datasets (single run) | 13 (52.0 %, 33.5 to 70.0) | 14 (56.0 %, 37.1 to 73.3) | |
| pass 1 | 19 (76.0 %, 56.6 to 88.5) | 19 (76.0 %, 56.6 to 88.5) | 0 / 6, p 0.031 |
| pass 2 | 19 (76.0 %, 56.6 to 88.5) | 19 (76.0 %, 56.6 to 88.5) | 1 / 7, p 0.070 |
| both passes (50 runs) | 38 (76.0 %, 62.6 to 85.7) | 38 (76.0 %, 62.6 to 85.7) | |

Two runs in pass 1 and four in pass 2 ended without a result. By heavy atoms (up to 20 / 21 to 25 / 26 to 30 /
31 and more; 4 / 6 / 7 / 8 datasets) rank 1 per pass was 4 / 5 / 6 / 4 against 3 / 4 / 3 / 3 in the old
benchmark; cells this small are descriptive only. Between the two passes 18 datasets were right in both, 2 in
exactly one and 5 in neither (agreement 23 of 25); the earlier repeat measurement of the older skill agreed on 11
of 15. In both passes 21 of 25 runs passed every criterion of the strict mechanics gate; the median run took 42
and 38 minutes (maximum 172 and 151) and 49 of 50 runs ended by the agents' own declaration, none by the time
limit. Each pass cost about 25 hours of compute-host time and about 30 percentage points of a 7-day usage quota
(shared with other work); wall time was about 56 hours per pass, of which about half were quota holds.

The bar fixed before the first run was 20 rank-1 hits out of the 50 runs. It is met with 38. Passing means no
evidence of being worse by more than about two datasets, not that the new skill is equal or better; with the
corrected reference the bar lies at the lower edge of the noise range. Read plainly: no evidence of being worse,
and a clear gain on this sample. **The difference is not the skill's alone:** the model changed (Opus 5 to
Opus 5.5), the route and skill changed (headless hub-and-spoke paper skill to the team route with the reworked
skill), Claude Code changed (2.1.205 to 2.1.332), the ranking and reference database changed (shiftpred, version
6), and the new skill ends runs earlier by its own time budget. The old result is a single run per dataset with
unknown noise, 12 of the 25 datasets were unsolved in the old benchmark by design of the stratified draw
(regression toward the mean works in both directions), and n = 25 per pass, so differences of two to three
datasets are noise. Details: [110-COMPARISON.md](https://github.com/steinbeck/ailsa/blob/62ba2f84/.planning/phases/110-comparison-run/110-COMPARISON.md).

---

## The datasets

258 Bruker datasets drawn from [nmrXiv](https://nmrxiv.org), spanning 2–39 heavy atoms
(median 24).
The table below carries **no identity columns** — no compound name, SMILES, InChIKey or
nmrXiv accession. The runs are finished, but the dataset→compound mapping stays
unpublished until the paper is out: once it is public, none of these datasets can be
used for a blind test of any later system. Molecular formula and heavy-atom count are
safe, because the solver is handed the formula anyway.

Two datasets are excluded: **CASE7** carries a previous run's `final_results.md` inside
its own dataset directory and can no longer be run blind, and **CASE217** is ethane —
degenerate, and mislabelled in the source. (Naming that one compound is a deliberate
exception to the no-identities rule above: CASE217 is retired and will never be run
again, so saying what it is costs nothing and explains why. The Opus-4.8 arm did run
it, which is why its column counts 103 datasets where the prose counts 102.)

Each model has its own column; a dash means the dataset was not run on that model.
Regenerate this table with the answer key alone, as below; a `truth_corrections.tsv` next to the
key (or `CASE_GROUNDTRUTH_CORRECTIONS`) makes the grader apply the seven corrections instead:

```bash
python scripts/build_benchmark_table.py \
  --truth  /path/to/answer-key.tsv \
  --index  /path/to/case-index.tsv \
  --results "Opus 5=/path/to/case-uat-results-opus5-rest" \
  --results "Opus 5=/path/to/case-uat-results-opus5-baseline" \
  --results "Opus 4.8=/path/to/case-uat-results" \
  --out /dev/stdout --fragment
```

_Opus 5: 256 datasets run · 178 at rank 1 · 11 elsewhere in the top 10 · 1 found below rank 10 · 41 missed · 25 no report._

_Opus 4.8: 103 datasets run · 40 at rank 1 · 4 elsewhere in the top 10 · 0 found below rank 10 · 58 missed · 1 no report._

_With the seven corrected answer keys (see [the corrections](#what-counts-as-success)), CASE68, CASE77, CASE180 and CASE259 are at rank 1 for Opus 5: 182 at rank 1, 37 missed._

| Dataset | Formula | Heavy atoms | Experiments | Opus 5 | Opus 4.8 |
|---|---|---:|---|---|---|
| CASE7 | C15H24N2O2 | — | — | — | — |
| CASE8 | C19H24N4O7 | 30 | 1H, 13C, COSY, TOCSY, HSQC(ED), HMBC | missed | missed |
| CASE9 | C19H24N4O6 | 29 | 1H, 13C, COSY, TOCSY, HSQC(ED), HMBC | **rank 1** | missed |
| CASE10 | C20H26N4O7 | 31 | 1H, 13C, COSY, TOCSY, HSQC(ED), HMBC | no result | missed |
| CASE11 | C20H26N4O6 | 30 | 1H, 13C, COSY, TOCSY, HSQC(ED), HMBC | missed | missed |
| CASE12 | C6H5NO2 | 9 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE13 | C12H12N2O3 | 17 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE14 | C11H12O2 | 13 | 1H, 13C, COSY, HMQC, HMBC, DEPT | **rank 1** | **rank 1** |
| CASE15 | C6H8O7 | 13 | 1H, COSY, 13C, APT/JMOD, DEPT, HMQC, HMBC | **rank 1** | **rank 1** |
| CASE16 | C16H21NO4 | 21 | 1H, 13C, APT/JMOD, HMQC, HMBC, HSQC(ED), COSY | **rank 1** | **rank 1** |
| CASE17 | C15H18N2O3 | 20 | 1H, 13C, DEPT, COSY, HMQC, HMBC, NOESY | **rank 1** | **rank 1** |
| CASE18 | C9H11BrN2O | 13 | 1H, COSY, HSQC(ED), HMBC, 13C | **rank 1** | missed |
| CASE19 | C9H11BrN2O | 13 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | missed |
| CASE20 | C16H26N2O2 | 20 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD, NOESY | **rank 1** | missed |
| CASE21 | C15H24N2O2 | 19 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD, NOESY | missed | missed |
| CASE22 | C15H24N2O | 18 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD | **rank 1** | missed |
| CASE23 | C17H28N2O3 | 22 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD, NOESY | no result | missed |
| CASE24 | C16H28N2O2 | 20 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD | **rank 1** | missed |
| CASE25 | C15H22N2O | 18 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD | **rank 1** | missed |
| CASE26 | C15H22N2O2 | 19 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD | **rank 1** | missed |
| CASE27 | C17H28N2O2 | 21 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD, NOESY | **rank 1** | missed |
| CASE28 | C16H26N2O3 | 21 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD | **rank 1** | missed |
| CASE29 | C15H24N2O2 | 19 | 1H, 13C, COSY, HMBC, HSQC(ED), APT/JMOD, NOESY | **rank 1** | missed |
| CASE30 | C17H25NO4 | 22 | 13C, 1H, COSY, HMBC, HSQC(ED), 2D-OTHER | **rank 1** | missed |
| CASE31 | C17H25NO4 | 22 | 13C, 1H, COSY, HMBC, HSQC(ED), 2D-OTHER | **rank 1** | missed |
| CASE32 | C16H23NO3 | 20 | 13C, 1H, COSY, HMBC, 2D-OTHER, HSQC(ED) | missed | missed |
| CASE33 | C17H25NO3 | 21 | 13C, 1H, COSY, HMBC, HSQC(ED), 2D-OTHER | **rank 1** | missed |
| CASE34 | C10H14O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE35 | C11H14N2O | 14 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | **rank 1** |
| CASE36 | C28H35NO6 | 35 | 13C, 1H, COSY, DEPT, HMBC, HSQC | missed | missed |
| CASE37 | C10H20O | 11 | 1H, 13C, HSQC(ED), COSY, HMBC, NOESY, APT/JMOD | **rank 1** | missed |
| CASE38 | C11H22O6 | 17 | 1H, HSQC(ED), COSY, HMQC, HSQC, DEPTQ, HMBC | **rank 1** | **rank 1** |
| CASE39 | C20H18ClNO4 | 26 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | missed |
| CASE40 | C10H11NO3 | 14 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | **rank 1** | **rank 1** |
| CASE41 | C6H10O2 | 8 | 1H, HSQC(ED), HMBC, NOESY, COSY, DEPTQ | **rank 1** | **rank 1** |
| CASE42 | C29H46O5 | 34 | 1H, 13C, COSY, DEPT, HMBC, HSQC(ED), NOESY | missed | missed |
| CASE43 | C29H44O5 | 34 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | missed | missed |
| CASE44 | C29H44O3 | 32 | COSY, NOESY, 13C, 1H, HSQC(ED), HMBC, DEPT | missed | missed |
| CASE45 | C29H46O5 | 34 | 1H, 13C, HSQC(ED), COSY, DEPT, HMBC, NOESY | missed | missed |
| CASE46 | C30H48O3 | 33 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE47 | C29H46O4 | 33 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | missed | missed |
| CASE48 | C29H46O4 | 33 | 1H, NOESY, 13C, COSY, HSQC(ED), HMBC | missed | missed |
| CASE49 | C29H46O4 | 33 | 1H, DEPT, HSQC(ED), HMBC, NOESY, 13C, COSY | missed | missed |
| CASE50 | C26H40O3 | 29 | 1H, 13C, COSY, HSQC(ED), HMBC, NOESY | missed | missed |
| CASE51 | C21H34O3 | 24 | 1H, 13C, DEPT, COSY, HMQC, HMBC, NOESY | **rank 1** | missed |
| CASE52 | C26H28O7 | 33 | 1H, 13C, DEPT, COSY, HMQC, HMBC, NOESY | missed | missed |
| CASE53 | C26H30O7 | 33 | 1H, 13C, DEPT, COSY, HMQC, HMBC, NOESY | missed | missed |
| CASE54 | C26H30O7 | 33 | 1H, 13C, DEPT, COSY, HMQC, HMBC, NOESY | missed | missed |
| CASE55 | C26H32O8 | 34 | 1H, 13C, DEPT, COSY, HMQC, HMBC, 2D-OTHER | missed | missed |
| CASE56 | C16H16O2 | 18 | 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, 1H | **rank 1** | missed |
| CASE57 | C10H16 | 10 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | **rank 1** | top 10 (rank 4) |
| CASE58 | C10H17Br | 11 | 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, 1H | **rank 1** | missed |
| CASE59 | C16H23BrO2 | 19 | 1H, TOCSY, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | **rank 1** | missed |
| CASE60 | C10H18O | 11 | DEPT, HSQC(ED), HMBC, COSY, NOESY, 1H, 13C | **rank 1** | **rank 1** |
| CASE61 | C16H20O2 | 18 | 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, 1H | missed | missed |
| CASE62 | C22H29NO2 | 25 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | **rank 1** | missed |
| CASE63 | C24H29NO3 | 28 | 1H, 13C, HSQC(ED), HMBC, COSY, NOESY, DEPT | missed | missed |
| CASE64 | C22H27NO2 | 25 | 1H, 13C, HSQC(ED), HMBC, COSY, NOESY, DEPT | no result | missed |
| CASE65 | C24H31NO3 | 28 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | missed | missed |
| CASE66 | C22H25NO2 | 25 | 1H, 13C, HSQC(ED), HMBC, COSY, NOESY, DEPT | no result | missed |
| CASE67 | C22H27NO2 | 25 | 1H, 13C, HSQC(ED), HMBC, COSY, NOESY | no result | missed |
| CASE68 | C18H24O3 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | missed | missed |
| CASE69 | C9H12O2 | 11 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | missed |
| CASE70 | C22H34O4 | 26 | 13C, 1H, DEPT, COSY, HMBC, HSQC(ED), NOESY | **rank 1** | missed |
| CASE71 | C10H14O | 11 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | **rank 1** |
| CASE72 | C10H16O2 | 12 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | missed |
| CASE73 | C19H24O6 | 25 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | missed |
| CASE74 | C21H23F3O7 | 31 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | missed |
| CASE75 | C25H32O7 | 32 | 13C, 1H, TOCSY, HSQC(ED), HMBC | **rank 1** | top 10 (rank 5) |
| CASE76 | C12H16O4 | 16 | 13C, DEPT, 1H, TOCSY, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE77 | C17H14O7 | 24 | 13C, 1H, HSQC(ED), HMBC | missed | missed |
| CASE78 | C13H18O4 | 17 | 13C, 1H, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE79 | C22H20O13 | 35 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | top 10 (rank 3) | missed |
| CASE80 | C21H20O10 | 31 | 1H, HMBC, 13C, HSQC(ED) | **rank 1** | **rank 1** |
| CASE81 | C15H10O7 | 22 | 1H, 13C, HSQC(ED), HMBC, COSY | **rank 1** | **rank 1** |
| CASE82 | C21H20O10 | 31 | 1H, HMBC, 13C, HSQC(ED) | **rank 1** | **rank 1** |
| CASE83 | C15H14O7 | 22 | 1H, 13C, DEPT, NOESY, HSQC(ED), HMBC, COSY | **rank 1** | **rank 1** |
| CASE84 | C15H12O7 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE85 | C15H12O5 | 20 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE86 | C21H20O12 | 33 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | missed |
| CASE87 | C21H20O10 | 31 | 1H, 13C, HSQC(ED), HMBC, COSY | **rank 1** | **rank 1** |
| CASE88 | C15H10O4 | 19 | 1H, HMBC, 13C, HSQC(ED) | **rank 1** | **rank 1** |
| CASE89 | C21H20O12 | 33 | 1H, 13C, HSQC(ED), HMBC, COSY | **rank 1** | **rank 1** |
| CASE90 | C15H10O5 | 20 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE91 | C15H10O6 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE92 | C15H10O6 | 21 | 1H, 13C, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE93 | C21H20O12 | 33 | 1H, HMBC, 13C, DEPT, HSQC(ED) | no result | **rank 1** |
| CASE94 | C15H10O7 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE95 | C21H20O11 | 32 | 1H, 13C, DEPT, HSQC(ED), HMBC | no result | **rank 1** |
| CASE96 | C16H12O7 | 23 | 1H, 13C, DEPT, HSQC(ED), HMBC | no result | missed |
| CASE97 | C15H12O6 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE98 | C15H10O8 | 23 | 1H, 13C, DEPT, NOESY, HSQC(ED), HMBC, COSY | **rank 1** | **rank 1** |
| CASE99 | C15H10O5 | 20 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE100 | C15H14O6 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE101 | C15H12O6 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC | top 10 (rank 2) | **rank 1** |
| CASE102 | C15H10O5 | 20 | 1H, 13C, DEPT, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE103 | C21H20O11 | 32 | 1H, 13C, DEPT, HSQC(ED), HMBC | no result | top 10 (rank 2) |
| CASE104 | C15H10O6 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC | top 10 (rank 2) | — |
| CASE105 | C26H32N6O7 | 39 | 1H, 13C, HSQC(ED), HMBC | **rank 1** | **rank 1** |
| CASE106 | C15H14O | 16 | NOESY, APT/JMOD, COSY, HSQC(ED), HMBC, 1H, 13C | **rank 1** | — |
| CASE107 | C15H24O2 | 17 | 13C, 1H, COSY, DEPT, HMBC, HSQC | top 10 (rank 7) | — |
| CASE108 | C20H30O2 | 22 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE109 | C10H12O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE110 | C10H16O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE111 | C10H18O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE112 | C8H9IO2 | 11 | 1H, APT/JMOD, HMQC, HMBC | **rank 1** | — |
| CASE113 | C22H25NO6 | 29 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE114 | C15H22O5 | 20 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE115 | C20H20O7 | 27 | 1H, APT/JMOD, NOESY, HSQC(ED), HMBC | top 10 (rank 2) | — |
| CASE116 | C17H21NO4 | 22 | 1H, COSY, NOESY, HSQC(ED), HMBC, APT/JMOD | **rank 1** | — |
| CASE117 | C20H24N2O2 | 24 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE118 | C10H16O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE119 | C30H50O | 31 | 1H, COSY, DEPTQ, HSQC, HMBC | **rank 1** | — |
| CASE120 | C29H48O | 30 | 1H, COSY, DEPTQ, HSQC, HMBC | no result | — |
| CASE121 | C30H30O8 | 38 | 13C, 1H, COSY, HMBC, HSQC(ED) | **rank 1** | — |
| CASE122 | C18H32O16 | 34 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE123 | C8H15N | 9 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE124 | C10H12O2 | 12 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE125 | C18H16O8 | 26 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE126 | C10H18O | 11 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE127 | C16H18O10 | 26 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE128 | C6H13NO5 | 12 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE129 | C21H22N2O2 | 25 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC, 13C | **rank 1** | — |
| CASE130 | C10H16 | 10 | 1H, APT/JMOD, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE131 | C10H14N2 | 12 | 1H, APT/JMOD, 13C, COSY, NOESY, HMBC, HSQC | **rank 1** | — |
| CASE132 | C17H21NO3 | 21 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE133 | C14H16 | 14 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE134 | C16H12O5 | 21 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE135 | C15H26O | 16 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE136 | C10H6O3 | 13 | 1H, APT/JMOD, COSY, NOESY, HSQC, HMBC | **rank 1** | — |
| CASE137 | C12H22O11 | 23 | 1H, 13C, NOESY, HSQC(ED), HMBC | top 10 (rank 6) | — |
| CASE138 | C30H50O2 | 32 | APT/JMOD, COSY, NOESY, HSQC, HMBC, 2D-OTHER | **rank 1** | — |
| CASE139 | C20H26O7 | 27 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE140 | C21H20O6 | 27 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE141 | C21H30O2 | 23 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE142 | C7H10O5 | 12 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE143 | C6H8O2 | 8 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE144 | C12H20O8 | 20 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE145 | C6H8O2 | 8 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE146 | C12H16O7 | 19 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE147 | C32H48O5 | 37 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE148 | C18H21NO5 | 24 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE149 | C27H39NO8 | 36 | 1H, 13C, DEPT, COSY, HSQC, HMBC, NOESY | no result | — |
| CASE150 | C27H42O3 | 30 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE151 | C10H12O4 | 14 | 1H, APT/JMOD, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE152 | C21H22O7 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE153 | C21H20O7 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE154 | C20H18O6 | 26 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE155 | C21H20O6 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE156 | C21H20O6 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE157 | C20H20O6 | 26 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE158 | C20H20O7 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE159 | C20H18O5 | 25 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE160 | C21H22O7 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE161 | C20H28O3 | 23 | 1H, COSY, HSQC(ED), HMBC, 13C, DEPT | **rank 1** | missed |
| CASE162 | C20H32O4 | 24 | 1H, COSY, HSQC(ED), HMBC, 13C, DEPT | **rank 1** | — |
| CASE163 | C20H28O | 21 | 1H, COSY, HSQC(ED), HMBC, 13C | **rank 1** | — |
| CASE164 | C20H30O | 21 | 1H, COSY, HSQC(ED), HMBC, 13C, 2D-OTHER, NOESY | **rank 1** | — |
| CASE165 | C20H30O3 | 23 | 1H, COSY, HSQC(ED), HMBC, 13C, DEPT | **rank 1** | — |
| CASE166 | C20H30O3 | 23 | 1H, COSY, HSQC(ED), HMBC, 13C, 2D-OTHER, NOESY | **rank 1** | — |
| CASE167 | C20H30O4 | 24 | 1H, COSY, HSQC(ED), HMBC, 13C, DEPT, NOESY | **rank 1** | — |
| CASE168 | C20H30O3 | 23 | 1H, COSY, HSQC(ED), HMBC, 13C, 2D-OTHER | missed | — |
| CASE169 | C30H50O5 | 35 | 1H, HSQC(ED), HMBC, COSY, 13C, 2D-OTHER | no result | — |
| CASE170 | C31H52O3 | 34 | 1H, HSQC(ED), HMBC, COSY, 13C, 2D-OTHER | no result | — |
| CASE171 | C31H52O4 | 35 | 1H, HSQC(ED), HMBC, 13C, COSY, 2D-OTHER | no result | — |
| CASE172 | C30H50O3 | 33 | 1H, HSQC(ED), HMBC, COSY, 13C, 2D-OTHER | **rank 1** | — |
| CASE173 | C31H52O5 | 36 | 1H, HSQC(ED), HMBC, COSY, 13C, 2D-OTHER | no result | — |
| CASE174 | C21H19NO8 | 30 | 1H, 2D-OTHER, COSY, HSQC, HMBC, DEPT, 13C | missed | — |
| CASE175 | C17H9ClO7 | 25 | 1H, 13C, DEPT, COSY, HSQC, HMBC | missed | missed |
| CASE176 | C30H39NO5 | 36 | 13C, 1H, COSY, DEPT, HMBC, HSQC | missed | — |
| CASE177 | C23H28O4 | 27 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE178 | C17H14O7 | 24 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE179 | C23H22O7 | 30 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE180 | C17H12O6 | 23 | 1H, 13C, HSQC(ED), HMBC, NOESY, COSY | missed | — |
| CASE181 | C21H20O6 | 27 | 1H, 13C, COSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE182 | C24H28O4 | 28 | 1H, 13C, COSY, NOESY, HSQC(ED), HMBC | top 10 (rank 2) | — |
| CASE183 | C7H14O6 | 13 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE184 | C21H22O4 | 25 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE185 | C23H22O7 | 30 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE186 | C23H22O6 | 29 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE187 | C23H22O7 | 30 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE188 | C22H24O3 | 25 | 1H, 13C, HSQC(ED), HMBC, NOESY, COSY | **rank 1** | — |
| CASE189 | C22H26O4 | 26 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE190 | C15H12O4 | 19 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE191 | C31H40O5 | 36 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | missed | — |
| CASE192 | C20H20O4 | 24 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE193 | C17H14O6 | 23 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE194 | C16H12O6 | 22 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE195 | C16H12O5 | 21 | 1H, 13C, COSY, TOCSY, NOESY, HSQC(ED), HMBC | **rank 1** | — |
| CASE196 | C20H32O3 | 23 | 1H, 13C, DEPT, COSY, HMBC, NOESY, HSQC(ED) | **rank 1** | — |
| CASE197 | C20H32O3 | 23 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | missed | — |
| CASE198 | C25H40O4 | 29 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | missed | — |
| CASE199 | C23H34O4 | 27 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE200 | C23H34O5 | 28 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | no result | — |
| CASE201 | C23H36O5 | 28 | 1H, 13C, DEPT, COSY, HMBC, HSQC(ED), NOESY | **rank 1** | — |
| CASE202 | C29H40N2O6 | 37 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | missed | — |
| CASE203 | C28H38N2O4 | 34 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | missed | — |
| CASE204 | C23H34O5 | 28 | 1H, 13C, DEPT, COSY, HMBC, NOESY, HSQC(ED) | no result | — |
| CASE205 | C22H32O5 | 27 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | no result | — |
| CASE206 | C23H33BrO5 | 29 | 1H, 13C, DEPT, COSY, HMBC, HSQC(ED) | **rank 1** | — |
| CASE207 | C29H38N2O6 | 37 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | no result | — |
| CASE208 | C28H37N3O8 | 39 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | no result | — |
| CASE209 | C23H34O3 | 26 | 1H, 13C, DEPT, COSY, HMBC, HSQC(ED), NOESY | no result | — |
| CASE210 | C23H35BrO5 | 29 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | missed | — |
| CASE211 | C28H36N2O4 | 34 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | no result | — |
| CASE212 | C23H33NO9 | 33 | 1H, 13C, DEPT, COSY, HMBC, HSQC(ED), NOESY | missed | — |
| CASE213 | C23H32O5 | 28 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC, NOESY | no result | — |
| CASE214 | C23H34O8 | 31 | 1H, HMBC, HSQC(ED), 13C, DEPT, COSY, NOESY | missed | — |
| CASE215 | C20H24O4 | 24 | 1H, 13C, HSQC(ED), HMBC, COSY, NOESY | missed | — |
| CASE216 | C21H22O4 | 25 | 1H, 13C, COSY, HSQC(ED), HMBC, NOESY | **rank 1** | — |
| CASE217 | C2H6 | 2 | 1H, 13C, HSQC(ED), HMBC, COSY, TOCSY, NOESY | — | no result |
| CASE218 | C8H10N4O2 | 14 | 13C, HSQC(ED), HMBC, COSY, NOESY, 1H | **rank 1** | — |
| CASE219 | C15H21N3O2 | 20 | 1H, 13C, DEPT, COSY, HSQC, HMBC, 2D-OTHER, TOCSY, NOESY, DEPTQ | **rank 1** | — |
| CASE220 | C20H27FN2O3 | 26 | 1H, 13C, COSY, HSQC(ED), HMBC | top 10 (rank 2) | — |
| CASE221 | C25H24N2O2 | 29 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE222 | C21H30N2O | 24 | 1H, HMBC, 13C, COSY, HSQC(ED) | **rank 1** | — |
| CASE223 | C22H24N4O | 27 | 13C, COSY, HSQC(ED), 1H, HMBC | **rank 1** | — |
| CASE224 | C21H29FN2O3 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE225 | C20H28FN3O3 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE226 | C22H31FN2O3 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE227 | C24H23FN2O | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | no result | — |
| CASE228 | C21H24N4O2 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE229 | C21H31N3O3 | 27 | 1H, HSQC(ED), HMBC, COSY, 13C | **rank 1** | — |
| CASE230 | C25H24FNO | 28 | 1H, COSY, HSQC(ED), HMBC, 13C, HSQC | **rank 1** | — |
| CASE231 | C22H30N2O3 | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE232 | C22H24FN3O3 | 29 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE233 | C24H22FNO2 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE234 | C22H23FN2O3 | 28 | 1H, COSY, HMBC, HSQC(ED), 13C | **rank 1** | — |
| CASE235 | C23H27FN2O | 27 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE236 | C20H27N3O3 | 26 | 1H, COSY, HSQC(ED), HMBC, 13C | **rank 1** | — |
| CASE237 | C23H30ClN3O | 28 | HSQC(ED), 1H, 13C, COSY, HMBC | **rank 1** | — |
| CASE238 | C20H19FINO | 24 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE239 | C21H22FN3O3 | 28 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE240 | C18H26N4O2 | 24 | 1H, HMBC, HSQC(ED), COSY, 13C | **rank 1** | — |
| CASE241 | C17H19N3O4 | 24 | 1H, 13C, COSY, HSQC(ED), HMBC, HSQC, 2D-OTHER | **rank 1** | — |
| CASE242 | C16H25N3O4 | 23 | 1H, 13C, COSY, HSQC(ED), HMBC, NOESY | missed | — |
| CASE243 | C19H23N3O4 | 26 | 1H, 13C, COSY, HSQC(ED), HMBC, NOESY, HSQC | top 10 (rank 2) | — |
| CASE244 | C12H17N3O4 | 19 | 1H, COSY, HSQC(ED), HMBC, HSQC, 2D-OTHER, 13C, NOESY | **rank 1** | — |
| CASE245 | C30H26O6 | 36 | 13C, 1H, COSY, HMBC, HSQC(ED), NOESY | no result | — |
| CASE246 | C31H30O7 | 38 | 13C, 1H, COSY, HMBC, HSQC(ED), NOESY | **rank 1** | — |
| CASE247 | C31H30O6 | 37 | 13C, 1H, COSY, HMBC, HSQC(ED), NOESY | **rank 1** | — |
| CASE248 | C10H14O2 | 12 | 1H, 13C, DEPT, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE249 | C18H20N2 | 20 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE250 | C12H9IO | 14 | 1H, 13C, COSY, HSQC(ED), HMBC, NOESY | **rank 1** | **rank 1** |
| CASE251 | C12H16O3 | 15 | 1H, 13C, DEPT, HMBC, HSQC(ED), NOESY, COSY | **rank 1** | **rank 1** |
| CASE252 | C12H12O5 | 17 | 1H, 13C, COSY, HSQC(ED), HMBC | **rank 1** | — |
| CASE253 | C10H20O | 11 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | **rank 1** | — |
| CASE254 | C12H22O2 | 14 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | **rank 1** | top 10 (rank 2) |
| CASE255 | C24H38O4 | 28 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | **rank 1** | — |
| CASE256 | C19H28O3 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | **rank 1** | — |
| CASE257 | C24H36O4 | 28 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | missed | — |
| CASE258 | C19H30O3 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | top 10 (rank 2) | — |
| CASE259 | C19H30O3 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | missed | — |
| CASE260 | C19H26O2 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | **rank 1** | — |
| CASE261 | C19H26O3 | 22 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY, TOCSY | top 10 (rank 3) | — |
| CASE262 | C19H26O2 | 21 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | missed | — |
| CASE263 | C24H34O4 | 28 | 1H, 13C, DEPT, HSQC(ED), HMBC, COSY, NOESY | missed | — |
| CASE264 | C19H26O3 | 22 | 1H, 13C, COSY, NOESY, HSQC(ED), HMBC, TOCSY | found (rank 12) | — |
