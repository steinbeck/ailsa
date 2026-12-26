# Installation Guide

This guide covers all installation options for AILSA.

## Table of Contents

- [Requirements](#requirements)
- [Quick Installation](#quick-installation)
- [Installation Options](#installation-options)
- [External Dependencies](#external-dependencies)
- [Reference Database](#reference-database)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)
- [Claude Code Skill Installation](#claude-code-skill-installation)

## Requirements

### Python Version

AILSA requires **Python 3.10 or higher**.

Check your Python version:
```bash
python3 --version
```

### System Dependencies

AILSA's Python dependencies will be installed automatically. The core dependencies are:

| Package | Version | Purpose |
|---------|---------|---------|
| nmrglue | >=0.12 | Bruker NMR file parsing |
| numpy | >=1.24 | Numerical operations |
| scipy | >=1.10 | Peak picking algorithms |
| pydantic | >=2.0 | Data model validation |
| rdkit | >=2023.0 | SD file parsing for databases |
| click | >=8.2 | CLI framework |
| tqdm | >=4.0 | Progress bars |
| jsonschema | >=4.18 | Schema checks of the run record |
| requests | >=2.28 | Downloads (reference database, nmrXiv) |
| shiftpred | ==1.2.0 | 13C shift prediction and ranking |

**Optional dependencies:**

| Package | Purpose | Notes |
|---------|---------|-------|
| hose-code-generator | HOSE codes (`--backend hose`, HOSE tables) | Installed by hand, see [13C Prediction](#13c-prediction) |

## Quick Installation

### From PyPI (Recommended)

```bash
pip install ailsa
```

### From GitHub (development head)

```bash
pip install "ailsa @ git+https://github.com/steinbeck/ailsa.git"
```

> **Note for macOS/zsh users**: Quotes are required when a package spec contains
> brackets (e.g. an extra like `ailsa[dev]`), because zsh interprets square brackets
> as glob patterns. Without quotes, you'll get a "no matches found" error.

### Full Installation (All Features)

```bash
pip install "ailsa[dev] @ git+https://github.com/steinbeck/ailsa.git"
```

## Installation Options

### Option 1: User Installation

Install for the current user only (no root required):

```bash
pip install --user "ailsa @ git+https://github.com/steinbeck/ailsa.git"
```

### Option 2: Virtual Environment (Recommended)

```bash
# Create virtual environment
python3 -m venv ailsa-env
source ailsa-env/bin/activate  # Linux/macOS
# or: ailsa-env\Scripts\activate  # Windows

# Install AILSA
pip install "ailsa @ git+https://github.com/steinbeck/ailsa.git"
```

### Option 3: Development Installation (For Contributors)

For contributing or modifying AILSA:

```bash
# Clone repository
git clone https://github.com/steinbeck/ailsa.git
cd ailsa

# Test environment in .venv: the versions of uv.lock, with pytest, ruff and mypy
uv sync --python 3.12 --extra dev --inexact      # --inexact keeps hosegen on a later sync
uv pip install --no-deps "git+https://github.com/Ratsemaat/HOSE_code_generator.git"

# Skill checks before every commit that touches the skills (once per clone)
ln -s ../../scripts/git-hooks/pre-commit .git/hooks/pre-commit

# Verify: small LSD example plus the core tests, under a minute (needs LSD, see below)
scripts/check.sh
```

`scripts/check.sh` takes the interpreter named in `PYTHON`, else the active environment, else
`~/.venvs/ailsa-pinned`, else `.venv` in the clone. It covers LSD, prediction, ranking and the skills;
run other tests, for example `tests/record/`, yourself, or everything with `scripts/check.sh --full`
(several minutes). For the accurate predictor tier add `--extra accurate`.

Without uv: `python3 -m venv .venv`, activate it, `pip install -e ".[dev]"`, then the same
`--no-deps` install with `pip`.

### Option 4: System-Wide Installation

```bash
sudo pip install "ailsa @ git+https://github.com/steinbeck/ailsa.git"
```

## 13C Prediction

`ailsa predict c13` and `ailsa lsd rank` use shiftpred, which is installed with `ailsa`. The
`hose-code-generator` package (`hosegen`) is needed only for `--backend hose` and for building HOSE
tables, but `ailsa check` reports it as missing (FAIL) until it is installed.

### hose-code-generator

The package is not on PyPI and is no dependency of `ailsa`, so install it by hand on every Python version.
On Python 3.12 and later its test dependency `xmlrunner` fails to install, so leave the dependencies out:

```bash
# After installing AILSA
pip install git+https://github.com/Ratsemaat/HOSE_code_generator.git --no-deps
```

`xmlrunner` is only needed for running hosegen's own tests, not for HOSE code generation.

### shiftpred (shift predictor)

Prediction and ranking use exactly shiftpred 1.2.0, a dependency of `ailsa` that pip takes from PyPI
(`uv` in a clone takes the git tag `v1.2.0`). The fast tier is the default and needs only numpy.

The optional accurate tier needs torch; on Linux use the CPU index:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
```

`ailsa predict c13 --backend shiftpred-fast|shiftpred-accurate|hose` selects the predictor
(`--solvent` sets the solvent); fast is the default and HOSE is used only on request.
There is no silent fallback: without shiftpred the command stops with a message and a fix
line. `ailsa check` has two items for it, `shiftpred` (required) and `shiftpred-accurate`
(optional, WARN only). shiftpred was trained on open measured data (nmrshiftdb2 and NMRexp).

### Checking Availability

You can check if HOSE code prediction is available:

```python
from ailsa.prediction import HOSEGEN_AVAILABLE
print(f"HOSE prediction available: {HOSEGEN_AVAILABLE}")
```

Or via CLI:
```bash
ailsa predict c13 "CCO" --backend hose  # shows an error if hosegen is not installed
```

## External Dependencies

### LSD Solver (Optional)

LSD (Logic for Structure Determination) is required for structure generation. It's optional for dereplication and analysis.

#### Download and Install

1. Download LSD from: http://eos.univ-reims.fr/LSD/
2. Extract the archive:
   ```bash
   tar -xzf LSD-3.5.3.tar.gz
   cd LSD-3.5.3
   ```
3. Compile (if needed):
   ```bash
   make
   ```
4. Add to PATH or copy to standard location:
   ```bash
   # Option A: Add to PATH
   export PATH="$PATH:$HOME/LSD-3.5.3"

   # Option B: Copy to ~/bin
   mkdir -p ~/bin
   cp lsd ~/bin/
   export PATH="$PATH:$HOME/bin"

   # Option C: Copy to system location
   sudo cp lsd /usr/local/bin/
   ```

#### Install outlsd (Recommended)

The `outlsd` program converts LSD solutions to SMILES format, which is required for solution ranking. It is distributed with LSD.

```bash
# Copy outlsd alongside lsd
cp outlsd ~/bin/
# or
sudo cp outlsd /usr/local/bin/
```

Without `outlsd`:
- LSD will still generate solutions
- But `ailsa lsd rank` cannot rank them (no SMILES available) — the command will skip all solutions

#### Verify LSD Installation

```bash
# Using CLI - shows both lsd and outlsd status (now fails without outlsd)
ailsa lsd check

# Or directly
which lsd
which outlsd
```

Expected output:
```
LSD: available
outlsd: available (SMILES conversion enabled)
```

## Reference Database

AILSA uses **one pre-built SQLite database** for BOTH dereplication and 13C
prediction (formula-indexed compound lookup + HOSE-based shift prediction). It is
required for the `dereplicate`, `predict c13`, and CASE-ranking paths. You do **not**
build it from raw SD files for a normal install — download the pre-built one:

```bash
mkdir -p data/reference
ailsa database download                 # ~1.16 GB -> ~4.6 GB
ailsa database info                      # verify row counts and schema version
ailsa check                              # overall readiness, must exit 0
```

The download resolves the latest file through the public figshare API and verifies the
archive's md5 against figshare's checksum before extracting. COCONUT structures: COCONUT 2.0,
December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025),
doi:[10.1093/nar/gkae1063](https://doi.org/10.1093/nar/gkae1063); https://coconut.naturalproducts.net,
full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql;
licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0
(accurate tier, https://github.com/steinbeck/shiftpred), not measured. Versions 1–5 used the
structures of an earlier COCONUT release;
versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard
(doi:[10.5281/zenodo.6561449](https://doi.org/10.5281/zenodo.6561449)).

`ailsa check` reports every prerequisite (LSD and outlsd, rdkit, hosegen, shiftpred and its
optional accurate tier, reference DB and its detection data, fragment DB, installed skill)
as OK, WARN or FAIL and exits non-zero on any FAIL. Prediction and ranking use shiftpred;
without it they stop with a message and a fix line. The HOSE tables (reference DB or the
bundled JSON) are used only with `--backend hose`. See [SERVER_BOOTSTRAP.md](SERVER_BOOTSTRAP.md) for what each
item means, the fragment database (no public download; `LUCY_FRAGMENTS_DATABASE`) and
`ailsa database generate-bond-pairs --db <file>` for DB copies with empty bond-pair statistics.

| Property | Value |
|----------|-------|
| Source | Figshare, DOI [10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554) |
| Default path | `data/reference/ailsa-derep.db` |
| Contents | 1,113,527 compounds (COCONUT: 1,075,213 with predicted 13C shifts, 4,970 without; NMRShiftDB: 33,344 with experimental 13C shifts), 8.0M HOSE statistics; 21,078 entries of the COCONUT release removed before the import ([COCONUT-CLEANING.md](COCONUT-CLEANING.md)) |
| Standalone shift dataset | doi:[10.5281/zenodo.24872451](https://doi.org/10.5281/zenodo.24872451) (concept DOI for all versions; version 2.0 includes the removal list) |
| COCONUT sources | COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Versions 1–5 used the structures of an earlier COCONUT release; versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449). |

Statistical detection (`ailsa detect …`, used by the NMR-chemist agent) needs the
full reference database with the **current schema**: with a database file on an
older schema, the detection commands return no usable data even though prediction
and ranking still work from the same file. `ailsa database info` prints a "Schema
version" line — check it after any download.

### Auto-Discovery

`DatabaseFinder` discovers `data/reference/ailsa-derep.db` automatically, including
from a CASE data directory outside the repo (it also checks
`~/ailsa/data/reference/ailsa-derep.db` and `~/.local/share/ailsa/ailsa-derep.db`).
Override explicitly with `--database`:

```bash
ailsa dereplicate c13 spectrum_path formula --database /path/to/ailsa-derep.db
```

> The raw COCONUT/NMRShiftDB SD files are only needed to **rebuild** the SQLite DB from
> source (a maintenance task) — not for running AILSA.
> The COCONUT SD file with the predicted 13C shifts comes from the Zenodo record credited in the table above.

## Verification

After installation, verify everything works:

### Check CLI Installation

```bash
# Should show help message
ailsa --help

# Check version
ailsa --version
```

### Run Tests

```bash
# In a clone with the test environment (Installation Options, Option 3)
scripts/check.sh          # quick: LSD example plus core tests, under a minute
scripts/check.sh --full   # the whole suite, several minutes
```

### Test with Sample Data

```bash
# Read a spectrum (if test data available)
ailsa read 1d data/Ibuprofen/2

# Pick peaks
ailsa pick 1d data/Ibuprofen/2
```

## Troubleshooting

### Import Errors

**Problem**: `ModuleNotFoundError: No module named 'ailsa'`

**Solution**:
```bash
# Ensure you're in the right environment
which python3
pip list | grep ailsa

# Reinstall if needed
pip install --force-reinstall ailsa
```

### RDKit Installation Issues

**Problem**: RDKit fails to install

**Solution**:
```bash
# Try conda instead
conda install -c conda-forge rdkit

# Or use mamba
mamba install rdkit
```

### LSD Not Found

**Problem**: `ailsa lsd check` says LSD is not available

**Solution**:
```bash
# Find LSD binary
find ~ -name "lsd" -type f 2>/dev/null

# Add to PATH
export PATH="$PATH:/path/to/lsd/directory"

# Verify
which lsd
```

### Database Loading Slow

**Problem**: Dereplication takes very long

**Solution**: Look at the first line of the output. "Using SD file" means that no SQLite database was found and the slow fallback reads an SD file. Run `ailsa database download`; the output then says "Using database".

### Memory Issues

**Problem**: Out of memory errors when dereplicating against an SD file

**Solution**: Use the SQLite database, which is queried by formula and not loaded. Without it, the small NMRShiftDB file of the repository works too:
```bash
ailsa dereplicate c13 spectrum formula --database data/reference/nmrshiftdb2withsignals.sd.gz
```

### HOSE Code Generator Issues (Python 3.12)

**Problem**: Installation fails with `xmlrunner` or `_TextTestResult` errors

```
ImportError: cannot import name '_TextTestResult' from 'unittest'
```

**Solution**: This is a known issue with Python 3.12. Install hosegen without its broken test dependency:

```bash
pip install git+https://github.com/Ratsemaat/HOSE_code_generator.git --no-deps
```

**Problem**: `hosegen package not installed` error with `--backend hose`

**Solution**: Install hosegen as shown above, or use the default backend, which does not need it.

## Claude Code Skill Installation

AILSA's Claude Code integration is the `/ailsa:*` **commands** plus the **CASE
agent team** that `/ailsa:case` starts: a coordinator and four specialists that
coordinate with each other. Both must be present, and an environment flag must
be set, or CASE fails at its prerequisite gate.

> For a fresh headless server set up to run CASE unattended, follow the
> end-to-end **[SERVER_BOOTSTRAP.md](SERVER_BOOTSTRAP.md)** guide (or run
> `scripts/bootstrap_case_host.sh`) — it does the steps below plus Python/LSD/DB.

### Install the commands and agents

The skill is package data of `ailsa`. The installer copies it:

```bash
ailsa skill install ailsa --target claude
```

Inside `~/.claude`, commands go to `commands/ailsa/`, the CASE team agents (required for
`/ailsa:case` to spawn its team) to `agents/`, and the references to `ailsa/references/`.
From a source checkout, `--link` makes symlinks instead, so edits stay in sync.

### Enable agent teams

The CASE agent team is built on Claude Code's agent-team feature. This is a
requirement of the team design, not an optional toggle — `/ailsa:case` checks the
flag before it starts:

```bash
echo 'export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1' >> ~/.bashrc   # or ~/.zshrc
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
```

Unattended runs (`claude -p`) do not form a team even with the flag set — the
coordinator then runs the specialists one at a time, which is the restricted
configuration the published benchmark measured (see
[BENCHMARK.md#how-a-benchmark-run-executes](BENCHMARK.md#how-a-benchmark-run-executes)).

### Verify

After restarting Claude Code, the commands are available:

```
/ailsa:case        /ailsa:dereplicate        /ailsa:predict
/ailsa:sanitise    /ailsa:status
```

### Available commands

| Command | Purpose |
|---------|---------|
| `/ailsa:case` | Full de novo structure elucidation (coordinator + four-specialist team) |
| `/ailsa:dereplicate` | Database matching only |
| `/ailsa:predict` | Predict 13C shifts for a SMILES |
| `/ailsa:sanitise` | Remove compound identity from datasets for blind CASE |
| `/ailsa:status` | Check environment readiness (ailsa/LSD/DB) |

### CASE team agents (in `~/.claude/agents/`)

| Agent | Role |
|-------|------|
| `ailsa-nmr-chemist` | Peak picking, statistical detection, spectral QA |
| `ailsa-lsd-engineer` | LSD constraint building + solver runs |
| `ailsa-solution-analyst` | Solution ranking + identity reporting |
| `ailsa-devils-advocate` | Pre-run validation + post-solution G-IDENT/G-MULT gates |
| `ailsa-diagnostic` | Deep LSD-failure diagnosis (escalation only) |

## Next Steps

After installation:

1. **Read the User Guide**: See [USER_GUIDE.md](USER_GUIDE.md) for detailed usage
2. **The CASE Agent Team**: See [../README.md#the-case-agent-team](../README.md#the-case-agent-team) for how the coordinator and specialists work together
3. **Explore the CLI**: Run `ailsa --help` to see all commands
4. **Try the examples**: See the Quick Start section in the main README
