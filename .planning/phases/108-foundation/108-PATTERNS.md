# Phase 108: Foundation - Pattern Map

**Mapped:** 2026-11-29
**Files analyzed:** 27 (new and modified, source + tests + skill text)
**Analogs found:** 25 / 27 (no analog: `ailsa.sanitise` scanner internals, `lsd/validate.py` text checks; partial analogs given)

All excerpts are from the repo at HEAD (`aa47d20`). Test fixtures use synthetic names only (public repo).

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/ailsa/cli/check.py` (new) | CLI command (aggregate probe) | request-response, read-only probes | `src/ailsa/cli/parity.py` + `src/ailsa/record/env.py` | exact (role + json/exit-code convention) |
| `src/ailsa/cli/main.py` (modify: `_COMMANDS`, docstring) | registry | n/a | itself (the `"parity"` entry) | exact |
| `src/ailsa/record/toolrec.py` (maybe modify `EXCLUDED`) | config | n/a | itself line 24 | exact |
| `src/ailsa/cli/sanitise.py` (new) | CLI group (`run`, `check`) | file-I/O batch | `src/ailsa/cli/parity.py` (group, `--format`, exit codes) | role-match |
| `src/ailsa/sanitise/{scan,redact,tokens}.py` (new) | utility | file-I/O, streaming scan | `src/ailsa/record/parity.py` (stdlib-only, soft-fail probes); `tests/test_skill_answer_scan.py` (leak scan precedent) | partial |
| `src/ailsa/cli/lsd.py` (modify: add `validate`) | CLI command | request-response, file read | `lsd_validate_inventory` in same file (L785) | exact |
| `src/ailsa/lsd/validate.py` (new) | utility (pure text checks) | transform | `_validate_and_parse_inventory` (lsd.py L697), `ailsa.case.model.parse_formula` | partial |
| `src/ailsa/cli/database.py` (modify: `generate-bond-pairs`) | CLI command | batch | `generate-hose-stats` (database.py L319) | role-match |
| `src/ailsa/prediction/bond_pair_generator.py` (call only) | service | batch | existing, unchanged | n/a |
| `src/ailsa/detection/detector.py` (`detect_hhb` fix) | service | CRUD read | `detect_hhb` itself, hybridisation `has_data=False` branch | exact |
| `src/ailsa/database/manager.py` (`get_bond_pair_stats_by_formula`) | model/DAO | CRUD read | itself (L1219) | exact |
| `src/ailsa/fragments/searcher.py` (`search` guard) | service | batch filter | itself (L81-164) | exact |
| `src/ailsa/cli/fragment.py` (`search`: `--formula`, env lookup) | CLI command | request-response | itself (L166-300) | exact |
| `src/ailsa/database/finder.py` (env tier for fragments) | utility | lookup | `find_derep_database` (`LUCY_DATABASE` tier) | exact |
| `src/ailsa/processing/peak_picker_2d.py` (empty-result fix) | service | transform | itself (L127, L161) | exact |
| `tests/conftest.py` (`requires_hosegen`) | test config | n/a | `skipif(not HOSEGEN_AVAILABLE)` in `tests/test_cli_database.py` L50 | exact |
| `tests/test_detection_hhb.py` (new) | test | CRUD | `tests/test_validation_detection.py` (`validation_db` fixture) | exact |
| `tests/test_cli_check.py` (new) | test | CLI | `tests/record/test_parity.py` (`_make_db`, `shims`) | exact |
| `tests/test_lsd_validate.py` (new) | test | CLI/transform | `tests/test_cli_lsd.py` (CliRunner on `lsd`) | role-match |
| `tests/test_sanitise.py` (new) | test | file-I/O | `tests/test_skill_answer_scan.py` (leak-scan idea), `tmp_path` trees | partial |
| `tests/test_bond_pair_generator.py`, `tests/test_cli_database.py` (extend) | test | batch | themselves | exact |
| `tests/test_fragment_searcher.py` (extend) | test | batch | itself (`_make_ssc`, `_populate_db`) | exact |
| `tests/test_startup_cost.py` (extend `expected`) | test | n/a | itself L94-108 | exact |
| `tests/test_peak_picker_2d.py`, `tests/test_cli_pick.py` (extend) | test | transform | themselves | exact |
| skill text (9 files, see Shared Patterns) + `tests/skill_files.sha256` | docs/guard | n/a | `tests/test_skill_files_unchanged.py` | exact |
| `scripts/uat_watchdog.py` (add fragment env key, ops) | config | n/a | `REMOTE_DB` use (L~109) | exact |

## Pattern Assignments

### `src/ailsa/cli/check.py` (CLI command, request-response)

**Analog:** `src/ailsa/cli/parity.py` (structure, json/text, exit code 0/1/2) and `src/ailsa/record/env.py` (probes).

**Imports + lazy-import rule** (parity.py L1-16, L56-57). Nothing heavy at module level; import the core inside the function body:
```python
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import click

_FORMAT = click.Choice(["text", "json"])
...
    from ailsa.record import parity as core
```
`rdkit`/`hosegen` probes must be `importlib.util.find_spec` or imports inside the probe function (`tests/test_startup_cost.py` forbids `rdkit scipy nmrglue numpy` after `import ailsa` and after `cli.main(['run','--help'])`; add a similar `check --help` light test).

**Format + exit-code convention** (parity.py L85-104, L179-196): `--format` Choice default per command, JSON via `json.dumps(result, indent=2, sort_keys=True, default=str)`, final `raise SystemExit(code)`; docstring states "Exit 0 equal, 1 differences, 2 probe failed". A failed probe is never read as ok:
```python
    except Exception as exc:  # noqa: BLE001 - a failed probe is exit 2, never "equal"
        probe_error = f"local fingerprint failed: {type(exc).__name__}: {exc}"
```

**Probes to reuse** (env.py): `probe_lsd()`, `probe_outlsd()` (L76-82, return `{"path","version","sha256"}`, path None = missing), `resolve_database_path()` (L138, `LUCY_DATABASE` then `DatabaseFinder.find_hose_database()`), `database_info(path)` (L147, schema_version, compound_count), `command_skill_files()` (L224). All have a 5 s timeout and fail soft.

**Read-only DB probe pattern** (record/parity.py L101-110, L172-190): use `_connect_ro` (read-only + immutable URI, `as_uri()` percent-encoding), `SELECT 1 FROM <table> LIMIT 1` per table (never aggregate; the research measured 52 s for a full aggregate), table names from a fixed whitelist, each probe in its own `try/except sqlite3.Error`:
```python
def _connect_ro(path: Path) -> sqlite3.Connection:
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True, timeout=5)
...
            try:
                row = conn.execute(f"SELECT 1 FROM {_quote_ident(name)} LIMIT 1").fetchone()
            except sqlite3.Error as exc:
                empty_errors[name] = {"error": f"{type(exc).__name__}: {exc}"}
```
Reuse `record.parity._database_section(...)["empty_tables"]` if convenient.

**Registration** (cli/main.py L13-36): add `"check": "ailsa.cli.check:check",` to `_COMMANDS`; add a `check` line to the `\b` block in the group docstring (L97-118); add `"check"` to `expected` in `tests/test_startup_cost.py::test_registry_entries_resolve` (L97-102). Decide on `toolrec.EXCLUDED = frozenset({"run", "skill", "database", "parity"})` (toolrec.py L24); `check` and `sanitise` belong there if they must not record inside runs.

**Do NOT copy** `ailsa lsd check` (lsd.py L25-43): it exits 0 when `outlsd` is missing and has no JSON; the new command must make outlsd required:
```python
    if not lsd_ok:
        raise SystemExit(1)   # outlsd absent -> still exit 0 (the defect)
```

---

### `src/ailsa/cli/lsd.py` -- add `validate` subcommand (CLI command, request-response)

**Analog:** `lsd_validate_inventory` in the same file (L785-860) and helper `_validate_and_parse_inventory` (L697-782).

**Registration + option pattern** (L785-795):
```python
@lsd.command("validate-inventory")
@click.argument("lsd_file", type=click.Path(exists=True))
@click.option("--format", "output_format",
    type=click.Choice(["text", "json"]), default="text", help="...")
def lsd_validate_inventory(lsd_file: str, output_format: str) -> None:
```
**Error-in-JSON pattern** (L805-818): file-read failure emits `{"valid": False, "file": ..., "errors": [{"message","validator"}]}` in JSON mode and `Error: ...` on stderr in text mode, then `raise SystemExit(1)`. For `validate` use the research's contract instead (exit 0 no CRITICAL, 1 CRITICAL, 2 unreadable or not an LSD file); keep the key names `file`, `checks[]`.

**Inventory reuse** (L697): `_validate_and_parse_inventory(lsd_file)` returns the parsed dict, `None` for no block, raises `SystemExit(1)` for v1/malformed/schema error after printing to stderr. In `lsd/validate.py` do not call it from library code (it calls `click.echo` and `SystemExit`); extract with `_extract_inventory_block(content)` and `jsonschema.Draft202012Validator` (L761-782) or catch `SystemExit` at the CLI layer.

**Module-level imports are heavy here** (lsd.py L1-14 imports `ailsa.ranking`, `ailsa.readers`, ...); the logic module `src/ailsa/lsd/validate.py` should stay stdlib-only so tests are fast. Put `from ailsa.case.model import parse_formula` inside functions (it raises `ValueError` on junk, model.py L211-224):
```python
def parse_formula(formula: str) -> dict[str, int]:
    ...
    if not re.fullmatch(r"([A-Z][a-z]?\d*)+", text):
        raise ValueError(f"not a molecular formula: {formula!r}")
```
LSD syntax for the checks: `MULT n El hyb nH`, `HSQC a b`, `HMBC a b`, `HMBC (a b) h`, `DEFF Fn "file"`, `FEXP "..."` (see `tests/fixtures/form_tolerance`, `tests/test_lsd_grouping_syntax.py`, `tests/test_lsd_form_tolerance.py` for real line shapes). The check list (14 checks) is in RESEARCH Q6; its source snippets are in `references/validation-checks.md` (e.g. `grep -c "^DEFF F"` L48, `grep -c "^FEXP"` L49) and `references/inventory-validation.md`.

---

### `src/ailsa/cli/database.py` -- add `generate-bond-pairs` (CLI command, batch)

**Analog:** `generate-hose-stats` (database.py L319-460).

**Option/decorator + lazy import pattern** (L319-325, L421-433):
```python
@database.command("generate-hose-stats")
@click.option("--db", type=click.Path(path_type=Path), default=DEFAULT_DB_PATH, help=...)
...
    import time
    from ailsa.prediction.hose import HOSEGEN_AVAILABLE
    if not HOSEGEN_AVAILABLE:
        click.echo("Error: hosegen library not available.", err=True)
        raise click.Abort()
    # PKG-05: an explicit --db is honoured as given; the default picks up an
    # existing legacy-named database in place of the new default path.
    if click.get_current_context().get_parameter_source("db") == ParameterSource.DEFAULT:
        db = DatabaseFinder.resolve_default_derep_path()
```
Bond pairs do NOT need hosegen (RDKit only), so omit the hosegen gate. Use `required=True`, `click.Path(exists=True, path_type=Path)` for `--db` as in RESEARCH Code Examples (never `create_tables()` on an existing schema-7 DB, which rewrites `schema_version` to the code constant 6 -- see manager.py ~L90); use `CREATE TABLE IF NOT EXISTS bond_pair_stats` statements from `database/schema.py`. Loud failure idiom (`database info`, L172): `raise click.ClickException("...")`.

**Generator to call** (existing, tests at `tests/test_bond_pair_generator.py` L88-140): `BondPairStatsGenerator(mgr).populate_database(...)`; counters `compounds_processed`, `compounds_failed`. `database` is in `toolrec.EXCLUDED` already.

**Test pattern** (extend `tests/test_bond_pair_generator.py` L88-139, synthetic compounds):
```python
with tempfile.TemporaryDirectory() as tmpdir:
    db_path = Path(tmpdir) / "test.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        compound1 = CompoundRecord(name="hydroxylamine", smiles="NO", formula="H3NO", carbon_count=0)
        compound1.shifts = [ShiftRecord(shift_ppm=0.0)]
        db.insert_compound(compound1)
```
and CLI invocation per `tests/test_cli_database.py` (`CliRunner().invoke(cli, ["database", ...])`, help-listing test at L28-35 must also list `generate-bond-pairs`; also `tests/test_cli_database_help.py`).

---

### `src/ailsa/detection/detector.py` -- `detect_hhb` fix (service, CRUD read)

**Analog:** the function itself (L266-346) and the honest empty branch already used in the same function:
```python
if total_compounds == 0:
    return HHBResult(formula=formula, threshold=threshold, has_data=False,
                     warning=f"Formula '{formula}' not found in database")
```
**Core change:** insert `_bond_pair_table_usable()` (RESEARCH Pattern 1) after the `has_heteroatoms` early return (L291-296) and before `self._db.get_bond_pair_stats_by_formula(formula)` (L299); return `HHBResult(..., has_data=False, warning="... run ailsa database generate-bond-pairs")`. The buggy branch to leave only for a usable table is L319-328 (`has_data=True` with empty lists). Use `self._db.connection.cursor()` as at L305.

**Manager side** (manager.py L1219-1260): the `try: cursor.execute(...) ... except sqlite3.OperationalError: return []` swallows a missing table; the usable-check must run before it (or the except must stop hiding the cause).

**CLI is already correct** (cli/detect.py L316-334): prints `result.model_dump_json(indent=2)` and the warning on stderr, exit 0; an exception gives exit 1 with `Error: ...`. Do not change; just ensure the warning text names the fix.

**Test pattern:** `tests/test_validation_detection.py` L17-60 (`validation_db` fixture: `DatabaseManager(db_path)`, `db.create_tables()`, raw `INSERT INTO ... VALUES` through `db.connection.cursor()`); `TestHHBDetection` at L297+ shows how the existing HHB tests seed `bond_pair_stats`. New `tests/test_detection_hhb.py` cases: table missing (create DB, `DROP TABLE bond_pair_stats`), table empty, populated with formula present/absent/HHB-free. Schema-3 style regressions for hybridisation/neighbours extend `tests/test_detection_hybridisation.py` / `tests/test_detection_neighbours.py`.

---

### `src/ailsa/fragments/searcher.py` + `src/ailsa/cli/fragment.py` -- D-02 guard, `--formula`, env lookup

**Analog:** the functions themselves.

**Choke point to edit** (`FragmentSearcher.search`, searcher.py L81-164): add keyword `max_heavy_atoms: int` next to `min_atom_count`; in the fine-matching loop (L141-149):
```python
records = self._db.get_ssc_by_id(chunk_ids)
for record in records:
    if record.atom_count < min_atom_count:
        continue
    match = self._fine_match_record(record, sorted_query, dev_threshold, avgdev_threshold)
```
add a skip on `heavy_atoms_from_smiles(record.smiles) >= max_heavy_atoms` (count from SMILES via `Chem.MolFromSmiles(smiles, sanitize=False)`; unparseable -> drop and count for `--verbose`; never trust `record.atom_count`, 29 % of rows store `len(smiles)`). Import RDKit inside the function, not at module level in CLI. Verbose statistics print to stderr in the existing style (`print(..., file=sys.stderr)`, L120-124, L153-157).

**CLI (fragment.py L166-300)**: option block and ordering to copy: existing `--shifts`, `--db` with `ParameterSource.DEFAULT` detection (L192-193) then `find_default_fragments_db()`. Add:
```python
@click.option("--formula", required=True, help="Molecular formula; fragments must have fewer heavy atoms.")
```
`required=True` gives the loud usage error (exit 2). Derive heavy atoms as `sum(n for el, n in parse_formula(formula).items() if el != "H")` (`ailsa.case.model.parse_formula`) and convert `ValueError` to `click.UsageError`. After the search assert all hits are `< heavy` and `raise click.ClickException(...)` otherwise. Existing error style in this command is `click.echo("Error: ...", err=True); raise click.Abort()` (L196-217); the new checks should prefer `click.ClickException`/`UsageError` (exit codes 1/2, message on stderr). JSON output dict (L249-256) gets `heavy_atom_fraction` of the top hit and `max_heavy_atoms` keys.

**Env var lookup** (finder.py L129-146 is the pattern; `find_default_fragments_db` is fragment.py L46-57):
```python
env_db = os.environ.get("LUCY_DATABASE")
if env_db:
    env_path = Path(env_db)
    if env_path.exists() and env_path.suffix == ".db":
        return env_path
```
Copy this as a first tier in `find_default_fragments_db()` for `LUCY_FRAGMENTS_DATABASE` (name ends in `_DATABASE`, so `tests/case-benchmark/team_driver.py` ~L835 already forwards it). Tier 1 of `find_database` is cwd-relative `data/reference` (finder.py L63-67), the origin of the Sheldon not-found failure.

**Test pattern** (extend `tests/test_fragment_searcher.py`): helpers `_make_ssc(smiles, shifts, bitset)` (L38-52) and `_populate_db(db, records)` (L~63). Note `_make_ssc` sets `atom_count=len(shifts)`; guard tests need a record whose stored `atom_count` disagrees with its SMILES. Use `monkeypatch.setenv` for the env tier (see `tests/test_database_finder.py`).

---

### `src/ailsa/processing/peak_picker_2d.py` -- empty-result guard (service, transform)

**Analog:** itself, both `ng.peakpick.pick(...)` calls at L127-136 (positive) and L161-170 (negative, `detect_negative=True`). Wrap both in the `_pick_table` helper from RESEARCH Code Examples (returns `[]` when nothing exceeds the threshold, else the original call with identical kwargs). The following loops `for row in pos_result:` / `for row in neg_result:` already handle an empty iterable. The threshold used is `abs_threshold` (L120-122); the negative call passes `nthres=-abs_threshold`.

**Tests:** extend `tests/test_peak_picker_2d.py` with random-noise data and a huge threshold; `tests/test_cli_pick.py` for "no peaks above threshold", `count: 0`, exit 0 in text and JSON. Fixtures: `sample_spectrum_2d` in `tests/conftest.py` L81-96.

---

### `tests/conftest.py` -- `requires_hosegen` marker (test config)

**Analog:** the inline pattern in `tests/test_cli_database.py` L17, L50 and `tests/test_hose_stats_generator.py` L17, L77, L214, L449:
```python
from ailsa.prediction.hose import HOSEGEN_AVAILABLE
@pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not available")
```
Current `tests/conftest.py` (147 lines) has only fixtures (imports `numpy`, `pytest`, `ailsa.models`); it has no markers and no `pytest_configure`. Add `requires_hosegen = pytest.mark.skipif(not HOSEGEN_AVAILABLE, reason="hosegen not installed")` at module level; test modules import it with `from tests.conftest import requires_hosegen` (tests is a package: `tests/__init__.py` exists, and `tests/record/test_parity.py` already does `from tests.record.conftest import make_shim`). Apply to classes in `tests/test_ranking.py` (19 failures), `tests/test_prediction.py` (20), and `tests/test_ranking_assigned.py::test_correct_assignment_wins`. Reproduce a hosegen-less env with a `sitecustomize.py` that sets `sys.modules["hosegen"] = None` (RESEARCH Q9).

---

### `tests/test_cli_check.py` (new, test, CLI)

**Analog:** `tests/record/test_parity.py` (L1-45).

**Imports and fixtures** to copy:
```python
from tests.record._fake_ssh import install_fake_ssh
from tests.record.conftest import make_shim

def _make_db(path: Path, *, extra_index: bool = False) -> Path:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE compounds (id INTEGER PRIMARY KEY, name TEXT)")
    ...
    conn.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("CREATE TABLE bond_pair_stats (id INTEGER PRIMARY KEY, x TEXT)")

@pytest.fixture
def shims(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "shims"
    lsd = make_shim(bin_dir, "LSD", "#!/bin/sh\necho 'LSD-3.5.3'\nexit 1\n")
    outlsd = make_shim(bin_dir, "outlsd", "#!/bin/sh\nexit 0\n")
```
This is how tests build synthetic SQLite DBs here: raw `sqlite3` with minimal tables (parity) or `DatabaseManager(...).create_tables()` + raw INSERTs (detection, bond pairs). For `ailsa check` use the second form with hand-picked columns (`hose_stats` with `sp2_count`, `has_oxygen_neighbor`) plus one DB with those columns zero, one without `bond_pair_stats` rows, one without fragment DB, `PATH` manipulation via `monkeypatch.setenv("PATH", ...)` for LSD/outlsd missing. Skills use `CliRunner().invoke(cli, ["check", "--format", "json"])` (see `tests/test_cli_lsd.py` L1-10 for `CliRunner` imports) and parse `result.output`.

---

### `src/ailsa/sanitise/*` and `src/ailsa/cli/sanitise.py` + `tests/test_sanitise.py` (utility/CLI, file-I/O)

**Closest analogs (partial):** `tests/test_skill_answer_scan.py` (a real-key leak scan kept out of the repo; fails rather than skips on the maintainer checkout) for the check idea; `src/ailsa/record/parity.py` for stdlib-only soft-fail style; `cli/parity.py` for group + `--format` + exit codes (0 clean / 1 leaks / 2 usage or I/O error). No existing code walks a dataset tree and scans bytes in several encodings, renames directories, or opens archives: planner uses RESEARCH Q7 design. `tests/record/test_dataset_untouched.py` and `tests/record/test_dataset_fingerprint.py` show how existing tests build and compare a fake dataset tree under `tmp_path`; copy that for the synthetic Bruker tree. Registration as in `check.py` (`"sanitise": "ailsa.cli.sanitise:sanitise"`), plus `toolrec.EXCLUDED`.

Rules that apply from the repo: never put real names in tracked files; failure output prints token number and location only; "cannot read a file" is a failure (exit 2), mirroring "a failed probe is never read as ok" in cli/parity.py.

---

## Shared Patterns

### CLI output and exit codes
**Source:** `src/ailsa/cli/parity.py` L44-196; `src/ailsa/cli/detect.py` L316-334; `src/ailsa/cli/lsd.py` L805-818.
- `--format` is `click.Choice(["text", "json"])` on every new command.
- JSON mode prints one JSON document to stdout; warnings and errors go to stderr (the agents parse stdout; `src/ailsa/cli/main.py` `lucy_deprecated` docstring states stdout stays byte-identical).
- Hard failures: `raise SystemExit(n)` after a message (`parity`) or `raise click.ClickException(...)` (`database info`). Pick: 0 ok, 1 findings/failed required check, 2 usage or probe failure.

### Lazy imports / startup cost
**Source:** `src/ailsa/cli/main.py` L11-36, L39-84; `tests/test_startup_cost.py` L12-35, L68-73.
`LazyGroup` imports a module only when its command is used, but a command module is imported on `--help` and on invocation, so keep module-level imports of new `cli/*.py` files to `click`, `json`, `pathlib`, stdlib (as `cli/parity.py` does). Heavy imports (`rdkit`, `numpy`, `scipy`, `nmrglue`) go inside the function. Note `cli/lsd.py` and `cli/fragment.py` already import heavy modules at module level, so put new logic into separate light modules (`lsd/validate.py`, `sanitise/`, `record/`-style) and import them inside the command function.

### Lookup of the reference DB
**Source:** `src/ailsa/database/finder.py` (`find_derep_database` L129-146, `find_database` L36-109), `src/ailsa/record/env.py` L138-144 (`resolve_database_path`), `src/ailsa/cli/database.py` `info` L169-177.
Every command, and the skill text, must find the DB through the finder (env var first, then tiers), never through a fixed relative path (folded todo: `commands/status.md` currently runs `ailsa database info data/reference/ailsa-derep.db`). `ailsa database info` with no argument already does it:
```python
resolved = DatabaseFinder.find_derep_database()
if resolved is None:
    raise click.ClickException("No reference database found (looked for ...). Run 'ailsa database download'.")
```

### Read-only SQLite probes
**Source:** `src/ailsa/record/parity.py` L101-110, L172-190.
Open with `?mode=ro&immutable=1`, parameterised queries, table names only from a fixed list (`_quote_ident`, `SAFE_TABLE`), per-probe `try/except sqlite3.Error`, `LIMIT 1` rather than aggregates.

### Synthetic data in tests (public repo)
**Source:** `tests/test_validation_detection.py` L17-60, `tests/test_bond_pair_generator.py` L88-139, `tests/record/test_parity.py` L18-45, `tests/test_fragment_searcher.py` L38-70. Always `tmp_path`/`tempfile` DBs; invented compound names; SMILES for trivial molecules (`"NO"`, `"NN"`, `"CCO"`); never real dataset identities.

### Optional-dependency skip marker
**Source:** `tests/test_cli_database.py` L50 / `tests/test_hose_stats_generator.py` L77 (inline) -> centralised `requires_hosegen` in `tests/conftest.py`.

### Hash-guarded skill text
**Source:** `tests/test_skill_files_unchanged.py` L1-30 (guard), `tests/skill_files.sha256` (29 lines, `./path` entries), `tests/test_skill_frontier.py` (lint).
All edits under `src/ailsa/skills/ailsa/` happen in ONE plan, then regenerate once in the same commit (run from repo root):
```bash
(cd src/ailsa/skills/ailsa && find . -name '*.md' ! -name CHANGELOG.md | LC_ALL=C sort \
    | xargs shasum -a 256) > tests/skill_files.sha256
```
Files: `commands/status.md` (currently three checks: `ailsa --version`, `ailsa lsd check`, `ailsa database info data/reference/ailsa-derep.db`; reduce to `ailsa check --format json` + render), `commands/case.md` (validate_prerequisites steps 1-3), `commands/sanitise.md` (its objective says "There is no CLI command for sanitisation"; rewrite), `agents/ailsa-devils-advocate.md` (L339-382 checks workflow), `references/validation-checks.md`, `references/inventory-validation.md`, `references/lsd-search.md` (L34), `references/constraint-inventory.md` (L114, L152), `agents/ailsa-lsd-engineer.md` (L293): every `ailsa fragment search` call needs `--formula`. Add a `CHANGELOG.md` line (excluded from the hash). Lite skill (`ailsa-lite`) has its own guard (`tests/test_skill_lite.py`); only FLOW-02 (Phase 109) touches it. `tests/test_skill_answer_scan.py` is local-only.

### Registry/doc touch points for a new CLI command
`src/ailsa/cli/main.py` `_COMMANDS` + group docstring; `tests/test_startup_cost.py::test_registry_entries_resolve` `expected` set and `test_help_lists_new_groups`; `tests/test_cli_main.py`; `toolrec.EXCLUDED`; README/`docs/` command lists (grep `ailsa parity` for places a command is listed).

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `src/ailsa/sanitise/scan.py` (byte/UTF-16/zip/path-component scan, token masking) | utility | streaming file scan | No existing tree scanner or redactor; use RESEARCH Q7 design. Style analog only (`record/parity.py`, stdlib-only, soft-fail). |
| `src/ailsa/lsd/validate.py` (the 14 raw-text `.lsd` checks) | utility | transform | `ailsa.case.checks.check_problem` works on the `Problem` model, not raw text (do not reuse; `parse_formula`, `HETERO_MAX_H` reusable). Source of truth for each check is the shell snippets in `references/validation-checks.md` and `references/inventory-validation.md`. |

Ops-only items with no code analog (pure host operations, see RESEARCH Operations Plan): Sheldon bond-pair build, vitus env/LSD 3.5.3, fragment DB install, figshare package (owner uploads). The watchdog env key goes next to `REMOTE_DB` in `scripts/uat_watchdog.py` (~L109).

## Metadata

**Analog search scope:** `src/ailsa/cli/`, `src/ailsa/record/`, `src/ailsa/database/`, `src/ailsa/detection/`, `src/ailsa/fragments/`, `src/ailsa/processing/`, `tests/`, `tests/record/`, skill text under `src/ailsa/skills/ailsa/`
**Files scanned/read:** about 25 (full or targeted)
**Pattern extraction date:** 2026-11-29
**Not verified in this pass:** exact line numbers of `scripts/uat_watchdog.py` and `team_driver.py` (taken from RESEARCH), `tests/test_cli_pick.py` / `tests/test_peak_picker_2d.py` fixtures (not opened).
