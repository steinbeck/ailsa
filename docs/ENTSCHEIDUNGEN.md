# Decisions

What was decided or rejected in AILSA, why, and where the evidence is. One entry per decision; replace an
entry when the decision changes. History and progress do not belong here (that is what git is for).
Older planning records can be read at commit
[`62ba2f84`](https://github.com/steinbeck/ailsa/tree/62ba2f84/.planning) (short: *P*, with the path below
`.planning/`). This file is public: no identities of test datasets, nothing unpublished.

## Architecture

- **The agent is the intelligence, the tools are instruments.** Chemistry strategy lives in the skill, not in
  Python. Commands read, compute and report; they do not decide which atoms, constraints or candidate are right,
  because a benchmark would then measure the script. A pipeline that decided the atom table by script solved 2 of 40
  blind datasets, the same 2 with and without a language model. Evidence: `docs/SKILLS.md`, rule 1.
- **Hard gates only for process, never for chemistry.** The solver runs only on a file whose exact content was
  approved, a result needs a recorded identity verdict, the coordinator cannot run specialist steps (exit 3).
  Plausibility is judged by the agents; a hard-coded plausibility check was rejected. Evidence: `docs/RUN-RECORD.md`.
- **Agent team with direct channels** (LSD engineer and devil's advocate; both to the NMR chemist), everything else
  through the coordinator. `claude -p` never forms a team, so unattended team runs drive an interactive session
  (`tests/case-benchmark/team_driver.py`); headless named helpers remain as fallback. *P*: `phases/107-…`.
- **Agents inherit the session's model.** A pinned or overridden subagent model silently ran specialists on another
  model and caused failures that no skill edit could fix. Model ids are recorded per run.
- **The run record is the source of truth for a run**, not an agent's narrative. Evidence: `docs/RUN-RECORD.md`.
- **Command line only.** The MCP server was removed (v2.0): one interface to maintain and test.
- **CASE never dereplicates.** `/ailsa:dereplicate` is a separate command, so a CASE result is always derived from
  the spectra.
- **Two maintained skills, one frozen.** `ailsa` for frontier models, `ailsa-lite` for small open-weight models, tags
  `paper-skill-v1/v2` as measured for the published benchmark. Evidence: `docs/SKILLS.md`.
- **Neutral wording in the skill** (0.3.6): no compound names, classes or biosynthesis arguments. A guessed class
  steers search and ranking towards the familiar structure. The former "natural product likelihood" check is gone.
  The effect has not been measured. Evidence: skill changelog.
- **Name.** The project was called lucy-ng until 2026; "Lucy" was the author's earlier structure generator and a
  competitor of LSD, on which this project is built. Living documents say AILSA; history and result folders keep the
  old name, and the GitHub name `lucy-ng` must not be reused (it would break the redirect).

## LSD

- **Native commands only**: `SYME` and `DEFF NOT` do not exist in LSD. Equivalence is written with BOND/COSY, ring
  exclusion with `DEFF F`/one `FEXP` line. Guarded by `ailsa lsd validate`.
- <a id="form"></a>**`FORM` is written as a comment** (`; FORM C13H18O2`). LSD does not ignore the command: LSD 3.4.9 and
  3.5.3 stop with `error 102 … Unknown command name: FORM`, return code 255 and no solution. Guard:
  `tests/test_lsd_form_tolerance.py`.
- **Path lengths follow LSD, not the intuitive reading** (measured with 3.5.3): an HMBC range above 3 bonds is
  silently capped at 3 without an ELIM exception; with ELIM each atom pair beyond the limit uses one exception, HMBC
  and COSY on the same pair together; a COSY line is a fixed bond and is never eliminated. Checks `path-lengths` and
  `elim-budget`, real-LSD tests in `tests/test_lsd_runner.py`.
- **4J couplings: escalate ELIM (1, 2, 3) after all HMBC lines are in; no statistics.** Predicting 4J from HOSE pair
  distances (v7.0) flagged nearly everything, because most atom pairs in any molecule are five or more bonds apart; 3.78
  million table entries were built before a small calibration showed it. Reverted. *P*: `RETROSPECTIVE.md`.
- **pyLSD orchestration is deprecated** in favour of ELIM escalation; `ailsa pylsd run` only warns. *P*: `phases/80-…`.
- **An uncertain inference never becomes a hard constraint.** Statistics advise; spectra (DEPT, HSQC, HMBC) always
  win. An aromatic ring has to emerge from the constraints instead of being drawn in.
- **Search every viable multiplicity family** before accepting a result; a good shift match does not show that the
  right family was searched. Evidence: `references/multiplicity-ambiguity.md` in the skill.

## Shifts, ranking and data

- **HOSE codes without explicit hydrogens**, in generation and prediction alike. Mixing the two makes every lookup
  fail.
- **shiftpred replaces the earlier predicted COCONUT shifts.** Licence-clean, and better in the project's own ranking
  test: rank 1 in 148 instead of 139 of 202 runs. The skill ranks with the accurate tier, atom by atom, ordered by the
  posterior; there is no fixed ppm cutoff. Evidence: `docs/BENCHMARK.md`.
- **Rejected 13C sources:** CSP5 (no gain over the shifts in use, needs 3D structures), NMRNet++ (depends on the 3D
  recipe: olefinic CH of prenyl groups about 100 ppm off with a standard one), measured shifts from NMRexp (cover 0.9 %
  of COCONUT). 13C prediction here needs no 3D coordinates.
- **COCONUT 2.0 of December 2026 is the structure source, cleaned**: 21,078 entries removed as flagged non-natural
  products or damaged. An organism link in COCONUT is no evidence for a natural product and saves no entry. Evidence:
  `docs/COCONUT-CLEANING.md`.
- **COCONUT is cited only with Chandrasekhar et al. 2025** (doi:10.1093/nar/gkae1063); it was rewritten since the older
  publications. Exact wording and check: `scripts/coconut_credit.py`.
- **Changes to detection tables are measured offline** (log loss, comparison of the constraints agents would get);
  a full agent benchmark is not justified for them.
- **Peak thresholds are relative to noise**, not to the strongest peak; otherwise quaternary carbons and weak
  ring-diagnostic HMBC peaks disappear.
- **No sample-specific reference values in library code.** Shifts guessed by an agent for one unsolved sample were once
  labelled "ground truth" and became a default in the NUS quality check, which then judged every other compound by them.
  Without DEPT the check now says "not checkable". Ask who produced a reference before using it.

## Input formats

- **NUS reconstruction uses NMRPipe + SMILE**, found at run time, never a package dependency. On the macOS arm64
  development host SMILE aborts with about 6 GB "Cannot allocate memory" whatever the settings, so the pipeline has not been
  validated end to end; a second backend (hmsIST or mddnmr) is the open route. Evidence: `docs/NUS-PORTABILITY.md`.
- **JCAMP-DX input is the way around it**: a pure-Python 1D/2D reader for spectra processed elsewhere, with a real
  file as test fixture. Tests with mocked tools had passed while the real tool chain was broken.

## Benchmark and evaluation

- **Count against the structures deposited at nmrXiv.** The seven later-corrected answers are reported only as an
  addendum. Evidence: `docs/BENCHMARK.md`.
- **The published benchmark measured a restricted configuration**: no agent team, no statistical detection. Say so
  wherever the figures appear. The reworked system was measured on a fixed 25-dataset sample against a bar set in
  advance (38 of 50 against 20). Model, skill and database changed together, so no part of the gain can be assigned.
- **Mixed skill states in the campaign were accepted** on cost grounds; the table in `docs/BENCHMARK.md` states them.
- **Large molecules fail in generation, not in ranking**: the true structure is mostly absent from LSD's candidates, so
  better ranking cannot recover it. A second structure generator is the open idea.
- **A small open-weight model could not run the full workflow** (three development datasets, none solved in 6 h each);
  the lean skill stays available (`docs/AILSA-LITE.md`). *P*: `STATE.md`.
- **Grading is separate from solving** and never uses the run's own claim; answer keys never lie on the compute host.

## Interface

- **The old web dashboard was removed** and a new interface is to be built from scratch on the run record: local,
  single user, read-only. So far `tools/run-viewer/` shows finished runs; live view and packaging are missing.
