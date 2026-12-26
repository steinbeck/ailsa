# AILSA

*AI + LSD + Agents*: language-model agents determine the structure of an unknown organic compound from its NMR
spectra (CASE), built on Jean-Marc Nuzillard's LSD solver. This repository is the Python package `ailsa`, its command
line and the skill. It is **public** (`steinbeck/ailsa`).

This file is for working **on** the repository. CASE runs start in data folders and never read it; everything the
agents need belongs in `src/ailsa/skills/`.

**Read next:** `STAND.md` (current state and open points; local file, git-ignored) and `docs/ENTSCHEIDUNGEN.md` (what was
decided or rejected, and why; read it before reopening a question). A task is a goal plus a check; plan the way yourself.

## Commands

```bash
scripts/check.sh          # the check: small LSD example plus core tests (LSD, prediction, ranking, skills), under a minute
scripts/check.sh --full   # the whole suite; minutes long, so run it on a compute host
ruff check src tests      # has a known backlog; add nothing new
mypy src/ailsa            # strict; numpy/rdkit stubs may stop it in current environments
uv build                  # wheel and sdist
ailsa check               # are LSD, outlsd, reference database, predictor and skill ready?
```

Setup, LSD, the reference database (`ailsa database download`) and NMRPipe: `docs/INSTALLATION.md`;
what NUS reconstruction needs per platform: `docs/NUS-PORTABILITY.md`. A fresh clone needs the test environment
and the pre-commit hook (same document, Option 3). Record every release in `CHANGELOG.md`.

`check.sh` skips everything else, for example `tests/record/`, `tests/nus/`, `tests/readers/` and the benchmark
harness: also run the tests of what you changed.

## Layout

```
src/ailsa/
  readers/ processing/ analysis/ nus/   spectra in (Bruker, JCAMP-DX), peak picking, NUS reconstruction
  detection/ fragments/                 statistics and fragment search as hints for the agents
  lsd/ ranking/ prediction/             LSD input checks and runs, 13C prediction, candidate ranking
  dereplication/ database/              reference database (never used to solve a CASE run)
  record/ spectra/                      run record, launcher, hooks, budget (docs/RUN-RECORD.md)
  skills/ailsa/ skills/ailsa-lite/      the skills: commands, agents, references, own changelogs
  cli/                                  `ailsa …`; see `ailsa --help`
tests/                                  pytest; tests/case-benchmark/ = blind benchmark harness and grader
scripts/uat_watchdog.py                 starts benchmark series on the compute host
tools/run-viewer/                       web page from a finished run
docs/                                   ARCHITECTURE, SKILLS, BENCHMARK, RUN-RECORD, USER_GUIDE, …
docs/infographics/                      slide deck: edit build.py, never deck.html (see its README)
```

The project page is the branch `gh-pages`; its figures come from `docs/site/`.

## Rules

- **Never push without the owner's explicit yes.**
- **No identities of test datasets in tracked files, commits or examples** (names, SMILES, InChIKeys), except those already
  public in `docs/infographics/`. Answer keys stay outside the repository and off the compute host. Nothing unpublished
  about manuscripts or collaborators either.
- **HOSE codes: never call `AddHs()`** before generating or predicting. `Chem.MolFromSmiles(...)` or
  `MolFromMolBlock(..., removeHs=True)`, otherwise every lookup fails. (Drawing code may add hydrogens.)
- **Atom indices:** COCONUT `CNMR_SHIFTS` and LSD count from 1, RDKit from 0.
- **Tools report, agents decide.** No chemistry decisions in Python (`docs/SKILLS.md`).
- **Skill changes:** update the skill's version and changelog and regenerate `tests/skill_files.sha256` in the same commit
  (command in `tests/test_skill_files_unchanged.py`). `commands/case.md` is limited to 495 lines. Agents load a changed skill
  only in a new session. With a linked install a change is live at once: never touch a checkout that runs are using.
- **LSD behaviour is measured, not assumed.** Test against the real binary first; the pitfalls so far are in
  `docs/ENTSCHEIDUNGEN.md`.
- **Reference data texts** carry a fixed credit; check with `python scripts/coconut_credit.py check --group docs`.
- **Benchmark figures** change in `docs/BENCHMARK.md` first, then README and slide deck.

## Traps

- Two LSD versions on one machine: `command -v lsd LSD` must show 3.5.3 for both. The solver is started as `lsd`, while
  `ailsa check` and some tests look for `LSD`; on Linux these are two files. Long-lived shells keep an old PATH.
- `LSD` without arguments waits for input. In zsh `$VAR` is not split into words.
- Do not mix files from `tests/` and `tests/record/` in one pytest call; the record fixtures go missing.
- The editable install points at one `src/`. In a git worktree set `PYTHONPATH=<worktree>/src`.
- `claude -p` forms no agent team; use the team route of the benchmark harness.
- Several ranking processes on the same cores slow each other down about ninefold; give each run its own cores.
- A test that cannot fail is worse than none: see it fail on the old code first. Passing unit tests do not replace a blind
  run on real spectra.

## Reference database

SQLite, about 4.6 GB, version 6 at figshare ([10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554)):
1,113,527 compounds and 7,971,325 HOSE statistics, used for dereplication, detection hints and the HOSE predictor. The
33,344 NMRShiftDB compounds carry experimental shifts.
COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Versions 1–5 used the structures of an earlier COCONUT release; versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449).
