# Phase 108: Foundation - Research

**Researched:** 2026-11-29
**Domain:** Python CLI tooling (click, sqlite3, RDKit) plus host operations on two machines (vitus = maintainer Mac, Sheldon = compute host); no new external packages
**Confidence:** HIGH for code paths and measured facts (read in the repo or measured on the hosts today); MEDIUM for the operations plan (nothing was executed, only probed); the remaining uncertainty is flagged in the Assumptions Log and Open Questions.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Fragment search (owner, 2026-11-29) — FOUND-03**
- **D-01:** Install the fragment DB on the compute host and keep fragment search in the
  workflow; whether it helps is measured in Phase 110 (most plausibly for large molecules, where
  structure generation is the known limit).
- **D-02:** Before it is used in blind runs, verify that a fragment can never amount to the whole
  molecule (otherwise fragment search is a hidden database lookup and a blind run is invalid).
  The check must be mechanical (e.g. fragment heavy-atom count strictly below the query's, or a
  hard cap) and must fail loudly; how exactly is for research/planning.

**Public database file (owner, 2026-11-29) — FOUND-01**
- **D-03:** Determine whether the public figshare file (DOI 10.6084/m9.figshare.31073554) is
  the outdated schema. If it is, publish the current DB as a **new version** of the same figshare
  item (DOI stays). No figshare token is stored: Claude prepares the file (compressed) and the
  record text (with the source credit, see CLAUDE.md § Database Reference); the owner uploads in
  the browser or creates a fresh personal token. This upload step is a human action.

### Claude's Discretion
- **Host alignment:** the Phase 107 parity check (`ailsa parity check --remote sheldon`)
  currently fails on 11 fields (record `parity-dbfix.json` in the private spike folder):
  fragment DB absent on Sheldon; LSD 3.4.9 on vitus vs 3.5.3 on Sheldon; click, numpy, pydantic,
  rdkit, scipy patch levels; Python 3.12.15 vs 3.12.12. Direction: vitus follows Sheldon's LSD
  3.5.3 (the benchmark version); libraries pinned to the same versions on both hosts. Phase goal
  includes a parity run with **no waivers** at the end, or every remaining difference named with
  a reason.
- **Detection data:** the statistical-detection table (`bond_pair_stats`) has 0 rows on BOTH
  hosts' current DB (schema 7), so "detection returns data" needs a (re)build, not just a copy —
  research how it was built, where it runs (Sheldon, never the Mac: one-minute rule) and how the
  result reaches both hosts and, per D-03, figshare.
- FOUND-02, FOUND-04, FOUND-05, FOUND-06: technical design.

### Folded Todos
- `.planning/todos/pending/2026-11-27-ailsa-status-db-relative-path.md` → FOUND-04
  (`/ailsa:status` must find the DB the same way the CLI does, not by a fixed relative path).
- `.planning/todos/pending/2026-11-24-2d-picker-indexerror-on-empty-spectrum.md` → foundation
  (a tool must report "no peaks" instead of crashing).
- `.planning/todos/pending/2026-06-30-ranking-tests-hardfail-without-hosegen.md` → foundation
  (tests that need an optional dependency skip cleanly instead of hard-failing).

### Deferred Ideas (OUT OF SCOPE)
- Team-driver robustness (`2026-11-29-team-driver-robustness.md`) — Phase 109.
- `2026-06-25-…-regiochemistry-enumeration-gap.md` — unrelated to this phase.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FOUND-01 | Compute host has the full current reference DB (detection returns data); known whether the public figshare file is outdated; re-upload per decision | Public file IS schema 3 (md5 identical to the local `lucy-ng-derep.db.zip`; DDL read from the archive: no `sp*_count` columns, no `bond_pair_stats`). Sheldon already has the schema-7 DB; `hybridisation`/`neighbours` already return data there; only `bond_pair_stats` (0 rows) is missing, and **no CLI command builds it** (see Q1/Q2). |
| FOUND-02 | `detect hhb` reports no data when its table is missing/empty | Bug reproduced on Sheldon today (`has_data: true`, empty lists). Fix point: `StatisticalDetector.detect_hhb` plus the silent `except OperationalError: return []` in `DatabaseManager.get_bond_pair_stats_by_formula`. |
| FOUND-03 | Fragment DB installed on compute host and used (D-01), with a mechanical loud guard (D-02) | Fragment DB inventory, the lookup gap on Sheldon (no env var, checkout not under `~/lucy-ng`), the unreliable stored `atom_count`, the single choke point `FragmentSearcher.search`. |
| FOUND-04 | Prerequisite check verifies every capability, stops with a clear message | Capability list enumerated from the skill text; proposed single command `ailsa check --format json`; silent bundled-table fallback of `predict c13` found. |
| FOUND-05 | DA structural checks as a CLI command | All shell snippets live in `references/validation-checks.md` and `references/inventory-validation.md` (not in the agent file); proposed `ailsa lsd validate`. |
| FOUND-06 | Sanitisation as a script with a loud final check (directory names included) | No code exists today (`sanitise.md` is a pure AI procedure). Design for `ailsa sanitise run/check`. |
</phase_requirements>

## Summary

Four of the six requirements are small, well-bounded code changes in a clean codebase (a one-function fix for `detect hhb`, a fragment-size guard in one function, a structural validator, a sanitise tool). The two risky parts are operational: (1) the `bond_pair_stats` table has a generator class (`BondPairStatsGenerator`, commit `a715df9`) that **no CLI command and no script ever calls**, so there is nothing to "re-run": a new `ailsa database generate-bond-pairs` command is needed, and the build belongs on Sheldon (measured: 20,001 SMILES parsed plus hetero-hetero extraction in 5.7 s on Sheldon, so about 5 to 15 minutes for 928,443 compounds [ASSUMED beyond the measured 20k sample]); (2) host alignment needs a new vitus environment and a LSD 3.5.3 build, both feasible (every Sheldon library pin exists on conda-forge `osx-64` for Python 3.12.12; LSD 3.5.3 is plain C with a Makefile and its 2.7 MB tarball sits on Sheldon).

Three facts change the plan relative to what CONTEXT.md assumes. First, the public figshare file is the schema-3 file (verified), **and a figshare "version 4" package already exists** in `~/Dropbox/AILSA-figshare-v4/` (zip md5 `53882e8a…`, text in `VERSION-TEXT.md`), but it holds the empty `bond_pair_stats` and its text claims `detect hhb` works; it must be rebuilt after the table is populated, and its text must be corrected. Second, the stored `atom_count` of fragment records is unreliable: about 29 % of fragment SMILES do not sanitise and then `atom_count` is the SMILES string length (measured: 581 of 2000 sampled rows, `over` 579, `under` 0), so the D-02 guard must count atoms from the SMILES, not trust the column; and the search has no knowledge of the query molecule's size at all (shifts only), so the guard needs a new mandatory `--formula` input. Third, the fragment DB cannot be found on Sheldon without help: `find_database` has no env-var tier and Sheldon's checkout is outside `~/lucy-ng`, plus a dangling `~/.lucy/lucy-ng-derep.db` link exists there since the checkout file was renamed on 2026-11-29.

**Primary recommendation:** Build the work in three waves: (1) independent code plans with synthetic-data tests (hhb fix plus `generate-bond-pairs`, fragment guard plus env var, `ailsa check`, `ailsa lsd validate`, `ailsa sanitise`, the two folded todos); (2) one plan that edits all hash-guarded skill text and regenerates `tests/skill_files.sha256` once; (3) an operations plan with human checkpoints (Sheldon build, vitus env pin and LSD 3.5.3 build, fragment DB install, parity run without waivers, figshare package for the owner's upload).

## Project Constraints (from CLAUDE.md)

- **HOSE codes: no explicit hydrogens** (hard invariant). Nothing in this phase builds HOSE stats; `generate-bond-pairs` must parse SMILES with `Chem.MolFromSmiles` (implicit H), as `BondPairStatsGenerator` already does. Never call `AddHs`.
- **Database credit:** every text describing the database carries the COCONUT source credit ("COCONUT 13C shifts: from J.-M. Nuzillard, Zenodo, doi:10.5281/zenodo.6561449, CC BY 4.0 — predicted, not measured"). `scripts/figshare_upload.py` (`METADATA["description"]`) and `scripts/zenodo_upload.py` carry it; `~/Dropbox/AILSA-figshare-v4/VERSION-TEXT.md` (the paragraph to append) does **not** repeat it, but the record description it appends to does. The new version paragraph is an addition to an existing description that has the credit; verify the final record text still shows it.
- **Public texts never name the commercial predictor's vendor** (memory, owner 2026-10-14). Do not write it in the record text, docs or tests.
- **The repo is PUBLIC:** no compound identities in tracked files. Sanitiser and fragment-guard tests must use synthetic names and synthetic SMILES generated in `tmp_path`.
- **Skill files are hash-guarded:** `tests/skill_files.sha256` must be regenerated in the same commit as any text change under `src/ailsa/skills/ailsa/` (command in Q10).
- **One-minute rule** (global CLAUDE.md): no job longer than a minute on vitus/laptop; the bond-pair build, zip creation, and full test suite run on Sheldon. Long transfers and env builds run in a herdr pane.
- **Subagents never push** (memory): every execution prompt says so; pushing the public repo needs the owner's OK (public repository).
- **Compute host gets code by git bundle plus fast-forward**, not by push.
- Quality commands: `pytest`, `mypy src/ailsa` (strict; baseline 121 errors in 33 files, Sheldon only), `ruff check src tests` (baseline 268).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Statistical detection (hybridisation/neighbours/hhb) | Database/Storage (tables in the reference DB) | Python library (`StatisticalDetector`) | Data lives in `hose_stats` and `bond_pair_stats`; the detector only aggregates. "No data" must be decided from the table state, not from the formula lookup. |
| Bond-pair table build | Compute host (Sheldon) job | CLI wrapper | Batch job over 928k compounds; one-minute rule. |
| DB distribution to vitus / figshare | Ops (scp/rsync, browser upload) | — | Human upload step (D-03). |
| Fragment size guard (D-02) | Library (`FragmentSearcher.search`) | CLI (`fragment search` makes `--formula` mandatory) | One choke point; the CLI is the only caller (grep over `src/`). |
| Prerequisite check | CLI (`ailsa check`) | Skill text (calls it, renders it) | A single deterministic command both `/ailsa:status` and the coordinator call; the agent must not re-implement checks in prose. |
| Structural LSD-file checks | Library (`ailsa.lsd.validate`) | CLI (`ailsa lsd validate`) | Deterministic text checks; the DA keeps only the judgement gates. |
| Sanitisation final check | Library + CLI (`ailsa sanitise check`) | AI step (discovers the names to scrub) | Name discovery is semantic (AI); proving absence is mechanical (script). |
| Host parity | Existing `ailsa parity` (Phase 107) | Ops | Already implemented; this phase only makes the hosts equal. |

## Standard Stack

### Core (all already in the project; no new packages)

| Library | Version (Sheldon = target; vitus now) | Purpose | Why Standard |
|---------|---------------------------------------|---------|--------------|
| click | 8.4.2 (vitus 8.5.0) | New CLI commands | Project CLI framework [VERIFIED: `importlib.metadata` on both hosts] |
| sqlite3 (stdlib) | — | Read-only capability probes, bond-pair insert | Existing `DatabaseManager` and `parity._connect_ro` pattern |
| RDKit | 2026.3.3 (vitus 2026.03.5) | `generate-bond-pairs`, fragment atom counting | Already the chemistry core [VERIFIED] |
| pydantic | 2.13.4 (vitus 2.12.5) | JSON result models | Project convention |
| nmrglue | 0.12 (both) | 2D picker fix touches `ng.peakpick.pick` | Existing [VERIFIED] |
| pytest | 9.1.1 on Sheldon (vitus 9.0.2) | Tests | Existing |

### Supporting
| Library | Purpose | When to Use |
|---------|---------|-------------|
| `hashlib`, `re`, `zipfile`, `os.walk` (stdlib) | Sanitise check, md5 for G7 | Standard library only; keeps `ailsa.sanitise` light for the startup-cost test |
| `jsonschema` (already a dependency) | Inventory validation already uses it | Reuse `_validate_and_parse_inventory` for inventory-related checks in `lsd validate` |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| New `ailsa check` | Extend `ailsa lsd check` and `ailsa database info` | Two commands plus agent glue = the current failure mode (agents improvise). One aggregate command is the point of FOUND-04. |
| `ailsa sanitise` in the package | `scripts/sanitise_dataset.py` | Requirement text says "script"; either works. The package CLI works on any host with ailsa installed and is testable like the rest. Planner may choose `scripts/` if the owner prefers; tests are the same. |
| Shipping the whole 4 GB DB to vitus | Ship only the `bond_pair_stats` rows (small), insert with sqlite | Much cheaper. See Operations Plan. |

**Installation:** none for the code. Host env (vitus), see Operations Plan:
```bash
export MAMBA_ROOT_PREFIX=~/opt/micromamba/root
~/opt/micromamba/bin/micromamba create -p ~/.venvs/ailsa-pinned -c conda-forge \
  python=3.12.12 rdkit=2026.03.3 numpy=2.5.0 scipy=1.18.0 pydantic=2.13.4 click=8.4.2
```
**Version verification:** every pin above was confirmed present on conda-forge `osx-64` with a `py312` build by `micromamba search --platform osx-64 --json` on 2026-11-29 (numpy 2.5.0 `py312h746d82c_0`, scipy 1.18.0 `py312h6309490_0`, rdkit 2026.03.3 `py312h57d3584_0`, pydantic 2.13.4 `pyhcf101f3_0`, click 8.4.2 `pyh6dadd2b_0`, python 3.12.12 `h74c2667_2_cpython`). Sheldon's versions come from `uv.lock` (rdkit 2026.3.3, numpy 2.5.0, scipy 1.18.0, pydantic 2.13.4, click 8.4.2, nmrglue 0.12 are the lock entries for its Python 3.12).

## Package Legitimacy Audit

No new external package is recommended in this phase, so there is nothing to slopcheck. All libraries above are existing dependencies declared in `pyproject.toml` and pinned in `uv.lock`; the conda-forge builds are the same upstream projects the vitus env already uses.

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| (none new) | — | — | — | — | not applicable | — |

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none
LSD 3.5.3 is not a package-registry install; it is a source tarball from the LSD author's site (Q8), reused from Sheldon (md5 below).

## Architecture Patterns

### System Architecture Diagram

```
                         Phase 108 data and check flow

 Sheldon (compute)                                   vitus (maintainer Mac)
 ─────────────────                                   ──────────────────────
 ailsa-derep.db (schema 7, bond_pair_stats = 0)
        │ cp (4 GB) -> working copy
        ▼
 ailsa database generate-bond-pairs  (NEW, reads compounds.smiles via
        │   BondPairStatsGenerator -> bond_pair_stats rows)
        ▼
 verify: detect hhb returns has_data + non-empty tables  ──► swap in (rename)
        │                                                        │
        ├── zip (-> figshare package, owner uploads) ◄── human   │
        └── sqlite .dump of bond_pair_stats only (small) ────────► INSERT into
                                                                  vitus DB
 fragment DB (605 MB)  ◄─────────── scp ─────────────────────── lucy-ng-fragments.db
   found via LUCY_FRAGMENTS_DATABASE (NEW env var)

 every run start:  /ailsa:status and coordinator step 1
        └─► ailsa check --format json ──► checks[]: ailsa, LSD/outlsd, reference DB (+ which file,
              schema, columns, detection tables non-empty, NOT the bundled fallback table),
              fragment DB, RDKit/hosegen, (NMRPipe: warn only)
              exit != 0 on any required failure  ──►  coordinator stops, prints "fix" lines

 per LSD iteration:  DA ──► ailsa lsd validate compound.lsd [--previous prev.lsd] --formula F --format json
                            └─► per-check pass/fail, md5 for G7, exit 1 if any CRITICAL
 fragment hit:       ailsa fragment search --shifts … --formula F ─► FragmentSearcher.search
                            └─► drops/refuses fragments with heavy atoms >= molecule heavy atoms
 sanitise:           ailsa sanitise run SRC --names-file N --out DST ─► copy+rename+redact ─► check
                            └─► ailsa sanitise check DST --names-file N (bytes + every path part), exit 1 on any hit
```

### Recommended Project Structure
```
src/ailsa/
├── cli/check.py             # NEW: ailsa check (registry entry in cli/main.py _COMMANDS)
├── cli/sanitise.py          # NEW: ailsa sanitise run|check
├── cli/lsd.py               # + `validate` subcommand (thin; logic in lsd/validate.py)
├── cli/database.py          # + generate-bond-pairs
├── lsd/validate.py          # NEW: structural checks on a raw .lsd file
├── sanitise/                # NEW: scan.py (bytes+paths), redact.py, tokens.py (stdlib only)
├── detection/detector.py    # detect_hhb: table-state check
├── fragments/searcher.py    # size guard
├── processing/peak_picker_2d.py  # empty-result guard
tests/                       # one test file per new module; synthetic data only
```

### Pattern 1: "No data" decided from the table, not from the lookup (FOUND-02)
**What:** `detect_hhb` returns `has_data=True, allowed=[], forbidden=[]` today when the formula exists in `compounds` but no `bond_pair_stats` row matches. That is also what a legitimately HHB-free formula returns, so the two cases are indistinguishable. Decide "table usable" first: table exists in `sqlite_master` and `SELECT 1 FROM bond_pair_stats LIMIT 1` returns a row. If not, return `has_data=False` with a warning that names the fix (`ailsa database generate-bond-pairs`). Only then fall through to the formula logic.
**When to use:** at the top of `detect_hhb`, after the no-heteroatom early return.
**Example:**
```python
# Source: src/ailsa/detection/detector.py (detect_hhb), proposed change
def _bond_pair_table_usable(self) -> bool:
    cur = self._db.connection.cursor()
    cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bond_pair_stats'")
    if cur.fetchone() is None:
        return False
    cur.execute("SELECT 1 FROM bond_pair_stats LIMIT 1")
    return cur.fetchone() is not None
```
Also make `DatabaseManager.get_bond_pair_stats_by_formula` stop swallowing `OperationalError` silently (today: `except sqlite3.OperationalError: return []`, manager.py ~line 1260), or keep it but never let it reach `detect_hhb` before the usable-check. Hybridisation and neighbours already return `has_data=False` plus a warning when counts or neighbour columns are zero (detector.py: `total_observations == 0`, and the all-neighbour-columns-zero branch); on a schema-3 DB the manager's backward-compat query (manager.py ~line 700) yields zero counts, hence the same honest result. They need no change, but add one regression test each against a schema-3 style synthetic DB. [VERIFIED: code read]

### Pattern 2: One aggregate check command, JSON plus exit code (FOUND-04)
**What:** `ailsa check --format json` returns `{"ok": bool, "checks": [{"id","required","status":"ok|warn|fail","detail","fix"}]}` and exits 1 if any required check fails (2 if the probe itself broke, matching `ailsa parity`'s "a failed probe is never read as ok"). Reuse `record/env.py` (`probe_lsd`, `probe_outlsd`, `resolve_database_path`, `database_info`) and `record/parity._database_section`'s `empty_tables`. All DB probes read-only and `LIMIT 1` (the full-table aggregate I ran on vitus took 52 s cold; never aggregate in the check).
**Capability list (enumerated from `src/ailsa/skills/ailsa/`, counts of invocations in parentheses):**

| Capability | Used by | Check |
|------------|---------|-------|
| `ailsa` version >= 0.1.0 | status.md, case.md | `ailsa._version` |
| `LSD` and `outlsd` | `lsd run` (23), `lsd rank` (26), case.md | `probe_lsd/probe_outlsd`; report version and path; **outlsd missing must be a FAIL** (today `ailsa lsd check` exits 0 with only a text line when outlsd is missing; lsd.py ~line 40) |
| Reference DB found | `predict c13` (9), `lsd rank`, `detect *`, `identify` (15) | via `DatabaseFinder.find_derep_database()` (same search as the analysis commands: the status todo); report the path and the tier that found it |
| DB capability, not version | `detect hybridisation/neighbours/hhb` | `hose_stats` has `sp3_count`..`in_aromatic`; `SELECT 1 FROM hose_stats WHERE sp2_count>0 LIMIT 1`; `has_oxygen_neighbor>0 LIMIT 1`; `SELECT 1 FROM bond_pair_stats LIMIT 1`. Do not key on `schema_version` (DB says 7, code constant is 6; see Pitfall 6) |
| Bundled-table fallback not in use | `predict c13`, `lsd rank --assigned` | Run the finder; if the DB is absent, **fail** even though `predict c13 "CCO"` would succeed from the shipped JSON table (resolver.py priority 4). `docs/SERVER_BOOTSTRAP.md` documents this silent fallback (about 11 matches). The coordinator's current check 3 (`predict c13 "CCO"`) cannot see it. |
| Fragment DB | `fragment search/to-lsd` | found via the new env var / finder; `schema_version` 7; `SELECT 1 FROM ssc LIMIT 1` and `ssc_bitset` non-empty |
| RDKit import and `hosegen` (`HOSEGEN_AVAILABLE`) | `predict c13`, `lsd rank`, DB generation | import probe; **hosegen missing = FAIL** (`predict` raises "hosegen package not installed") |
| `python3` on PATH | the JSON one-liners in `inventory-validation.md` (5 uses) | `command -v python3` warn-level; goes away when FOUND-05 replaces them |
| NMRPipe + SMILE | only the NUS path (`ailsa nus ...`), not CASE from peaks | warn-level, delegate to `ailsa nus check`; never required for CASE |
| Agent-teams flag | coordinator only | stays a Claude-side check in `case.md` (`echo $CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS`); a Python command cannot see the Claude session |
| Installed skill matches | status | `env.command_skill_files()` (information) |

**`status.md`** then reduces to: run `ailsa check --format json`, render the table, print the "fix" lines. This also absorbs the folded todo: `status.md` currently runs `ailsa database info data/reference/ailsa-derep.db` (fixed relative path); `ailsa database info` without argument already uses the finder (database.py `info`). **`case.md` validate_prerequisites** steps 1 to 3 collapse into the same call; step 0 (env var) and step 4 (`ls <compound_path>`) stay.

### Pattern 3: Fragment guard at the single choke point (D-02)
**What:** `FragmentSearcher.search()` is the only place fragments leave the DB (callers: `cli/fragment.py search`, tests; grep over `src/` shows no other). Add a keyword `max_heavy_atoms: int` (exclusive upper bound). In the fine-matching loop, compute the fragment's real heavy-atom count from its SMILES and skip anything `>= max_heavy_atoms`. In the CLI, add **required** `--formula`, derive `heavy = sum(count for el, count in parse_formula(formula).items() if el != "H")` with `ailsa.case.model.parse_formula` (exists, raises `ValueError` on junk), pass `max_heavy_atoms=heavy`, and after the search **assert** every returned match is below it (belt and braces; raise `click.ClickException` otherwise). A call without `--formula` then fails with a usage error (exit 2), which is the loud failure D-02 asks for: a skill call that forgot the formula can never run unguarded.
**Why count from the SMILES:** measured on the vitus fragment DB, 29 % of sampled rows have SMILES that RDKit will not sanitise, and for those `atom_count = len(smiles)` (extractor.py `_build_ssc_record`: `frag_mol.GetNumAtoms() if frag_mol is not None else len(smiles)`). The stored value never underestimates (0 of 2000), so a guard on the column would be safe but would also discard valid small fragments with long SMILES, and the ranking `(-atom_count, avg_dev)` is skewed toward long unparseable strings. For the guard use `Chem.MolFromSmiles(smiles, sanitize=False).GetNumAtoms()`; if it still fails to parse, treat the fragment as unverifiable and drop it (count how many in `--verbose`); never let it through.
**Whole-molecule risk is real, not hypothetical:** the DB holds 2,385,146 SSCs from the 895,099 COCONUT compounds, with 309,843 rows at `atom_count >= 30` (stored value) and a maximum of 112; the skill calls `fragment search ... --top 1`, and the ranking puts the largest fragment first. [VERIFIED: sqlite on `lucy-ng-fragments.db`]
**Locked minimum vs. an extra cap:** strictly below the molecule is the D-02 invariant. A fragment missing one atom is nearly the answer, too. Per the owner's rule "thresholds only with a measurement basis" (memory `feedback_thresholds_need_ground_truth`), do **not** invent a fraction now; log `atom_count / molecule_heavy` of the returned top hit in the JSON (`heavy_atom_fraction`) so Phase 110 can decide on data. See Open Question 3.

### Pattern 4: Structural validator with per-check results (FOUND-05)
See Q6 below for the full list and the command shape.

### Pattern 5: Sanitise = AI finds names, script scrubs and proves absence (FOUND-06)
See Q7 below.

### Anti-Patterns to Avoid
- **Deciding capability by `schema_version`:** the DB files say 7, the code constant is 6, and `create_tables()` rewrites `schema_version` to the code constant (manager.py ~line 90, `INSERT OR REPLACE ... SCHEMA_VERSION`). Calling `create_tables()` on the schema-7 DB would relabel it 6. The new `generate-bond-pairs` command must not call `create_tables()` on an existing DB; it should require the table to exist and create only it if absent with a plain `CREATE TABLE IF NOT EXISTS bond_pair_stats` (statements in `schema.py`).
- **Writing the DB in place on Sheldon:** `ailsa-derep.db` and `ailsa-derep-schema7.db` are two hard links of one inode (link count 2). Copy, build on the copy, verify, swap by rename.
- **Putting checks in agent prose:** the whole point of FOUND-04/05 is that agents call a command and read JSON.
- **Printing the scrubbed names in the sanitiser's failure output:** it goes into agent context and logs. Print token numbers and file:offset only.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Formula to heavy-atom count | regex of your own | `ailsa.case.model.parse_formula` | Exists, tested, raises on junk |
| DB, LSD, outlsd, claude, skill probes | new probing code | `ailsa.record.env` (`probe_lsd`, `probe_outlsd`, `resolve_database_path`, `database_info`, `command_skill_files`) and `ailsa.record.parity._database_section` (`empty_tables`) | Already soft-failing, 5 s timeouts, read-only URI (`_connect_ro`) |
| Fragment DB lookup | a second finder | `DatabaseFinder.find_database((NEW, LEGACY))` plus one env-var tier | WR-02 deliberately centralised this |
| Inventory extraction in `lsd validate` | grep/sed/awk | `ailsa lsd validate-inventory` logic (`_validate_and_parse_inventory`) | Already schema-checks and distinguishes v1/none/malformed |
| Host comparison | scripts | `ailsa parity check --remote sheldon ...` | Done in Phase 107; this phase makes hosts equal |
| Reading a zip member's first bytes to inspect DDL | unzip 3 GB | `unzip -p X.zip '*.db' \| head -c 200000 \| strings` | How the figshare schema was determined without a download |
| Figshare "latest file" URL | hardcoded file id | `https://api.figshare.com/v2/articles/31073554` → `files[0].download_url`, `computed_md5`, `size` | Verified live today; survives future re-uploads and gives an md5 to verify |

**Key insight:** Almost every capability the phase needs already exists as a probe or helper; the defects are wiring defects (nobody calls the bond-pair generator; the status text bypasses the finder; the fragment search is blind to the molecule; the coordinator's check cannot see the silent fallback).

## Runtime State Inventory

This is not a rename phase, but host and data state matter as much as code. Explicit answers:

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | Sheldon `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` (3,970,023,424 B, schema 7, `bond_pair_stats` 0 rows, `coupling_path_stats` 3,775,564 rows, hose_stats 7,890,374, compounds 928,443), hard-linked twice with `ailsa-derep-schema7.db`. vitus `data/reference/lucy-ng-derep.db`: identical size/date, same counts. Public figshare: schema 3 (below). | Data migration: populate `bond_pair_stats` (Sheldon), copy rows to vitus. Code edit: the new CLI command. |
| Live service config | figshare record 31073554 (version 3, published 2026-10-14, text updated then, file from 2026-01-17); file download URL in code is a fixed file id (`ndownloader.figshare.com/files/61078393`, size 828,954,592, md5 `7ee4108ab561fb130eb4ff613f4b24f3`) | Owner uploads a new version in the browser; then `DATABASE_URL`/`DATABASE_SIZE_MB` change (or switch to the API lookup). |
| OS-registered state | Sheldon `~/.lucy/lucy-ng-derep.db` is a **dangling symlink** (target renamed 2026-11-29); watchdog sets `LUCY_DATABASE` in its remote env (`scripts/uat_watchdog.py` line ~109, `REMOTE_DB`), team driver passes any env key ending `_DATABASE` (`tests/case-benchmark/team_driver.py` ~line 835). vitus: `~/.local/bin/{LSD,outlsd}` link to Dropbox LSD 3.4.9. | Remove/repoint the dangling link; add the fragment env key to the watchdog remote env; repoint vitus links to LSD 3.5.3. |
| Secrets/env vars | `LUCY_DATABASE` (exists). No figshare token stored anywhere. | New `LUCY_FRAGMENTS_DATABASE` (name ends in `_DATABASE`, so the team driver already forwards it). No secrets. |
| Build artifacts / installed packages | vitus env `~/.venvs/ailsa` (conda-forge: rdkit 2026.03.5, numpy 2.2.1, scipy 1.17.0, pydantic 2.12.5, click 8.5.0, Python 3.12.15, editable ailsa). Sheldon `.venv` under `/mnt/raid_drive/chris/lucy-ng` (uv 0.9.26, Python 3.12.12, versions from `uv.lock`). Installed skill copies on both hosts. | New pinned env on vitus; after the skill text change reinstall the skill on both hosts (`ailsa skill install ailsa --target claude --link`) so `skill.files` parity holds. |

## Common Pitfalls

### Pitfall 1: The prepared figshare version-4 package is stale
**What goes wrong:** `~/Dropbox/AILSA-figshare-v4/ailsa-derep.db.zip` (md5 `53882e8a476ef7f40dff0eeee0a6aa8e`, 1,061,413,587 B, 19 Nov) contains the schema-7 DB with an **empty** `bond_pair_stats`. Its `VERSION-TEXT.md` says detection (including `detect hhb`) "needs them and do not work with earlier versions" and lists "a bond-pair statistics table". Uploading it would publish a file where `detect hhb` still returns nothing.
**How to avoid:** rebuild the zip from the populated DB on Sheldon, recompute md5 of zip and of the inner DB (the old text carries inner md5 `1c4d28b1…` which will change), and correct the text. Keep the disclosure of `coupling_path_stats` (a leftover table from the reverted v7.0 experiment, 3.77 M rows).
**Warning signs:** `empty_tables` in `ailsa parity fingerprint` lists `bond_pair_stats`.

### Pitfall 2: Fragment DB not found on Sheldon although it is "installed"
**What goes wrong:** `DatabaseFinder.find_database` searches cwd `data/reference/`, `~/.lucy/`, `~/{ailsa,lucy-ng}/data/reference/`, `~/.local/share/{ailsa,lucy-ng}/`, mdfind (macOS only), `~/Dropbox/develop/...`. Sheldon's checkout is `/mnt/raid_drive/chris/lucy-ng`, runs start from other directories, and there is no env-var tier for fragments. This matches the Phase 107 finding (fragment search failed once per gating run, agents then searched the filesystem).
**How to avoid:** add `LUCY_FRAGMENTS_DATABASE` (env tier first, exact file must exist and be a SQLite file with the right suffix) and put it in the watchdog's remote env; also place the file at `~/.local/share/ailsa/ailsa-fragments.db` as a belt-and-braces tier. `ailsa check` prints which tier found it.

### Pitfall 3: `ailsa lsd check` passes without outlsd
**What goes wrong:** exit 0 when outlsd is missing (only LSD missing exits 1; lsd.py ~line 40), and no `--format json`. A coordinator relying on exit codes passes a host that cannot convert solutions to SMILES.
**How to avoid:** `ailsa check` treats outlsd as required.

### Pitfall 4: Dangling `~/.lucy` link and cwd-relative lookups
`find_database` tier 1 is relative to the current directory (`Path("data/reference")/name`), the origin of the status todo. In a run directory it falls through to home-based tiers; on Sheldon that is only reliable through `LUCY_DATABASE`. Report the found path in `ailsa check`.

### Pitfall 5: Replacing the 4 GB DB inside the Dropbox repo
`data/reference/*.db` is git-ignored but lives in a Dropbox folder (vitus), so rewriting it re-syncs 4 GB to the laptop. Prefer inserting the small table into the existing vitus file.

### Pitfall 6: `schema_version` 7 on disk, 6 in code
The v7.0 experiment (`coupling_path_stats`) was reverted in code (`ee797e0`) but the shipped DB kept version 7 and the table. `parity` compares `database.schema_meta` and the DDL hash exactly, which is fine while both hosts hold the same schema. Do not "fix" it by code that rewrites the label. If the planner wants the constant to match, it is a deliberate one-line change (`SCHEMA_VERSION = 7`) with a test update (`tests/test_schema_migration*.py` assert the current value) and a CHANGELOG line, not a side effect.

### Pitfall 7: Hash regeneration forgotten, or done twice
Every edited `*.md` under `src/ailsa/skills/ailsa/` (except `CHANGELOG.md`) changes the manifest; `test_manifest_covers_tree` also fails if a file is added or removed. Put all skill text edits into one plan and regenerate once, in the same commit.

### Pitfall 8: Tests that pass only because the maintainer's machine has everything
`hosegen` is installed on both hosts, so the 40 hosegen-dependent test failures never show there (Q9). `test_skill_answer_scan.py` fails instead of skipping on the maintainer checkout (`REQUIRED`), which is by design.

### Pitfall 9: Sanitiser false negatives
A name that survives as a truncated form, a different case, a different separator, in UTF-16, inside a `.zip`, or as a directory name (`docs/BENCHMARK.md` § blindness: 6 of 258 datasets leaked, 3 through experiment-directory names, 3 through title text). The check must cover path parts and archives and must treat "cannot read a file" as a failure, not as clean.

## Code Examples

### Rebuild command shape (new; reuses the existing generator)
```python
# Source: BondPairStatsGenerator in src/ailsa/prediction/bond_pair_generator.py (existing);
# the CLI wrapper below is the proposed addition to src/ailsa/cli/database.py
@database.command("generate-bond-pairs")
@click.option("--db", type=click.Path(exists=True, path_type=Path), required=True)
def generate_bond_pairs(db: Path) -> None:
    """Populate bond_pair_stats (hetero-hetero bond frequencies per formula)."""
    from ailsa.prediction.bond_pair_generator import BondPairStatsGenerator
    with DatabaseManager(db) as mgr:
        mgr.connection.execute(CREATE_BOND_PAIR_STATS_TABLE)      # not create_tables()
        mgr.connection.execute(CREATE_BOND_PAIR_FORMULA_INDEX)
        mgr.connection.execute("DELETE FROM bond_pair_stats")     # idempotent rerun
        gen = BondPairStatsGenerator(mgr)
        n = gen.populate_database(progress=False)
        if n == 0:
            raise click.ClickException("no bond pairs produced: refusing to report success")
        click.echo(f"bond_pair_stats rows: {n:,}; compounds {gen.compounds_processed:,} "
                   f"(failed to parse {gen.compounds_failed:,})")
```

### Empty 2D result (folded todo)
```python
# Source: reproduced on vitus with nmrglue 0.12: ng.peakpick.pick(noise, pthres=1e6, ...) raises
# IndexError in pack_table (`ndim = len(locations[0])`) when nothing exceeds the threshold.
def _pick_table(data, *, pthres=None, nthres=None, msep):
    above = (pthres is not None and bool((data > pthres).any())) or \
            (nthres is not None and bool((data < nthres).any()))
    if not above:
        return []                       # honest "no peaks above threshold"
    return ng.peakpick.pick(data, pthres=pthres, nthres=nthres, msep=msep,
                            algorithm="connected", est_params=True, cluster=True, table=True)
```
Use it for both `ng.peakpick.pick` calls (peak_picker_2d.py lines 127 and 161). The CLI (`pick 2d`, text and JSON) must print "no peaks above threshold" and `count: 0`, exit 0; inside a run the artefact is an empty peak list. A reader or file error must stay a different, non-zero failure. Test with random-noise data and a huge threshold.

### Skip pattern for tests (folded todo)
```python
# tests/conftest.py (new, shared)
import pytest
from ailsa.prediction.hose import HOSEGEN_AVAILABLE
requires_hosegen = pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not installed")
```
Existing pattern in the repo: `@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")` in `tests/test_hose_stats_generator.py` and `tests/test_cli_database.py`. (The todo says `from lucy_ng.prediction`; the package is now `ailsa.prediction`.)

### Skill hash regeneration (exact, from `tests/test_skill_files_unchanged.py` docstring)
```bash
(cd src/ailsa/skills/ailsa && find . -name '*.md' ! -name CHANGELOG.md | LC_ALL=C sort \
    | xargs shasum -a 256) > tests/skill_files.sha256
```

## Answers to the specific questions

### Q1. How `bond_pair_stats` was built, what each detect command reads, what each returns on empty data
- **Origin:** `BondPairStatsGenerator` in `src/ailsa/prediction/bond_pair_generator.py` (commit `a715df9`, "feat(36-02)"). It iterates `DatabaseManager.iter_compounds_with_shifts()` (compounds with SMILES and at least one shift), parses each SMILES with `Chem.MolFromSmiles` (implicit H), computes the formula, collects hetero-hetero bonds (both atoms non-C, non-H), counts per `(formula_normalized, element1, element2)` against `formula_totals`, and inserts via `insert_bond_pair_stats_batch` (INSERT OR REPLACE). **There is no caller**: `grep` over `src/`, `scripts/`, `docs/`, `.planning` finds the class only in its own module and in `tests/test_bond_pair_generator.py`; `ailsa database` has `build`, `info`, `download`, `generate-hose-stats` only. The `bond_pair_stats` table and its v6 migration exist; the populate step was never wired. The shipped schema-7 DB has 0 rows; the schema-3 public file has no such table.
- **Expected rows / runtime:** row count unknown until built (the shape is formulas-with-HHB times pair types; 11.6 % of a 20,001-compound sample (id 400000..420000) contain at least one hetero-hetero bond). Runtime: 20,001 compounds parsed plus extracted in 5.7 s on Sheldon, so about 4.4 min of pure RDKit for 928,443, plus per-compound shift fetching in `iter_compounds_with_shifts` [ASSUMED total 5 to 15 min]. Memory: two dicts keyed by formula, small.
- **What each detect command reads** (all through `DatabaseFinder.find_hose_database()` unless `--db`):
  - `hybridisation`: `hose_stats` (`sp3_count`, `sp2_count`, `sp1_count`) by radius and mean window (`get_hose_stats_by_shift_window`, `min_count=5`).
  - `neighbours`: the same rows, `has_{carbon,oxygen,nitrogen,sulfur,halogen}_neighbor` and `count`.
  - `hhb`: `bond_pair_stats` by normalised formula, then `compounds` (`COUNT(*) WHERE formula_normalized = ?`).
- **Today's results (measured on Sheldon with `LUCY_DATABASE` set):** `detect hybridisation 130.5` returns `sp2 1.0`, 836,244 observations, 7,111 HOSE codes, `has_data: true`; `detect neighbours 170.5` returns a populated distribution with constraints; `detect hhb C10H14O2` returns `has_data: true`, `allowed_pairs: []`, `forbidden_pairs: []`, `total_compounds: 325`: the FOUND-02 bug. Success criterion 1 of the roadmap ("`hybridisation`/`neighbours`/`hhb` return data") is therefore met for two of three today.
- **Empty paths (code):** hybridisation: `total_observations == 0` returns `has_data=False` with a warning (detector.py). Neighbours: no records, or all neighbour sums zero, returns `has_data=False` with a warning. Hhb: no heteroatoms returns `has_heteroatoms=False`; no records and formula absent from `compounds` returns `has_data=False`; **no records and formula present returns `has_data=True` with empty lists** (the bug), and a missing table is swallowed to `[]` in the manager (see Pattern 1 for the fix). CLIs print the warning to stderr and exit 0; a lower-level exception exits 1.

### Q2. Where it runs, and how results travel
- **Pipeline today:** none for bond pairs. For comparison, `ailsa database generate-hose-stats --sdf …` is the resumable HOSE builder (needs the 4.7 GB SDF; not needed here). The DB itself came from `ailsa database build` plus that command.
- **Build on Sheldon** into a copy: `cp ailsa-derep.db ailsa-derep-bp.db` (RAID has 14 TB free; the inode is hard-linked twice, so never write in place), run the new command with `nohup` or in a herdr pane on the Mac that watches the Sheldon process, verify with `detect hhb` for a formula with HHB, swap by `mv`. No watchdog series is queued (STATE.md), but check `pgrep -fl uat_watchdog` before swapping.
- **To vitus:** `sqlite3 <db> ".dump bond_pair_stats"` on Sheldon (small), apply on vitus with `sqlite3`. Insert order from `SELECT … ORDER BY rowid` so `database.max_rowid.bond_pair_stats` and `samples` agree for `ailsa parity` (the table has a composite primary key, not WITHOUT ROWID, so rowids follow insert order). Fallback if parity disagrees: ship the zip (about 1 GB) and replace the file.
- **To figshare:** zip of the populated DB on Sheldon (Sheldon has `zip`), then to the Mac Dropbox folder; the owner uploads (D-03).
- **How to tell a DB's schema:** `ailsa database info [path]` prints `Schema version:` from `schema_meta` key `schema_version` (`DatabaseManager.get_schema_version`); `PRAGMA user_version` is recorded by parity but is not the version carrier. Column-level truth: `PRAGMA table_info(hose_stats)`.
- **`ailsa database download`:** fetches `DATABASE_URL = https://ndownloader.figshare.com/files/61078393` (zip, 828,954,592 B) and extracts the first `*.db` member to `data/reference/ailsa-derep.db` (or in place over a legacy-named file). Constants in `src/ailsa/cli/database.py` lines 20 to 23.

### Q3. Figshare: is the public file outdated, and the record text
- **Verdict: YES, the public file is the schema-3 file.** [VERIFIED] (a) `api.figshare.com/v2/articles/31073554` lists one file `lucy-ng-derep.db.zip`, size 828,954,592, `computed_md5` `7ee4108ab561fb130eb4ff613f4b24f3`, record version 3, published 2026-10-14; (b) `md5` of the local `data/reference/lucy-ng-derep.db.zip` is identical, so the local zip is the public file; (c) the archive holds `lucy-ng-derep.db` (2,980,347,904 B, 2026-01-17), and the first 200 KB of the inner file (read with `unzip -p … | head -c 200000 | strings`, no extraction) show `hose_stats` with only `hose_code, radius, mean, std, count, m2` and no `bond_pair_stats`/`coupling_path_stats` tables. The `schema_meta` value itself was not read (it is not on the first page); the DDL is decisive. Sheldon's old checkout file (`lucy-ng-derep-schema3-2026-07.db`, 3.13 GB) was the same generation.
- **Planner shortcut for the future:** compare size and md5 from the API against local files; no download needed.
- **Record text:** `scripts/figshare_upload.py` `METADATA["description"]` (and `scripts/zenodo_upload.py`) carry the COCONUT credit verbatim and equal the live record text. The figshare script creates a **new article** (`POST /account/articles`) and its `FILE_PATH` is the stale `data/reference/compounds.db.gz`; it does not do a new version of an existing item. Since the upload is a browser step, Claude prepares: the zip, md5s, and the corrected paragraph in `~/Dropbox/AILSA-figshare-v4/VERSION-TEXT.md` (outside the repo). If a script path is wanted later, the new-version flow is: delete old file and upload new on `/account/articles/{id}/files`, then `POST /account/articles/{id}/publish`; needs a token (none stored), so out of scope.
- **After the owner publishes:** the file id changes. Two options: update `DATABASE_URL`/`DATABASE_SIZE_MB` (fixed id), or, preferred, make `ailsa database download` resolve `files[0].download_url` and `computed_md5` from `https://api.figshare.com/v2/articles/31073554` and verify the md5 after download (loud on mismatch). Either change goes into a public repo: ask before pushing.

### Q4. Fragment DB
- **Code:** `src/ailsa/fragments/` (`schema.py`, `db.py`, `extractor.py`, `searcher.py`, `fingerprint.py`, `lsd_formatter.py`), CLI `src/ailsa/cli/fragment.py` (`info`, `search`, `build`, `to-lsd`).
- **Lookup:** `find_default_fragments_db()` → `DatabaseFinder.find_database(("ailsa-fragments.db", "lucy-ng-fragments.db"))`; explicit `--db` wins. No env var (gap, Pitfall 2).
- **Build:** `ailsa fragment build <compound_db> [fragment_db]`: BFS spheres of radius 1 to 3 around each atom plus ring-centred environments (rings up to 6), deduplicated by SMILES, resumable. The existing file was built 2026-02-19 from compounds up to id 895,099 (COCONUT only; NMRShiftDB compounds are not in it): `schema_meta` `schema_version 7`, `bin_size 2.0`, checkpoint `sscs_extracted 2,385,146`. Size 605,306,880 B. A rebuild is multi-hour; do not rebuild, copy.
- **A hit looks like:** `{"ssc_id", "smiles" (fragment SMILES, often unsanitisable, with bracket atoms like `[C@@H]`), "atom_count", "avg_deviation", "matched_shifts", "fragment_shifts", "rank"}` plus `deff_commands`/`fexp_command`. Search time on vitus for 8 shifts: 10 s (8,996 pre-screen hits, 290 fine matches).
- **Existing size filter:** only `min_atom_count` (default 3, lower bound). Nothing bounds a fragment from above, and sorting is `(-atom_count, avg_deviation)`.
- **Choke point for D-02:** `FragmentSearcher.search` (searcher.py), see Pattern 3. Skill call sites that must add `--formula` (hash-guarded): `references/lsd-search.md:34`, `agents/ailsa-lsd-engineer.md:293`, `references/constraint-inventory.md:114` and `:152`; the lean skill's `ailsa-lite/references/lsd-input.md:351` and `ailsa-lite/references/checks-and-diagnosis.md:66` mention it too (the lite skill has its own guard, `tests/test_skill_lite.py`). FLOW-02 (Phase 109) re-aligns the skill wording; Phase 108 must only keep the calls working under the new mandatory option.

### Q5. Prerequisite check
See Pattern 2 for the table. Existing pieces: `ailsa lsd check` (text only), `ailsa database info` (counts, schema), `ailsa nus check`, `ailsa parity fingerprint/check` (heavy: remote comparisons). None verifies detection tables, fragment DB, hosegen, or the fallback. Implementation notes: register `"check": "ailsa.cli.check:check"` in `cli/main.py` `_COMMANDS` and add it to the group docstring; keep module-level imports light (`tests/test_startup_cost.py` forbids heavy imports at `import ailsa`); decide whether `check` joins `toolrec.EXCLUDED` (it runs before a run exists, so recording is a no-op, but excluding avoids noise inside runs).

### Q6. Devil's-advocate structural checks
Where the snippets are: **not in `ailsa-devils-advocate.md`** (that file only describes the checks and the workflow, lines 339 to 382) but in `references/validation-checks.md` and `references/inventory-validation.md`. Inventory of mechanical checks (id, what, severity):

| # | Check | Severity | Needs |
|---|-------|----------|-------|
| 1 | ring exclusion block: `DEFF F1`, `DEFF F2`, exactly one `FEXP`; any `DEFF NOT` line | CRITICAL | file |
| 2 | one `FEXP` only (error 402); FEXP names every defined `DEFF Fn`; fragment `DEFF F3+` file exists next to the .lsd and contains `SSTR` | CRITICAL | file |
| 3 | sp2 parity (count of `MULT` with hybridisation field 2 is even) | CRITICAL | file |
| 4 | H budget: sum of last `MULT` field equals H of the formula | CRITICAL | formula (`FORM` line or `--formula`) |
| 5 | one `HSQC` per atom (comments stripped first); every HMBC H-side (last field) declared by an `HSQC` third field | CRITICAL | file |
| 6 | HMBC references only atoms defined by `MULT` | CRITICAL | file |
| 7 | correlation order: last `HSQC` before first `HMBC` | WARNING | file |
| 8 | `DUPL 1` and `MAXS 20000` present; every carbon `MULT` carries its shift in the comment | WARNING | file |
| 9 | ELIM: present in iteration 1; N > 3; explicit-bond-range HMBC with ELIM (G-ELIM-2); plain `COSY X Y ; equiv-pair` with ELIM (G-ELIM-4) | WARNING | `--iteration` |
| 10 | diff vs previous iteration: counts (MULT, HSQC identical; HMBC not fewer; BOND, COSY equiv, grouped HMBC `HMBC (` not fewer; LIST/ELEM/PROP persist), every previous `DEFF F1/F2`, `BOND`, grouped HMBC line still present, FEXP keeps `NOT F1 AND NOT F2` | CRITICAL (counts of MULT/HSQC/BOND/COSY/grouped, ring block) / WARNING (HMBC fewer, LIST/ELEM/PROP) | `--previous` |
| 11 | inventory accuracy (Check 1: counts in the inventory JSON equal the file: `mult_count`, `hsqc_count`, `hmbc_total`, `cosy_equiv_pairs`, `bond_constraints`, `grouped_hmbc`, `ring_exclusion_enabled`, `deff_fexp.status`) | CRITICAL | inventory block (reuse `_validate_and_parse_inventory`) |
| 12 | inventory regression and content preserved (Checks 2 and 3) | CRITICAL | `--previous` with inventory |
| 13 | G7 file hash: md5 of the file, emitted for the `[VALIDATION-PASSED]` message (replaces `md5sum || md5 -q`) | info | file |
| 14 | G-PROP-EVIDENCE **step 1**: list hard heteroatom `PROP X O/N`, `BOND` lines whose atom is a heteroatom (cross-ref MULT), and, with an inventory, flag sub-checks (a) constraint_type `typical` and (c) cited frequency differs from raw output | CRITICAL | inventory |

Stays with the DA (judgement, not mechanical): signal grouping applied, detection constraints present, "PROP used where documented", G-ELIM-1 (history in the run log), aromatic ring expectation (needs ranking results), G-PROP-EVIDENCE steps 2 and 3(b) interpretation, G-IDENT, G-MULT, correct use of `ailsa detect aromatic-cosy` (check 15 could verify that each `; equiv-pair` COSY joins atoms of different shift groups mechanically, optional extension).

**Proposed command:** `ailsa lsd validate <compound.lsd> [--previous <prev.lsd>] [--formula C10H14O2] [--iteration N] --format json`. Output: `{"file","md5","iteration","summary":{"critical":n,"warning":n,"info":n},"checks":[{"id","severity","status":"pass|fail|skip","message","lines":[line numbers]}]}`. Exit 0 if no CRITICAL, 1 if any CRITICAL, 2 if the file cannot be read or is not an LSD file (never a silent pass). Place logic in `src/ailsa/lsd/validate.py` (pure functions over text, unit-testable). `ailsa lsd check` already means "installation check", and `validate-inventory` exists, so `validate` is the free, consistent name. Existing code that does part of this: `ailsa lsd validate-inventory` (inventory only) and `ailsa.case.checks.check_problem` (works on the `Problem` model of the guided `ailsa case` path, not on a raw `.lsd`; do not reuse, the formats differ; its formula and H-budget logic `parse_formula`, `HETERO_MAX_H` can be reused). LSD file syntax from fixtures: `MULT n El hyb nH`, `HSQC a b`, `HMBC a b`, `HMBC (a b) h`, `DEFF Fn "file"`, `FEXP "…"`.

### Q7. Sanitisation
- **Today:** `src/ailsa/skills/ailsa/commands/sanitise.md` states "There is no CLI command for sanitisation"; the AI reads and Writes each file; verification is an AI re-scan plus an AI-run grep backstop; directory renaming is manual ("Claude cannot safely rename a directory while working inside it"). The residual-leak history is in `docs/BENCHMARK.md` § "How blindness is enforced" (leaks via experiment directory names and title text). It scrubs: structure files (`*.mol *.sdf *.cdx *.cml`) and `audita.txt`/`auditp.txt` deleted; text files (title, acqus/acqu/procs/proc, curdat/curdat2/orig with `##$NAME=`/`##$NAME2=`, `$$` path comments, scon/meta/parm.txt, `*.xml`, `*.txt`, anything non-binary) redacted to `[REDACTED]`; binary data (fid, ser, 1r, 2rr…) and images skipped.
- **Design:** `ailsa sanitise run SRC --names-file NAMES --out DST` and `ailsa sanitise check PATH --names-file NAMES`. The AI still decides which names, synonyms, truncated forms and codes to put into the names file (semantic step, as the skill describes); the script does everything mechanical:
  1. **Never mutate SRC:** copy to `DST`; rename any directory or file whose name contains a token to a neutral name (`X001`, …) in the copy; delete structure and audit files; redact tokens in every non-binary file, plus the whole value of `##$NAME=`/`##$NAME2=` fields and the name component of `$$` path comments.
  2. **Final check (`check`), always run at the end of `run` and callable alone:** build one case-insensitive matcher per token, tolerant to separator variants (space, `_`, `-`, none) and to a minimum-length prefix of the token (default length from the tokens file; no invented value, make it an option); scan **every** file's bytes (text and binary, in chunks with an overlap of `len(longest token)`), under UTF-8, Latin-1, UTF-16LE/BE; open `.zip`/`.gz`/`.tar` members and scan them (an archive that cannot be opened is a failure); scan **every path component** of every file and directory relative to the dataset root and also the root's own basename; do not follow symlinks (check the link name and its target string). A file that cannot be read is a failure.
  3. **Output and exit codes:** `0` clean; `1` leaks found, listing `path-with-token-masked`, byte offset, token number, never the token text; `2` usage or I/O error, empty names file, no files scanned. JSON via `--format json`.
  4. **Leave it out:** reading names from the command line (shell history); using the sanitised dataset's own name as the only token (the AI already knows more).
- **Public-repo constraint:** tests generate a synthetic dataset in `tmp_path` (fake Bruker tree: `1/acqus`, `1/pdata/1/title`, `1/audita.txt`, a `.mol`, a `fid` with the token embedded as raw bytes, a directory named after the token, a UTF-16 title, a token inside a zip, a symlink) with an invented name such as `zorbamycin-x`. No real name anywhere in tracked files. The local-only precedent `tests/test_skill_answer_scan.py` shows how real-key checks stay outside the repo.
- **Skill text:** `commands/sanitise.md` is rewritten to call the script (the AI step shrinks to "list the names"), hash regenerated with the rest.

### Q8. Host alignment
- **How deps are pinned:** `pyproject.toml` has lower bounds only (`click>=8.2`, `numpy>=1.24`, `rdkit>=2023.0` …) and `uv.lock` pins Sheldon's resolution. vitus is not from the lock: `~/.venvs/ailsa` is a conda-forge prefix (PyPI has no Intel-Mac RDKit wheel after 2025.9.3 per `reference_mbp2019_workstation`), Python 3.12.15, editable ailsa.
- **Parity fields** (`record/parity.py`): must be equal: `code.tree_hash`, `skill.files`, `tools.lsd.version`, `tools.outlsd.present`, `tools.claude.version`, `database.{present,user_version,page_size,schema_meta,ddl_sha256,max_rowid.*,samples.*}`, `fragments.{present,max_rowid.*}`, `libraries.*` (ailsa, rdkit, numpy, scipy, pydantic, click, nmrglue; full patch level), `python.version`. Info only: host, paths, mtimes, sha256s. Waivers exist only as explicit `--waive FIELD` (watchdog `--parity-waive`); none built into code. The 11 failing fields: `fragments.present`, `fragments.max_rowid.schema_meta`, `.ssc`, `.ssc_bitset`, `libraries.{click,numpy,pydantic,rdkit,scipy}`, `python.version`, `tools.lsd.version`.
- **Least-risk direction: vitus moves to Sheldon** (the benchmark host and the `uv.lock` set). Moving Sheldon would change the environment that produced the measured results. Target versions on vitus: Python 3.12.12, rdkit 2026.03.3, numpy 2.5.0, scipy 1.18.0, pydantic 2.13.4, click 8.4.2, nmrglue 0.12 (all confirmed available, see Standard Stack). Build a **new prefix** (`~/.venvs/ailsa-pinned`) with micromamba, then `pip install --no-deps -e .`, hosegen from git with `--no-deps` (as today), nmrglue 0.12 from PyPI; switch `~/.local/bin/ailsa` only after `ailsa parity fingerprint` shows the Sheldon values; keep the old prefix until the parity run passes. Run the env build in a herdr pane.
- **LSD 3.5.3:** Sheldon's is built from source in `~/opt/LSD-3.5.3` (C, top-level Makefile building `lsd`, `outlsd`, `genpos`, `mol2ab`; `LSD` is a symlink to `lsd`); tarball `~/opt/lsd.tar.gz` (2,681,233 B, md5 `31e6288c7b9158250334d16725f14d81`; `tar tzf` root `LSD-3.5.3/`). vitus has `make`, `cc`, `clang`; the Dropbox 3.4.9 binaries are x86_64 Mach-O. `scp sheldon:opt/lsd.tar.gz`, extract to `~/opt/`, `make`, repoint `~/.local/bin/LSD` and `outlsd` (today symlinks into `~/Dropbox/develop/LSD`). The official site `eos.univ-reims.fr/LSD/` did not answer from here, so Sheldon's tarball is the source of record [the unreachable site is "unverified"]. After the build: `LSD` banner must read `LSD-3.5.3`; run `tests/test_lsd_runner.py tests/test_lsd_integration.py` and `ailsa lsd run` on a fixture to confirm the skill's syntax still solves (the repo notes that the `DEFF` double-quote syntax was written for 3.4.9).
- **Claude Code binary** is already equal (not in the 11 fields).
- **End state:** `ailsa parity check --remote sheldon …` with **no** `--waive`. `code.tree_hash` is only equal if Sheldon's checkout has the same commit (bundle plus fast-forward after the last commit); `skill.files` needs the skill reinstalled on both hosts after the text change. Remaining WARN lines are acceptable only if named: dirty local tree, empty `operation_checkpoint` (both sides; it is a resume table, not data).

### Q9. Folded todos
- **2D picker:** `src/ailsa/processing/peak_picker_2d.py`, `PeakPicker2D.pick_peaks`, two calls `ng.peakpick.pick(...)` (lines 127 and 161; the negative-peak call only with `detect_negative=True`). Reproduced on vitus with nmrglue 0.12: when nothing exceeds the threshold, `pack_table` does `ndim = len(locations[0])` on an empty list: `IndexError`. Fix shape: see Code Examples (`_pick_table`). Callers: `cli/pick.py` lines 253 (`pick 2d`), 314, 400 (`hsqc`/`hmbc` paths) all go through this method, so one fix covers them; check that text and JSON output say "no peaks above threshold" with `count 0`, and the run artefact is an empty peak list.
- **Hosegen tests:** simulated a clean env on vitus without installing anything: a `sitecustomize.py` that sets `sys.modules["hosegen"] = None` on `PYTHONPATH` (file at `/private/tmp/claude-501/.../scratchpad/nohose/sitecustomize.py`; recreate in `tmp` when needed). Result: **`tests/test_ranking.py` 19 failed / 41 passed** (classes `TestSolutionRankerFromFile::test_from_table_file_integration`, `TestSolutionRankerFromDatabase` (3), `TestResolveC13Predictor` (4), `TestRankCLIBackendWiring` (5), `TestRankPredictParity` (2), `TestRankMAEAgreement` (2), `TestRankOrderingNonCircular` (2); `TestRankRealDBOrderingFix` deselected, likely too), and **`tests/test_prediction.py` 20 failed, `tests/test_ranking_assigned.py::test_correct_assignment_wins` 1 failed**: 40 failures in total over three files, beyond the todo's list (test_ranking.py only). Other files in the sample (`test_hose_parser`, `test_validation_*`, `test_cli_dereplicate`, `test_cli_identify`, `test_bond_pair_generator`, detection and fragment tests) passed under the blocker. The rest of the suite was not swept (Sheldon-only); run the blocker over the whole suite there. Fix: a shared `requires_hosegen` marker in `tests/conftest.py` applied per class or per test; they must still run and pass when hosegen is present (both hosts have it).

### Q10. Skill-file hash guard
`tests/test_skill_files_unchanged.py` compares the sha256 of every `*.md` under `src/ailsa/skills/ailsa` (except `CHANGELOG.md`) with `tests/skill_files.sha256` (29 lines; entries `./path`), and `test_manifest_covers_tree` fails on added or removed files. Regenerate with the command in Code Examples, run from the repo root, in the same commit. Files this phase will touch: `commands/status.md`, `commands/case.md`, `commands/sanitise.md`, `agents/ailsa-devils-advocate.md` (workflow steps 6 to 8 and the "grep-based checks" wording), `references/validation-checks.md`, `references/inventory-validation.md`, `references/lsd-search.md`, `references/constraint-inventory.md`, `agents/ailsa-lsd-engineer.md`. `tests/test_skill_frontier.py` also lints the files (`PENDING` empty, `AILSA_LINT_IGNORE_PENDING=1` runs all) so run it after the edit. Add a line to `CHANGELOG.md` (excluded from the hash).

## Operations Plan (Wave 3, human checkpoints marked)

1. **Sheldon, bond pairs:** copy DB, `ailsa database generate-bond-pairs --db <copy>`, verify with `detect hhb` for a formula that has HHB (find one by `SELECT formula_normalized FROM bond_pair_stats LIMIT 5`), record row count, swap by `mv`, remove nothing else.
2. **vitus DB:** dump/insert the table; run `ailsa database info` and a `detect hhb` smoke; `parity` DB fields equal.
3. **Fragment DB to Sheldon:** `scp` (605 MB, run in a pane) to `/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db`, verify md5, set `LUCY_FRAGMENTS_DATABASE` in the watchdog's remote env and in the Sheldon profile used for interactive runs; fix the dangling `~/.lucy` link.
4. **vitus env and LSD 3.5.3** as in Q8; **code to Sheldon** by bundle and fast-forward; reinstall skill on both.
5. **`ailsa check` on both hosts** (must exit 0), then **`ailsa parity check --remote sheldon …` without waivers**; keep the JSON in the private spike folder like the earlier records.
6. **Figshare package** (human checkpoint: owner uploads in the browser): regenerate `~/Dropbox/AILSA-figshare-v4/ailsa-derep.db.zip` from the populated Sheldon DB, new md5s, corrected `VERSION-TEXT.md`. After the owner publishes: code change for the download (API lookup preferred), push only after asking (public repo).
7. **Sanity on the data:** `hose_stats` radius-3 rows with hybridisation data: 581,407 of the radius-3 rows (measured, vitus), so `detect` has data; no rebuild of HOSE stats is needed.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Public DB: schema 3 (Jan 2026 file) | Schema 7 on both hosts (Mar 2026 file) | file dated 2026-03-12 | `detect *` returns nothing for fresh installs from figshare |
| Coupling-path statistics (v7.0) | Reverted in code (`ee797e0`), table still in the DB | v7.0 abandoned | 3.77 M dead rows in the shipped file; disclose, do not drop in this phase (parity needs identical DDL) |
| DA checks as shell snippets in references | `ailsa lsd validate` (this phase) | Phase 108 | Same check, same output every time, G7 md5 included |
| Sanitise = AI only | AI names + script scrub/check (this phase) | Phase 108 | Mechanical proof of absence |

**Deprecated/outdated:** the lean variant's fragment-search wording is out of date once `--formula` is mandatory (FLOW-02 aligns it).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | The `bond_pair_stats` build takes about 5 to 15 minutes on Sheldon (20k compounds measured in 5.7 s; shift fetching not measured) | Q1/Summary | Low: only affects scheduling; if hours, run detached with a log |
| A2 | The table has few enough rows that `.dump` plus insert on vitus takes seconds (row count unknown until built) | Q2 | Medium: fallback is shipping the 1 GB zip |
| A3 | Copying rows to vitus in `ORDER BY rowid` order yields equal `max_rowid` and sampled checksums for parity | Q2 | Low/Medium: parity would show a FAIL; fallback replace the file |
| A4 | LSD 3.5.3 builds with macOS clang from Sheldon's tarball without source changes (not tried; read-only research) | Q8 | Medium: may need a Makefile flag; the tarball's `MacOSX` directory suggests the author supports it |
| A5 | The LSD author's site is the canonical source; it did not respond from here | Q8 | Low: Sheldon's tarball (md5 given) is the reproducible source |
| A6 | Env var name `LUCY_FRAGMENTS_DATABASE` (follows `LUCY_DATABASE` and the driver's `*_DATABASE` filter) | Pitfall 2 | Low: naming only; the planner may prefer `AILSA_…_DATABASE`, which also passes the filter |
| A7 | The remaining test failures without hosegen are limited to the 40 found plus possibly others in files not swept | Q9 | Low: sweep on Sheldon finds the rest |
| A8 | The strategy of making `--formula` mandatory is acceptable to the owner (it changes the skill's call shape) | Pattern 3 | Medium: alternative is a hard atom cap without the formula, which is weaker; flag in plan review |

## Open Questions (RESOLVED)

All six were resolved by the plan-phase orchestrator on 2026-11-29 as implementation details within the owner's decisions D-01..D-03; the plans adopt each recommendation.

1. **Should `SCHEMA_VERSION` in code become 7?**
   - Known: files say 7, code says 6, `create_tables()` would downgrade the label.
   - Unclear: whether the owner wants the constant aligned (deliberate small change) or untouched.
   - Recommendation: leave code at 6, define "current" by capabilities in `ailsa check`, add a test that `generate-bond-pairs` leaves `schema_version` unchanged.
   - RESOLVED: code constant stays 6; capability-based check in `ailsa check` (Plan 06); schema-version test in Plan 01.
2. **Drop `coupling_path_stats` from the published file?**
   - Known: 3.77 M unused rows, disclosed in the v4 text; dropping changes DDL, so both hosts would have to follow.
   - Recommendation: no, out of scope; keep the disclosure.
   - RESOLVED: kept; disclosed in the figshare record text (Plan 10).
3. **Is "strictly below the molecule" enough for D-02, or add a cap?**
   - Known: a fragment missing a single atom is nearly the answer.
   - Unclear: where to cut; the owner's rule asks for measurement first.
   - Recommendation: ship the strict guard plus a logged `heavy_atom_fraction`; decide a cap from Phase 110 data.
   - RESOLVED: strict guard + `heavy_atom_fraction` per hit (Plan 02); no cap until Phase 110 data.
4. **Mandatory `--formula` vs. optional with a loud warning?**
   - Recommendation: mandatory (loud by construction). See A8.
   - RESOLVED: mandatory, exit 2 without it (Plan 02); all skill call sites, frontier and lite, updated (Plan 07).
5. **`ailsa sanitise` as package CLI or `scripts/`?** Recommendation: package CLI; trivial to move.
   - RESOLVED: package CLI `ailsa sanitise run|check` (Plan 04).
6. **Download via figshare API lookup instead of a fixed file id?** Recommendation: yes, but it is a behaviour change in a public-facing command; ask when pushing.
   - RESOLVED: implemented in Plan 11, after the owner's upload checkpoint (Plan 10); pushing the public repo remains the owner's decision.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Sheldon (ssh alias `sheldon`) | build, full suite, parity | yes | 80 threads, load low at probe time | — |
| sqlite3 CLI (vitus, Sheldon) | probes, table dump/insert | yes | — | python `sqlite3` module |
| Sheldon `.venv` (uv, Python 3.12.12) | build, tests | yes | libs per `uv.lock` | — |
| vitus `~/.venvs/ailsa` | local tests | yes | Python 3.12.15 (to be replaced) | — |
| micromamba (vitus) | pinned env | yes | `~/opt/micromamba/bin/micromamba`, conda-forge reachable | `uv` is also present but has no Intel-Mac RDKit wheel |
| make, cc, clang (vitus) | LSD 3.5.3 build | yes | — | — |
| zip, unzip, rsync (both) | figshare package, transfer | yes | — | — |
| LSD 3.5.3 source tarball | vitus LSD | yes (on Sheldon `~/opt/lsd.tar.gz`) | md5 `31e6288c…` | official site unreachable from here |
| `hosegen` (HOSE_code_generator) | predict, ranking, tests | yes on both | 0.1 | tests skip cleanly after this phase |
| Disk: Sheldon RAID | DB copy and zip | 14 TB free | — | — |
| Disk: vitus | env, tarball | 249 GB free | — | — |
| gh CLI | — | not needed (no pushes by subagents) | — | — |
| figshare token | upload | **no** | — | owner uploads in the browser (D-03) |

**Missing dependencies with no fallback:** none for the code. The figshare upload is human by decision.
**Missing dependencies with fallback:** official LSD site (use Sheldon's tarball).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (Sheldon 9.1.1, vitus 9.0.2), click `CliRunner` for CLI tests |
| Config file | `pyproject.toml` (`[tool.pytest.ini_options]`, `pythonpath = ["src"]`, `addopts = "-v --tb=short"`); GSD quick set in `.planning/config.json` `workflow.test_command` |
| Quick run command | `PYTHONDONTWRITEBYTECODE=1 $HOME/.venvs/ailsa/bin/python -m pytest -p no:cacheprovider -q <touched test files>` (each under 30 s on vitus; the five heaviest new files stay synthetic and small) |
| Full suite command | `$HOME/.venvs/ailsa/bin/python -m pytest -q` **on Sheldon only** (2581 passed / 44 skipped at the Phase 107 gate; exceeds one minute); plus `ruff check src tests` and `mypy src/ailsa` there (baselines: ruff 268, mypy 121 errors in 33 files) |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FOUND-01 | `generate-bond-pairs` fills the table on a synthetic DB (hydrazine/hydroxylamine/methanol SMILES), idempotent rerun, leaves `schema_version` unchanged, refuses 0 rows | unit/CLI | `pytest -q tests/test_bond_pair_generator.py tests/test_cli_database.py` | extend (generator tests exist) |
| FOUND-01 | after the real build, `detect hhb` for a formula with HHB returns non-empty pairs on Sheldon; `ailsa check` green | operational | `ssh sheldon '… ailsa detect hhb <formula> --format json'` | ops step |
| FOUND-01 | public file is schema 3 (record) | operational | API md5/size compare against local zip (done in this research; repeat in the plan's evidence) | ops step |
| FOUND-02 | `detect hhb`: table missing, table empty, table populated with formula present/absent/HHB-free | unit | `pytest -q tests/test_validation_detection.py tests/test_bond_pair_generator.py` (+ new `tests/test_detection_hhb.py`) | ❌ Wave 0 new file |
| FOUND-02 | hybridisation/neighbours on a schema-3 style DB report `has_data: false` | unit | `pytest -q tests/test_detection_hybridisation.py tests/test_detection_neighbours.py` | extend |
| FOUND-03 | guard: fragment with heavy atoms >= molecule dropped; unparseable SMILES dropped; returned hits all below; missing `--formula` exits 2; env var lookup | unit/CLI | `pytest -q tests/test_fragment_searcher.py tests/test_cli_database.py` | extend |
| FOUND-03 | on Sheldon, a search from a foreign cwd finds the DB via the env var | operational | `ssh sheldon 'cd /tmp && LUCY_FRAGMENTS_DATABASE=… ailsa fragment info'` | ops step |
| FOUND-04 | `ailsa check`: each capability failing in turn gives exit 1 with a fix line (fake DB without columns, empty tables, no fragment DB, no outlsd via PATH manipulation, hosegen blocked, bundled-table fallback) | unit/CLI | `pytest -q tests/test_cli_check.py tests/test_cli_main.py tests/test_startup_cost.py` | ❌ Wave 0 new file |
| FOUND-04 | status/case text calls `ailsa check`; no fixed relative DB path remains | skill lint | `pytest -q tests/test_skill_frontier.py tests/test_skill_files_unchanged.py` | exists (hash regenerated) |
| FOUND-05 | `lsd validate`: one test per check id on small `.lsd` strings, diff checks with two files, formula from `FORM`, md5, exit codes 0/1/2 | unit/CLI | `pytest -q tests/test_lsd_validate.py` | ❌ Wave 0 new file |
| FOUND-06 | sanitise: synthetic tree with every leak route (title, `$$` path, `##$NAME`, binary fid bytes, UTF-16, zip member, directory name, symlink); clean tree passes; unreadable file gives exit 2; output never contains the token | unit/CLI | `pytest -q tests/test_sanitise.py` | ❌ Wave 0 new file |
| Todo picker | empty 2D result returns zero peaks; CLI text and JSON | unit | `pytest -q tests/test_peak_picker_2d.py tests/test_cli_pick.py` | extend |
| Todo hosegen | with hosegen blocked the three files give skips, not failures | unit | `PYTHONPATH=<dir with sitecustomize blocking hosegen> pytest -q tests/test_ranking.py tests/test_prediction.py tests/test_ranking_assigned.py` (expect 0 failed) | extend |
| Host alignment | parity without waivers | operational | `ailsa parity check --remote sheldon --remote-ailsa /mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa --remote-database /mnt/raid_drive/chris/ailsa-db/ailsa-derep.db --remote-claude-bin /home/chris/opt/claude-2.1.332/claude --local-database data/reference/lucy-ng-derep.db --local-claude-bin "$(command -v claude)"` (exit 0, no `--waive`) | ops step |

### Sampling Rate
- **Per task commit:** the task's own test files plus `ruff check` on touched files (all under 30 s on vitus).
- **Per wave merge:** quick set plus `tests/test_skill_files_unchanged.py tests/test_skill_frontier.py tests/test_cli_main.py tests/test_startup_cost.py`.
- **Phase gate:** full suite, ruff and mypy on Sheldon (code arrives by bundle), `ailsa check` exit 0 on both hosts, parity exit 0 without waivers, evidence JSON saved; then `/gsd-verify-work`.
- **Verify on Sheldon only:** the bond-pair build and its detect smokes, the fragment DB find-from-foreign-cwd, the full pytest/mypy run, the parity run's remote leg, zip creation. **Verify locally (vitus):** every unit test above, the 2D-picker and hosegen-blocked reproductions, `ailsa check` and `ailsa lsd validate` on fixtures, the table insert and `detect hhb` smoke.

### Wave 0 Gaps
- [ ] `tests/test_detection_hhb.py` covers FOUND-02
- [ ] `tests/test_cli_check.py` covers FOUND-04
- [ ] `tests/test_lsd_validate.py` covers FOUND-05
- [ ] `tests/test_sanitise.py` covers FOUND-06 (synthetic names only)
- [ ] `tests/conftest.py` `requires_hosegen` marker (folded todo)
- [ ] Framework install: none

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | no auth surface; the figshare token is never stored (owner-only) |
| V3 Session Management | no | — |
| V4 Access Control | partly | sanitiser must not follow symlinks out of the dataset; the DB is opened read-only (`mode=ro`) in checks |
| V5 Input Validation | yes | `parse_formula` (raises on junk), click `Path(exists=True)`, fixed table-name whitelist (`parity._tables`/`SAFE_TABLE` pattern; never format names from input into SQL), ssh alias validation already in `record/remote.validate_alias` |
| V6 Cryptography | no | md5 only for integrity (G7 and figshare checksum), sha256 elsewhere; no secrets |
| V12 Files | yes | archive scanning bounded (member count and size caps, no extraction to disk), refuse to read outside the root, treat unreadable as failure |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Compound identity leaking into logs or agent context from the sanitiser | Information disclosure | print token numbers and locations, never the token; names file outside the repo, never on the command line |
| Compound identities in tracked tests/docs of a public repo | Information disclosure | synthetic names generated at test time |
| SQL injection through formula or table names | Tampering | parameterised queries; table names from a fixed list |
| Zip bomb or huge member in a dataset archive | DoS | cap member size and count, scan streamed |
| Symlink traversal in the dataset | Tampering/Disclosure | `os.walk(followlinks=False)`, check link target string only |
| Silent fallback to a degraded backend (bundled table, empty detection table) | Spoofing of results | `ailsa check` fails loudly; `has_data=false` with a named fix |
| Writing the shared DB in place while a series runs | Tampering | copy-build-verify-swap; check no watchdog process before the swap |
| Pushing to the public repo from a subagent | Information disclosure | every subagent prompt says "do not push" |

## Sources

### Primary (HIGH confidence)
- Repo code read in this session: `src/ailsa/detection/detector.py`, `cli/detect.py`, `database/{schema,manager,finder}.py`, `prediction/{bond_pair_generator,resolver}.py`, `fragments/{searcher,extractor,schema,models}.py`, `cli/{fragment,database,lsd,main,parity}.py`, `record/{parity,env,toolrec}.py`, `processing/peak_picker_2d.py`, `case/{checks,model}.py`, skill files under `src/ailsa/skills/ailsa/`, `tests/test_skill_files_unchanged.py`, `scripts/{figshare_upload,zenodo_upload,uat_watchdog}.py`, `tests/case-benchmark/team_driver.py`, `docs/{BENCHMARK,SERVER_BOOTSTRAP}.md`.
- Measured today: sqlite counts on vitus and Sheldon DBs; `ailsa detect …` on Sheldon; fragment DB distribution and 2000-row sample on vitus; `ailsa fragment search` timing; hosegen-blocked pytest runs on vitus; nmrglue IndexError reproduction on vitus; library versions on both hosts via `importlib.metadata`.
- `https://api.figshare.com/v2/articles/31073554` (file size, `computed_md5`, version 3, published date, record text) and `/versions`.
- `micromamba search -c conda-forge --platform osx-64 --json` for the pinned versions.
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-07-SUMMARY.md` (parity record, 11 FAIL fields), private `parity-dbfix.json`.
- `~/Dropbox/AILSA-figshare-v4/VERSION-TEXT.md` and its zip (md5 computed locally).

### Secondary (MEDIUM confidence)
- Memory notes `reference_mbp2019_workstation`, `feedback_thresholds_need_ground_truth` (owner rules).

### Tertiary (LOW confidence)
- None used for claims; the official LSD site could not be reached (A5).

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH, no new packages; versions read from both hosts and conda-forge.
- Architecture: HIGH for the code changes (each choke point read in source); MEDIUM for LSD 3.5.3 on macOS and parity equality after the table copy (not executed).
- Pitfalls: HIGH, most were reproduced or measured here (empty hhb, IndexError, hosegen failures, `atom_count` string-length fallback, dangling link, stale figshare package).

**Research date:** 2026-11-29
**Valid until:** about 30 days for the code facts; the host facts (library versions, link state, DB state) change whenever someone touches the hosts, so re-probe them in the first operations task.
