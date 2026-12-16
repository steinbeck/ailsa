# AILSA

*AI + LSD + Agents* — AI-agent computer-assisted structure elucidation (CASE) for organic natural products from NMR, built on Jean-Marc Nuzillard's LSD solver. This repository is the Python package.

> **Scope of this file:** developer/maintainer context for working **inside this repo** — it is the project memory loaded when you open Claude Code in the AILSA repo. It is **not** loaded during a CASE run (those run from NMR data directories outside this repo, so only `~/.claude/CLAUDE.md` and any CLAUDE.md in the data tree apply there). The CASE workflow itself — coordinator, team agents, references — lives in `src/ailsa/skills/` (see *CASE skill location* below). Do **not** put operational/skill instructions here; they belong with the skill.

---

## Developer Reference

### Commands

```bash
pytest                    # run tests
pytest --cov=ailsa        # with coverage
mypy src/ailsa            # type checking (strict mode)
ruff check src tests      # linting
uv build                  # build wheel and sdist (hatchling backend)
```

The root `CHANGELOG.md` records each package release (Keep a Changelog); add an entry with every release.

### Local prerequisites

Needed to run the full test suite and the dereplication/prediction paths locally:

- **LSD solver** — `ailsa lsd check` must report both `LSD` and `outlsd` on PATH. Download from http://eos.univ-reims.fr/LSD/, extract, add the `bin/` directory to PATH.
- **Reference database** — `ailsa database download` fetches the pre-built SQLite DB (~1.16 GB compressed → ~4.6 GB; figshare version 6, md5-verified) to `data/reference/ailsa-derep.db`. Verify with `ailsa database info`. See *Database Reference* below.
- **NMRPipe + SMILE** — `ailsa nus check` must report the backend `available` (and the new platform section clear of critical issues). Install NMRPipe (native `mac11_arm64`/Linux build) **and** the separate SMILE companion plugin (`plugin.smile.tZ`) from https://www.ibbr.umd.edu/nmrpipe/install, source its environment script, add `bin/` to PATH. See `docs/NUS-PORTABILITY.md` for the full per-platform matrix (macOS-arm64-native / Linux-native / Windows-WSL2-gap).

### Project structure

```
src/ailsa/
├── models/          # Pydantic v2 data models (Spectrum1D/2D, Peak1D, …)
├── readers/         # NMR file readers (BrukerReader)
├── processing/      # peak picking, signal processing
├── detection/       # statistical detection (hybridisation, neighbours, HHB)
├── analysis/        # symmetry / signal-grouping analysis
├── dereplication/   # formula-indexed compound DB matching
├── prediction/      # HOSE-code 13C shift prediction
├── ranking/         # candidate solution ranking
├── lsd/             # LSD solver integration
├── fragments/       # bundled LSD fragment / ring-exclusion filter files
├── record/          # run record: workspace, event log, manifest, hooks, launcher
├── spectra/         # spectra view products for display
├── skills/          # CASE skills as package data: frontier `ailsa/`, lean `ailsa-lite/` — see below
├── cli/             # ailsa Click CLI (all subcommands; --format json on all but setup commands and visualize)
└── …                # database, visualization, nmrxiv, solvers, data
tests/               # pytest suite
tools/run-viewer/    # run viewer: builds a self-contained web page from a run record (`ailsa-view`); see its README
data/                # local test NMR datasets (Bruker format)
.planning/           # GSD planning files (PROJECT.md, ROADMAP.md, STATE.md, phases/)
docs/                # human docs (ARCHITECTURE, USER_GUIDE, …); docs/infographics/ = editable project slide deck (regenerate via build.py — see its README)
```

The package exposes an `ailsa` CLI; every subcommand supports `--format json` except the setup commands (`database …`, `lsd check`, `fragment build`/`info`, `predict build-table`) and `visualize`, which print text. Command and flag definitions live in `src/ailsa/cli/` — use `ailsa --help` rather than duplicating a command catalogue here.

### Critical Architecture Decisions

#### HOSE Codes: NO Explicit Hydrogens

**All HOSE code operations MUST use molecules WITHOUT explicit hydrogens.**

This is critical for consistency between database generation and prediction. Using inconsistent hydrogen handling causes 100% prediction failures.

| Operation | Correct Approach |
|-----------|------------------|
| Database generation | Read SDF → do NOT call `AddHs()` → generate HOSE |
| Prediction from SMILES | `MolFromSmiles()` (implicit H) → generate HOSE |
| Prediction from MOL | `MolFromMolBlock(removeHs=True)` → generate HOSE |

```python
# CORRECT - no explicit H
mol = Chem.MolFromSmiles("CCO")  # 3 atoms
hose = generate_for_atom(mol, 0, radius=1)  # "C-4;C(//)"

# WRONG - causes mismatch
mol = Chem.AddHs(Chem.MolFromSmiles("CCO"))  # 9 atoms
hose = generate_for_atom(mol, 0, radius=1)  # "C-4;HHHC(//)" - WON'T MATCH!
```

#### COCONUT Atom Indices: 1-Based

COCONUT SDF files use **1-based** atom indices in the `CNMR_SHIFTS` field. When parsing, convert to 0-based for RDKit:

```python
atom_idx_0based = int(atom_idx_from_coconut) - 1
```

---

## Database Reference

The pre-built SQLite database powers **both** dereplication (formula-indexed compound lookup) and 13C prediction (HOSE-based shift calculation):

| Property | Value |
|----------|-------|
| **DOI** | [10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554) |
| **Compounds** | 1,113,527 (COCONUT 1,080,183: 1,075,213 with shiftpred-predicted 13C shifts, 4,970 without (4,764 over 120 heavy atoms, 206 without carbon) + NMRShiftDB 33,344 with experimental 13C shifts) |
| **COCONUT sources** | COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Versions 1–5 used the structures of an earlier COCONUT release; versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449). |
| **HOSE Statistics** | 7,971,325 entries, rebuilt from the shiftpred values (shipped variant: all values, recorded in schema_meta `hose_stats_variant`) |
| **Standalone shift dataset** | doi:[10.5281/zenodo.24872451](https://doi.org/10.5281/zenodo.24872451) (concept DOI for all versions; version 2.0, doi:[10.5281/zenodo.24927199](https://doi.org/10.5281/zenodo.24927199), includes the removal list; version 1: doi:[10.5281/zenodo.24872452](https://doi.org/10.5281/zenodo.24872452)) (CC BY 4.0) |
| **Formulas** | 100,153 unique |
| **Size** | ~1.16 GB download, ~4.6 GB uncompressed (version 6, 2026-12-06: COCONUT structures from the COCONUT 2.0 December 2026 release, cleaned (14,143 entries removed as flagged not natural products per the COCONUT issues, 6,935 damaged; table `coconut_removed`, see `docs/COCONUT-CLEANING.md`), shifts recomputed with shiftpred 1.2.0 (accurate tier), statistics and bond pairs (38,145 rows) rebuilt; version 5, 2026-12-04: COCONUT v5 structures, shiftpred 1.2.0 shifts with sigma and status per shift; version 4 added hybridisation/neighbour/ring counts per HOSE code and the bond-pair table) |

Every text that describes this database (README, `docs/`, the deck, the figshare/Zenodo metadata in `scripts/`) carries the current credit (COCONUT structures: COCONUT 2.0, December 2026 release, Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063, with the public dump URL and the licence as stated by COCONUT; COCONUT 13C shifts predicted with shiftpred 1.2.0, not measured) and the version-history sentence (versions 1–5 used the structures of an earlier COCONUT release; versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard, doi:10.5281/zenodo.6561449) — keep both when editing them. COCONUT is always cited with the NAR paper (Chandrasekhar et al., 2025) and nothing else: the publications about the old COCONUT release are not cited anywhere, because COCONUT was completely rewritten and re-curated since (owner, 2026-12-07); `check` fails on them. The module `scripts/coconut_credit.py` holds the exact sentences once: `python scripts/coconut_credit.py check --group docs` verifies every listed file, and `set-licence cc0|cc-by-4.0` switches the licence wording in all of them. Never name him as the source of the COCONUT structures (his credit as the author of LSD is separate and stays).

---

## CASE skill location (maintenance pointer — not documented here)

The autonomous CASE workflow lives in `src/ailsa/skills/ailsa/` (the lean variant is `src/ailsa/skills/ailsa-lite/`):

- `commands/` — the `/ailsa:*` commands: coordinator `case.md`, plus `dereplicate`/`predict`/`sanitise`/`status`/routing.
- `agents/` — the five `ailsa-*` agents: the specialists that coordinate with each other (`ailsa-nmr-chemist`, `ailsa-lsd-engineer`, `ailsa-solution-analyst`, `ailsa-devils-advocate`) and `ailsa-diagnostic` (escalation only).
- `references/` — one-level references, one shared LSD reference; plus `INDEX.md`. The skill's own changelog is `src/ailsa/skills/ailsa/CHANGELOG.md` (skill root, not under `references/`).

Install with `ailsa skill install ailsa --target claude --link` on the maintainer machines. `tests/test_skill_frontier.py` and `tests/test_skill_files_unchanged.py` guard the files (regenerate `tests/skill_files.sha256` in the same commit as a text change).

Edit those files to change CASE behaviour. A **fresh Claude Code session** is required to reload edited agents/commands. All operational and domain-strategy knowledge belongs there — keep this CLAUDE.md free of it.

---

## Infographic deck (keep in sync at milestone close)

`docs/infographics/` holds the project slide deck (8× 16:9, for talking to colleagues). It bakes in **project facts** — the CASE1–9 example structures + solved status, the agent roster, the benchmark figures (copied from `docs/BENCHMARK.md`), and the headline numbers (DB size, HOSE/fragment counts, test count).

**Recurring maintenance:** when those facts change — most commonly at **milestone close** (`/gsd-complete-milestone`), or when a CASE test result flips solved↔partial — refresh the deck so it does not go stale:

1. Update the ground truth first in its source (`.planning/CASE-DATASET-IDENTITIES.md`, `PROJECT.md`, `STATE.md`, `docs/BENCHMARK.md`).
2. Mirror the changed values into `docs/infographics/build.py` (and `gen_structures.py` if a molecule changed).
3. Rebuild: `cd docs/infographics && python build.py` (+ optional PDF export to `ailsa-infographics.pdf` — see its `README.md`).

The deck is generated: **edit `build.py`, never `deck.html`.** Full build/edit instructions live in `docs/infographics/README.md`.
