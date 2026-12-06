# Headless CASE Host Bootstrap

Authoritative, end-to-end guide to provision a **fresh headless server** so it can
run the full autonomous CASE skill `/ailsa:case` — not just the `ailsa` CLI. This is
the canonical "what does a CASE-capable host need" reference; the per-package
details live in [INSTALLATION.md](INSTALLATION.md).

A CASE run needs **five** things present together. Missing any one makes
`/ailsa:case` fail at its prerequisite gate:

1. A compatible **Python** (3.11/3.12 — **not** 3.13/3.14) + the `ailsa` package
2. The **LSD solver** (`LSD` + `outlsd`) on `PATH`
3. The **reference DB** (`ailsa database download` → `data/reference/ailsa-derep.db`)
4. The **CASE skill**: the `/ailsa:*` commands and the four specialist agents, installed into `~/.claude` with `ailsa skill install ailsa --target claude --link`
5. `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` in the environment — the agent team
   requires Claude Code's agent-team feature, which this flag enables

> A one-shot installer that performs steps 1–5 lives at
> [`scripts/bootstrap_case_host.sh`](../scripts/bootstrap_case_host.sh). This document
> explains each step so the script can be audited and steps can be run by hand. The
> installer script is being brought in line with these names; where it differs, this
> document is authoritative.

---

## 0. Prerequisites already on the host

- `git`, `tmux`, a recent **Claude Code** CLI (`claude --version`), and GSD installed in `~/.claude`.
- Outbound network to GitHub, Figshare (the DB), and `http://eos.univ-reims.fr/LSD/` (the solver).

## 1. Python — avoid 3.13/3.14

RDKit / nmrglue / numpy wheels lag the newest CPython. A bare host whose only
`python3` is 3.13+ **will fail** to install the deps. Use a pinned 3.12 via `uv`
(preferred — the repo ships a `uv.lock`) or `pyenv`.

```bash
git clone https://github.com/steinbeck/ailsa.git
cd ailsa

# Preferred: uv (reproducible from uv.lock, brings its own Python 3.12)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
uv sync                       # creates .venv from uv.lock
source .venv/bin/activate

# Alternative: pyenv + venv
# pyenv install 3.12.8 && pyenv local 3.12.8
# python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
```

### 13C prediction dependency (required for CASE ranking)

`hose-code-generator` has a broken test dep on 3.12+; install it without deps:

```bash
uv pip install "git+https://github.com/Ratsemaat/HOSE_code_generator.git" --no-deps
# (or: pip install ... --no-deps  in a plain venv)
```

### Shift predictor: shiftpred (required for prediction and ranking)

Prediction and ranking use shiftpred 1.2.0, pinned to its git tag. The default fast tier
needs only numpy:

```bash
uv pip install "shiftpred[rdkit] @ git+https://github.com/steinbeck/shiftpred@v1.2.0"
# (or the same requirement with pip in a plain venv)
```

The optional accurate tier needs torch; on Linux take the CPU build:

```bash
uv pip install torch --index-url https://download.pytorch.org/whl/cpu
```

`--backend shiftpred-fast` (default), `--backend shiftpred-accurate` and `--backend hose`
select the predictor. There is no silent fallback: if shiftpred is missing, the command
stops with a message and a fix line. `ailsa check` reports two items: `shiftpred`
(required) and `shiftpred-accurate` (optional, WARN only).

### Expose `ailsa` on PATH (required for CASE runs)

A CASE run starts from an NMR **data dir outside this repo**, with the venv **not
activated** — so `ailsa` must be on PATH without activation. Symlink the venv
console-script into `~/.local/bin` (on PATH by default on Linux; the script has an
absolute shebang, so no activation is needed):

```bash
mkdir -p ~/.local/bin
ln -sfn "$PWD/.venv/bin/ailsa" ~/.local/bin/ailsa
```

## 2. LSD solver (`LSD` + `outlsd`)

The solver is an **external** download (not on PyPI). `outlsd` (SMILES conversion) is
required for ranking — without it CASE cannot produce rankable solutions.

```bash
mkdir -p ~/opt && cd ~/opt
# Fetch the current LSD release from http://eos.univ-reims.fr/LSD/ (version may differ)
# e.g.:  wget http://eos.univ-reims.fr/LSD/LSD-3.5.3.tar.gz && tar -xzf LSD-3.5.3.tar.gz
cd LSD-*/ && make 2>/dev/null || true
# put BOTH binaries on PATH (persist in the shell profile):
echo 'export PATH="$HOME/opt/'"$(basename "$PWD")"'/bin:$PATH"' >> ~/.bashrc
export PATH="$PWD/bin:$PATH"
```

Verify (this is the gate — fix until both report available):

```bash
ailsa lsd check        # must show: LSD available + outlsd available (fails without outlsd)
```

The overall readiness step is `ailsa check` (§6): it must exit 0 before a host runs CASE.

The `~/.bashrc` PATH entry above only applies to **interactive** shells; CASE runs in
non-interactive ones. Mirror the binaries into `~/.local/bin` so they're found from any
data dir:

```bash
for b in lsd outlsd genpos mol2ab; do ln -sfn "$(command -v "$b")" ~/.local/bin/$b; done
```

## 3. Reference database (pre-built SQLite)

CASE ranking + dereplication use one pre-built SQLite DB (~1.16 GB download → ~4.6 GB),
NOT raw SD files. Fetch it with the CLI (Figshare, DOI 10.6084/m9.figshare.31073554):

```bash
mkdir -p data/reference
ailsa database download
ailsa database info   # sanity-check row counts and schema version
```

The download resolves the latest file through the public figshare API and checks the
archive's md5 against figshare's checksum before extracting; a mismatch aborts without
extracting anything.

The 13C shifts of 1,075,213 of the 1,080,183 COCONUT natural products are predicted, not measured (the 4,970 compounds without shifts are 4,764 with more than 120 heavy atoms and 206 without carbon); the 33,344 NMRShiftDB compounds carry experimental 13C shifts. COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured. Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449).

Statistical detection (`ailsa detect …`) needs the full reference database with the
**current schema**. Check the "Schema version" line of `ailsa database info` on the
host — a database on an older schema leaves the detection commands without usable
data, even though prediction and ranking still work from the same file.

`DatabaseFinder` only finds `data/reference/ailsa-derep.db` when the CWD is the repo.
A CASE run starts from a data dir, so link the DB into `~/.local/share/ailsa/`, which
`DatabaseFinder` searches from any working directory. **Without this, CASE silently
has no reference DB for dereplication and detection data.** Prediction and ranking use
shiftpred (section 1, "Shift predictor"); without it they stop with a message and a fix line, never a silent
fallback. The HOSE tables (reference DB or the bundled JSON) are used only with
`--backend hose`. `ailsa check` fails when no reference DB is found, so the gap does not go unnoticed:

```bash
mkdir -p ~/.local/share/ailsa
ln -sfn "$PWD/data/reference/ailsa-derep.db" ~/.local/share/ailsa/ailsa-derep.db
```

### Bond-pair statistics

A DB copy whose `bond_pair_stats` table is empty leaves `ailsa detect hhb` without data
(`ailsa check` reports `detection-hhb-data`). Fill it with:

```bash
ailsa database generate-bond-pairs --db <file>
```

This takes minutes over the 895k COCONUT compounds: run it on a compute host, on a
**copy** of the DB, verify with `ailsa detect hhb`, then swap the copy into place.

### Fragment database

The fragment database (`ailsa-fragments.db`) has **no public download**. Copy the file from
a maintainer host, or rebuild it with `ailsa fragment build` (takes hours; compute host).
Place it at `~/.local/share/ailsa/ailsa-fragments.db` or set `LUCY_FRAGMENTS_DATABASE` to its
path; a variable that is set but points at no file fails loudly instead of falling back.
`ailsa fragment search` requires `--formula` and returns only fragments smaller than the
molecule.

## 4. Install the CASE skill (commands + agents) into `~/.claude`

The skill is the `/ailsa:*` **commands** PLUS the **CASE team agents**, shipped as package
data in `src/ailsa/skills/ailsa/`. Install it with the CLI, linked so edits stay in sync
(mirrors the dev-machine setup); drop `--link` for a frozen copy.

```bash
ailsa skill install ailsa --target claude --link
```

Agents linked: `ailsa-nmr-chemist`, `ailsa-lsd-engineer`, `ailsa-solution-analyst`,
`ailsa-devils-advocate` (the four-specialist team) + `ailsa-diagnostic` (escalation).

> **Blind-UAT hygiene (read if this host runs blind benchmarks):** install only the packaged
> skill. Keep any ground-truth/answer-key manifest and compound-identity auto-memory **off the
> run path** — never in this host's `~/.claude` or in a CASE data directory a blind instance
> reads.

## 5. Enable agent teams

The CASE agent team — a coordinator plus four specialists that coordinate with each
other — is built on Claude Code's agent-team feature. This flag is a requirement of
the team design, not an optional toggle; `/ailsa:case` also checks it before it
starts:

```bash
echo 'export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1' >> ~/.bashrc
export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1
```

Unattended runs (`claude -p`, as on a benchmark host) do not form a team even with
the flag set — the coordinator then runs the specialists one at a time, the
restricted configuration in which the published benchmark was measured (see
[BENCHMARK.md#how-a-benchmark-run-executes](BENCHMARK.md#how-a-benchmark-run-executes)).

## 6. Verify the full CASE prerequisite chain

These are exactly the gates `case.md` checks at startup — all four must pass:

```bash
echo "$CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"           # -> 1
ailsa --version                                         # CLI installed
ailsa lsd check                                         # LSD + outlsd available
ailsa predict c13 "CCO" --format json | head -1         # DB + hosegen working
```

Then the one-stop readiness check, which must **exit 0**:

```bash
ailsa check            # add --format json for machine-readable output
```

Each line is OK, WARN or FAIL; only FAIL changes the exit code. A FAIL names its fix:
`lsd`/`outlsd` missing means PATH (§2); `rdkit`/`hosegen`/`shiftpred` means the environment (§1);
`shiftpred-accurate` is only a WARN (optional torch tier);
`reference-db` means §3 (download, link into `~/.local/share/ailsa/`); a failing
`detection-*-data` line means an old-schema DB (re-download) or an empty `bond_pair_stats`
(`generate-bond-pairs`, §3); `fragment-db` means the fragment database section in §3;
`skill-installed` means rerun `ailsa skill install ailsa --target claude --link`.
`nmrpipe` is only a WARN (needed for NUS reconstruction only).

Then confirm they also work **from outside the repo** — a CASE run never starts in the
repo, so this is what actually exercises the `~/.local/bin` and `~/.local/share/ailsa`
symlinks from §1–§3:

```bash
( cd /tmp && ailsa --version && ailsa lsd check && ailsa predict c13 "CCO" --format json >/dev/null && echo "OK: discoverable from any dir" )
```

Then a **smoke CASE** on bundled test data (non-blind, just proves the pipeline):

```bash
cd data/Ibuprofen   # or any Bruker dir with the needed experiments
# In a fresh Claude Code session on the host:  /ailsa:case . C13H18O2
```

If the coordinator declares its result (`ailsa run status` shows a valid declaration), and `ailsa lsd check`/DB/prediction all
pass, the host is CASE-capable.

---

## Provisioning checklist (copy/paste)

- [ ] `git clone` the repo; `uv sync` with Python 3.12; activate `.venv`
- [ ] `hose-code-generator` installed `--no-deps`
- [ ] LSD + outlsd on PATH (`ailsa lsd check` green)
- [ ] `ailsa database download` → `data/reference/ailsa-derep.db` (`ailsa database info` ok)
- [ ] `ailsa database info` reports the current schema (needed for statistical detection)
- [ ] `bond_pair_stats` filled (`ailsa database generate-bond-pairs --db <copy>` if empty)
- [ ] fragment DB copied from a maintainer host (or `LUCY_FRAGMENTS_DATABASE` set)
- [ ] `ailsa check` exits 0 (also from outside the repo)
- [ ] **discoverability:** `ailsa` + LSD binaries symlinked into `~/.local/bin`, DB into `~/.local/share/ailsa/`
- [ ] skill installed (`ailsa skill install ailsa --target claude --link`) into `~/.claude`
- [ ] `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` persisted
- [ ] all four `case.md` prereq gates pass + a smoke CASE completes
- [ ] (blind hosts) answer-key manifest is OFF the run path

See also: [INSTALLATION.md](INSTALLATION.md) (package detail), [../CLAUDE.md](../CLAUDE.md)
(local-prerequisites + DB reference), [USER_GUIDE.md](USER_GUIDE.md).
