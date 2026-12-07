# Phase 109: Rework the CASE workflow - Pattern Map

**Mapped:** 2026-12-07
**Files analyzed:** 24 new/modified code, test and doc files, plus the skill text set
**Analogs found:** 22 / 24 (two with no real analog, see end)

Paths are relative to the repo root `/Users/steinbeck/Dropbox/develop/lucy-ng`. Line numbers were read on 2026-12-07 at HEAD `6ed54557`.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/ailsa/record/gates.py` (NEW) | utility (pure record readers + refusal writer) | event-driven (reads `events.jsonl`, appends one event) | `src/ailsa/record/finalize.py` (`FinalizeRefused`, `_payload`, `read_events` loops) | role-match |
| `src/ailsa/record/toolrec.py` `invoke_recorded` (gate 3) | middleware (dispatcher hook) | request-response | itself, lines 214-242 | exact (modify) |
| `src/ailsa/cli/lsd.py` `lsd_run` (gate 1), `lsd_validate --approve`, ranking margin | controller (Click command) | request-response | itself; `_begin_record` lines 46-82 | exact (modify) |
| `src/ailsa/record/finalize.py` `finalize_run` (gate 2) | service | request-response + record read | itself, lines 57, 289-330 | exact (modify) |
| `src/ailsa/cli/run.py` (`run gate ...`, mechanics `--flow`) | controller | request-response | `run finalize` command, lines 440-475 | exact |
| `src/ailsa/record/events.py` (no change to types; `gate.result`/`validation.result` already declared) | model | n/a | `REQUIRED_PAYLOAD` lines 160-195 | exact |
| `src/ailsa/record/render.py`, `fold.py` (gate line, fold handler) | transform | transform | existing handlers for `validation.result`-style types | role-match |
| `src/ailsa/record/mechanics.py` (channels, gates, `--flow`, refusal not "unusable") | service (pure reader) | batch/transform | `_messages` lines 253-286; `_tools` lines 495-520 | exact |
| `src/ailsa/readiness.py` (`--require-accurate`) | service | request-response | `_probe_shiftpred_accurate` lines 239-255 | exact |
| `src/ailsa/record/parity.py` (`accurate_loads`, `torch_version`) | service | request-response | `_prediction_section` lines 257-273 | exact |
| `src/ailsa/ranking/{assigned,models}.py`, `rankrec.py` (margin block) | utility/model | transform | `ranking/posterior.py` `order_indices` lines 79-90; `AssignedCandidate` | role-match |
| `src/ailsa/database/manager.py` `iter_compounds_with_shifts*` | service (DB iterator) | batch/streaming | itself, lines 380-430 and 1105-1155 | exact (modify) |
| `src/ailsa/prediction/stats_generator.py`, `src/ailsa/fragments/extractor.py` | service | batch | consumers of the iterators, lines 374-411 and 396-413 | exact (verify only) |
| `tests/case-benchmark/team_driver.py` (WR-01..06) | utility (driver) | event-driven (poll loop) | itself | exact (modify) |
| `tests/test_team_driver.py` | test | n/a | itself | exact |
| `src/ailsa/skills/ailsa/commands/case.md` | skill text (coordinator) | n/a | itself | exact (rewrite) |
| `src/ailsa/skills/ailsa/agents/*.md` (5) | skill text | n/a | themselves | exact (rewrite) |
| `src/ailsa/skills/ailsa/references/*.md` (+ `INDEX.md`, `CHANGELOG.md`) | skill text | n/a | themselves | exact (rewrite) |
| `tests/skill_files.sha256` | guard manifest | n/a | itself; regeneration command in `tests/test_skill_files_unchanged.py:9` | exact |
| `tests/test_skill_frontier_record.py` (rewrite `test_init_before_first_spawn`) | test | grep-contract | itself, lines 133-146 | exact |
| `tests/record/test_gates.py`, `test_finalize_gates.py`, `test_gate_coordinator.py`, `tests/test_lsd_run_gate.py` (NEW) | test | request-response | `tests/record/test_tool_recording.py`, `test_finalize.py`, `_fixture_record.py` | role-match |
| tests extended: `test_mechanics.py`, `test_lsd_validate.py`, `test_cli_check.py`, `test_parity.py`, `test_ranking_posterior.py`, `test_database.py` | test | n/a | themselves | exact |
| `.planning/phases/109-*/109-RULES.md` (NEW) + private evidence TSV | doc | batch | `scripts/skill_rule_inventory.py` output | partial |
| test-set draw (NEW small script or `--test-set` mode) | utility | batch | `tests/case-benchmark/draw_eval_sample.py` | role-match |

## Pattern Assignments

### `src/ailsa/record/gates.py` (utility, event-driven, NEW)

**Analog:** `src/ailsa/record/finalize.py` (refusal exception, payload accessor, read-and-scan of events) and `src/ailsa/record/log.py` (agent id from env, actor stamping).

**Payload accessor and refusal type to reuse or mirror** (`finalize.py` lines 57-64):
```python
_TOOL = {"kind": "tool", "name": "ailsa run finalize"}

class FinalizeRefused(Exception):
    """The declaration is refused; the message says what to do."""

def _payload(ev: dict[str, Any]) -> dict[str, Any]:
    p = ev.get("payload")
    return p if isinstance(p, dict) else {}
```

**Read-the-log pattern** (`finalize.py` ~line 305): `events = read_events(run)["events"]` with `from ailsa.record.log import append_event, read_events`.

**Caller identity** (`log.py` lines 44-54). The writer stamps the agent id itself for actor kind `tool` (`log.py:308-309`), so `append_event(..., actor={"kind": "tool", "name": "ailsa gate"})` is enough:
```python
AGENT_ID_ENV = "AILSA_AGENT_ID"
AGENT_ID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}\Z")

def agent_id_from_env(env=None) -> str | None:
    value = (os.environ if env is None else env).get(AGENT_ID_ENV)
    if value is not None and AGENT_ID_RE.fullmatch(value):
        return value
    return None
```

**Id to role table:** copy the `agent.spawned` fold from `mechanics._tables` (`mechanics.py:73-91`) and `_agent_label` (`:99-105`); coordinator aliases `main`, `team-lead`, `coordinator` (`mechanics.py:24`). Unknown or absent id means "unattributed: fail open" (research Pattern 2).

**Frontier-run switch, sketch from research** (key on `run.created.request.skill == "ailsa"`; written in `runinit.py:427-435`, `launcher.py:255-264`):
```python
def frontier_run(run_dir) -> bool:
    for ev in read_events(run_dir)["events"]:
        if ev.get("type") == "run.created":
            return ((ev.get("payload") or {}).get("request") or {}).get("skill") == "ailsa"
    return False
```

**Refusal writer** (research sketch; note exit code 3, not 1, so mechanics does not count it as unusable):
```python
def refuse(run_dir, gate, missing, **extra) -> NoReturn:
    append_event(run_dir, "gate.result", {"gate": gate, "verdict": "refused", "missing": missing, **extra},
                 actor={"kind": "tool", "name": "ailsa gate"})
    click.echo(f"ailsa: {gate} refused: {missing}", err=True)
    raise SystemExit(3)
```

**Error handling:** every read in `gates.py` must be wrapped so a corrupt log or any exception fails open with one `warning.raised` (D-03 stall risk). Mirror the recording-failure style in `toolrec.py` `_record` (lines 235-242): `except Exception as exc: print(f"ailsa: record write failed: {exc}", file=sys.stderr)`. Required test names: `test_gates.py -k open`.

---

### `src/ailsa/record/toolrec.py` `invoke_recorded` (middleware, request-response) - gate 3

**Analog:** the function itself, lines 214-242, plus `EXCLUDED` at line 21.

**Insertion point:** after `ref` is resolved and before `invoke(ctx)`:
```python
def invoke_recorded(invoke, ctx):
    argv = _pending_argv(ctx)
    name = argv[0] if argv else ""
    if not name or name in EXCLUDED or "--help" in argv or "--version" in argv:
        return invoke(ctx)
    try:
        ref = current_run_for_tool(name)
    except Exception:
        ref = None
    if ref is None:
        return invoke(ctx)
    # <-- gate 3 here: frontier_run(ref.run_dir) and caller_role == "main" and words in DENIED
    ...
    try:
        return invoke(ctx)
    except BaseException as exc:
        exit_code = _exit_code(exc)
        raise
    finally:
        sys.stdout = real_stdout
        _record(ref, argv, exit_code, started, counter, before)
```
Words match uses the first two non-option words (as `toolrec._actor_name`). Denied set: `pick 1d|2d|hsqc|hmbc`, `lsd run`, `lsd rank`, `pylsd run`. The dispatcher wraps `LazyGroup.invoke` in `src/ailsa/cli/main.py` lines 82-86:
```python
def invoke(self, ctx: click.Context) -> Any:
    from ailsa.record.toolrec import invoke_recorded
    return invoke_recorded(super().invoke, ctx)
```
Note `run` is in `EXCLUDED` (`toolrec.py:21`), so `run finalize` gets no tool event: gate 2 must write its own `gate.result` before raising.

---

### `src/ailsa/cli/lsd.py` `lsd_run` (controller, request-response) - gate 1

**Analog:** `lsd_run` lines 206-290 and `_begin_record` lines 46-82.

**Where the check goes:** after host/LSD availability checks, before `_begin_record(...)` (lsd.py ~line 271). Reuse the lookup the record already uses:
```python
from ailsa.record.resolve import current_run_for_tool
run = current_run_for_tool("lsd run")
if run is None:
    return None, None
```
Hash the bytes once, with the same function as `copy_into_run` (`artefacts.py:72-85`, `fsutil.sha256_bytes`), so the value equals `lsd.input.registered.lsd_sha256` (`lsdrec.py:127-222`). Re-hash at register time to close the race (Pitfall 4).

**Error style used in this file** (lines ~237-243): `click.echo(f"Error: {exc}", err=True); raise SystemExit(1)`. Gate refusals use exit 3 via `gates.refuse`.

---

### `src/ailsa/cli/lsd.py` `lsd_validate --approve` (controller, request-response)

**Analog:** `lsd_validate` lines 1484-1558. Add one option and one record write at the end; keep the exit-code contract (0 no CRITICAL, 1 CRITICAL, 2 unreadable):
```python
@click.option("--format", "output_format", type=click.Choice(["text", "json"]), default="text", ...)
def lsd_validate(lsd_file, previous, formula, iteration, output_format):
    ...
    report = validate_file(lsd_file, formula=formula, iteration=iteration, inventory=inventory, ...)
    ...
    raise SystemExit(report.exit_code())
```
New behaviour: always append `validation.result {validator, verdict, checks}` (declared at `events.py:171`, no writer today); only if no CRITICAL and caller is the DA (or unattributed) append `gate.result {gate:"solver-input", verdict:"approved", lsd_sha256, path}`. The hash comes from the bytes already read at the top of this function (`Path(lsd_file).read_bytes()`).

---

### `src/ailsa/record/finalize.py` `finalize_run` (service, request-response) - gate 2

**Analog:** itself. Refusals today: raise `FinalizeRefused(msg)`; the CLI prints `ailsa: <msg>` and exits 1 (`run.py:466-468`):
```python
except FinalizeRefused as exc:
    click.echo(f"ailsa: {exc}", err=True)
    raise SystemExit(1) from None
```
Gate 2 slots in next to the candidate/ranking checks (`check_ranking` lines 156-204), applying only to `proposal` and `proposal_under_determined` (`OUTCOMES_NEEDING_CANDIDATE` in `events.py`). Before raising, `append_event(run, "gate.result", {"gate": "final-checks", "verdict": "refused", "missing": ...}, actor=_TOOL)`. Verdicts are matched against the declared candidate and ranking id (a verdict for an earlier `ranking_id` does not count). Keep the CLI path exit-code convention in mind: research proposes exit 3 for gate refusals; `FinalizeRefused` currently maps to 1. Choose one and keep mechanics consistent (mechanics excludes only code 3 from "unusable", but `run` is not tool-recorded anyway).

---

### `src/ailsa/cli/run.py` `run gate ident|coverage` and mechanics flag (controller)

**Analog:** `run finalize` (lines ~440-475) for option parsing, run lookup and error echo:
```python
from ailsa.record.resolve import SESSION_ENV, find_active_run
ref = find_active_run(run_ref)
if ref is None:
    message = f"run not found: {run_ref}" if run_ref else NO_RUN_MESSAGE
    click.echo(f"ailsa: {message}", err=True)
    raise SystemExit(1)
```
`mechanics` command entry is at `run.py:809-847`. Add `--flow` there; leave `--gate` criteria unchanged (Phase 110 comparability).

---

### `src/ailsa/record/mechanics.py` (service, transform)

**Analog:** `_messages` lines 253-286 for channel counts and `_tools` lines 495-520 for refusal exit codes.

**Message matrix to extend** (keys are `"<label> -> <label>"`; channels are lookups in `matrix`):
```python
sk, sl = _classify(p.get("from"), t)
rk, rl = _classify(p.get("to"), t)
...
key = f"{sl} -> {rl}"
matrix[key] = matrix.get(key, 0) + 1
if sk == "coordinator" and rk == "specialist": c2s += 1
elif sk == "specialist" and rk == "coordinator": s2c += 1
elif sk == "specialist" and rk == "specialist" and sl != rl: s2s += 1
```
**Refusal is not an unusable tool result** (`mechanics.py:~511`, insert before the `bad(label, "exit_code")` branch):
```python
code_ = p.get("exit_code")
if code_ != 0:
    bad(label, "exit_code")
elif outcomes: ...
```
Add `if code_ == GATE_REFUSED_EXIT: row(label)["refused"] += 1; refusals += 1; continue`.

**Test fixture to extend** (`tests/record/test_mechanics.py` lines 20-80): `IDS`, `NAMES`, `add`, `msg`, `team_record(tmp_path)` build a full team record from `build_fixture_record`; add messages with `msg(run, IDS["ailsa-lsd-engineer"], "devils-advocate")` and `gate.result` events via `add(run, "gate.result", {...})`.

---

### `src/ailsa/readiness.py` `ailsa check --require-accurate` (service)

**Analog:** `_probe_shiftpred_accurate`, lines 239-255. Today it only warns:
```python
def _probe_shiftpred_accurate(_ctx):
    fix = "install torch (CPU) from https://download.pytorch.org/whl/cpu"
    try:
        import torch  # noqa: F401
    except ImportError:
        return _warn("shiftpred-accurate", "torch not installed; only needed for --backend shiftpred-accurate", fix)
    try:
        sb.ShiftpredPredictor("accurate").predict_from_smiles("CCO")
    except sb.ShiftpredUnavailable as exc:
        return _warn("shiftpred-accurate", str(exc).split("\nFix:")[0].strip(), fix)
    return _ok("shiftpred-accurate", False, "accurate tier loads and predicts")
```
For the skill flag, return `_fail("shiftpred-accurate", True, detail, fix)` (the helpers `_ok`, `_warn`, `_fail` are used the same way in `_probe_shiftpred` just above, lines 218-237). `_PROBES` is at ~line 425. Plain `ailsa check` keeps the warn. Tests: `tests/test_cli_check.py` uses an `env` fixture (`class _Env`) and tests like `test_lsd_missing(env, monkeypatch)` at line 156.

---

### `src/ailsa/record/parity.py` (service, request-response)

**Analog:** `_prediction_section`, lines 257-273. Add two fields, built the same way `_probe_shiftpred_accurate` loads:
```python
tier = DEFAULT_BACKEND.removeprefix("shiftpred-")
predictor = sb.ShiftpredPredictor(tier)
models = {**sb.verify_models("fast"), **sb.verify_models("accurate")}
return {
    "default_backend": DEFAULT_BACKEND,
    "shiftpred_version": predictor.version,
    "tier": predictor.tier,
    "model_sha256": dict(sorted(models.items())),
    "scoring_sha256": predictor.scoring_sha256,
}
```
Add `accurate_loads` (construct `ShiftpredPredictor("accurate")`, predict `CCO`) and `torch_version`. A failure raises, and becomes an `error` entry via the soft probe (exit 2): the new field must honour the review CR-01 rule (probe errors never read as equal). `KEY_LIBRARIES` (`parity.py:48-58`) already lists `torch`; `libraries` is MUST-EQUAL (`:79`).

---

### `src/ailsa/ranking/{assigned,models}.py`, `rankrec.py` (margin block)

**Analog:** `ranking/posterior.py` `order_indices` (lines 79-90) shows the rule that margin must come from the raw `log_evidence`, never rounded posteriors:
```python
def order_indices(log_evidence, maes, keys):
    """... Callers pass the raw values from score, never the rounded posterior stored for display ..."""
    return sorted(range(len(log_evidence)), key=lambda i: (-log_evidence[i], maes[i], keys[i]))
```
Per-candidate fields already exist on `AssignedCandidate` (`assigned.py` ~lines 53-70: `mae`, `within_tolerance`, `max_error`, `posterior`, `log_evidence`, plus `AtomError.sigma/status/support`). Add one shared helper returning `{log_evidence_gap, posterior_1, posterior_2, mae_gap, n_candidates}` (`None` for fewer than two candidates or HOSE backend), called from `lsd.py` `--assigned` data (~`:1103-1112`), nearest-line JSON (`:696-747`) and `rankrec.py` (`build_ranking_artefact` `:239-309`, nearest-line `:443-508`). Keep `RankedSolution.quality_label` (`models.py:112-125`); the skill stops citing it.

---

### `src/ailsa/database/manager.py` `iter_compounds_with_shifts*` (service, streaming) - atom-index fix

**Analog:** both iterators are near-identical; fix both at the single choke point.

**Current shape** (`manager.py:381-430` and `1105-1155`; identical shift query in both):
```python
cursor.execute("SELECT id, smiles FROM compounds WHERE smiles IS NOT NULL AND smiles != '' ORDER BY id")
...
shift_cursor.execute(
    "SELECT atom_index, shift_ppm FROM shifts WHERE compound_id = ?", (compound_id,),
)
shifts = [(r["atom_index"], r["shift_ppm"]) for r in shift_cursor.fetchall()]
```
Change: add `source` to the compound SELECT and subtract 1 from `atom_index` for `source = 'coconut'` (1-based, `schema.py:10-14`, `shiftpred_import.py:271`); leave NMRShiftDB rows after checking one row (A8). Do not renumber stored data (v6 is published).

**Consumers (verify only, no change expected):** `stats_generator.py:374-411` uses `mol.GetAtomWithIdx(atom_idx)` and `generate_for_atom(mol, atom_idx, radius)` (0-based RDKit); `extractor.py:396-413` passes `(idx, ppm)` to `extract_fragments_for_compound(smiles, indexed)`.

**Test pattern:** `tests/test_database.py` and `tests/test_database_shiftpred_import.py` build tiny temp DBs. Required invariant test: every COCONUT row minus 1 is a carbon of the stored SMILES whose implicit H count equals `shifts.hydrogen_count`.

---

### `tests/case-benchmark/team_driver.py` (utility, event-driven) and `tests/test_team_driver.py`

**Analog:** the file itself; fixes are listed in `107-REVIEW.md` WR-01..WR-06 and mapped to line ranges in research Q8 (`team_driver.py:85,287,455-478` WR-01; `:151-168,418-428,506-517,580-584` WR-02; `:256-265,296-301,369-376,413-436` WR-03; `:65,345-347,429-431,586-588` WR-04; `:86,438-442,612-618` WR-05; `:125-130,830-855` WR-06). The existing test style is fake-only (no real tmux or claude): `tests/test_team_driver.py` reads the runner script text and asserts needles occur in order, and uses `pty.fork` for terminal behaviour:
```python
def test_team_runner_launch_line_and_order() -> None:
    text = TEAM_SH.read_text()
    needles = ['run start "$CASE_DIR" --skill ailsa --interactive --blind ', ...,
               '-- --teammate-mode in-process --append-system-prompt "$FENCE"', "< /dev/tty &"]
    pos = [text.index(n) for n in needles]
    assert pos == sorted(pos)
```
Extend test-first. `blind_case_team.sh:116-118` FENCE gets one added sentence ("a refused command is a normal result").

---

### Skill text: `commands/case.md`, `agents/*.md`, `references/*.md` (rewrite)

**Constraints the rewrite must still pass** (from the guard tests, not analogs of content):
- `tests/test_skill_frontier.py:291-294`: each file under 500 lines (`case.md` is 497 today); no capital-letter emphasis (`test_emphasis`, ~line 386), no history, no dataset numbers; `INDEX.md` links every file.
- `tests/test_skill_files_unchanged.py` manifest regeneration, same commit:
```
(cd src/ailsa/skills/ailsa && find . -name '*.md' ! -name CHANGELOG.md | LC_ALL=C sort | xargs shasum -a 256) > tests/skill_files.sha256
```
- `tests/test_skill_frontier_record.py:133-146` `test_init_before_first_spawn` pins `TeamCreate(` and the first `Task(` line after `ailsa run init`; rewrite it to assert the record init precedes the first named `Agent(` spawn and the first push marker:
```python
def test_init_before_first_spawn() -> None:
    text = _case_text()
    assert INIT in text
    init_idx = text.index(INIT)
    assert "TeamCreate(" in text   # <- to become: first named Agent( spawn
    team_idx = text.index("TeamCreate(")
    task_idx = _first_task_line_index(text)
    push_idx = text.index(FIRST_PUSH_MARKER)
    assert init_idx < team_idx and init_idx < task_idx and init_idx < push_idx
```
**Content anchors** (copy the existing wording, change only what D-01..D-08 require): `case.md:115-122` prerequisite and `ailsa check` JSON reading; `case.md:236-247` DA spawn prompt (currently "verdict to the coordinator"); `ailsa-devils-advocate.md:343-389` verdict path; `ailsa-lsd-engineer.md:243-251` direct request to the DA (already correct); `coordinator-gates.md:78-115` G-IDENT; `ailsa-solution-analyst.md:75-85,132,194,200`, `ailsa-nmr-chemist.md:303,309`, `loop-patterns.md:80` for the threshold removals; Task-tool mentions at `ailsa-lsd-engineer.md:75,267,353`, `ailsa-nmr-chemist.md:27,383,397`, `ailsa-solution-analyst.md:27,335,346`, `ailsa-devils-advocate.md:55-56`. Add `SendMessage` to the four specialists' `tools:` frontmatter.

---

### Tests for the gates (NEW): `tests/record/test_gates.py`, `test_finalize_gates.py`, `test_gate_coordinator.py`, `tests/test_lsd_run_gate.py`

**Fixture pattern to build a temporary run record** (use all three):

1. `tests/record/conftest.py` lines 19-45 (workspace isolation and a ready run dir):
```python
@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    monkeypatch.setenv("AILSA_WORKSPACE", str(ws))
    monkeypatch.setenv("AILSA_CONFIG", str(tmp_path / "config.json"))
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    return ws

@pytest.fixture
def new_run(workspace):
    return create_run_dir(workspace, "fixture")   # (run_id, run_dir)
```
2. `tests/record/test_tool_recording.py` lines 60-110 (bind the run, drive the real CLI, read tool events). Register throwaway commands on `cli._loaded` in an autouse fixture and clean up:
```python
def test_inside_run_records(workspace, new_run, monkeypatch, tmp_path):
    _, run_dir = new_run
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    result = _invoke(["rectest", "a", "b"])      # CliRunner().invoke(cli, args)
```
For gate 3 set `AILSA_AGENT_ID` (to `main`, to a spawned id, to nothing) in `monkeypatch.setenv` and append `agent.spawned` events first. For `run.created.request.skill`, append a `run.created` event with `{"request": {"skill": "ailsa"}}`, or build via `ailsa.record.runinit` as `_fixture_record.build_fixture_record` does.

3. `tests/record/_fixture_record.py` (`build_fixture_record(run_dir, declared=..., hand_ranking=..., ...)`, constants `RANKING`, `DECLARATION`, `TOOL`, `HOOK`, `AGENT`) for finalize tests. `tests/record/test_finalize.py` shows `_solve(run_dir, ...)` helper (append `lsd.input.registered` + `solver.finished` events with `LSD_SHA = "a" * 64`) and `_invoke(args)` via `CliRunner().invoke(run, args)`.

Mandatory cases per D-03: refused without approval, refused after edit (hash differs), passes with approval, unaffected outside a run and in a non-`ailsa` skill run, fails open on an unreadable log, specialists and unattributed callers pass gate 3.

---

### `.planning/phases/109-*/109-RULES.md` and the test-set draw

**Analogs:** `scripts/skill_rule_inventory.py` (`build`, `todo`, `check --lost-only`, `--old-dir`; refuses output inside the repo) for the loss audit; reuse earlier reasons in `~/Dropbox/develop/data/skill-rule-inventory-106/reasons-*.tsv`. `tests/test_skill_rule_inventory.py` shows how it is tested. Test-set draw: `tests/case-benchmark/draw_eval_sample.py` (reads case, mf, experiments and scorecard verdict only, never answer columns; outputs outside any git tree).

## Shared Patterns

### Fail open, never stall (all gate code)
**Source:** `src/ailsa/record/toolrec.py` `_record` (lines 235-242) and `hook.py` (`main()` always exits 0, swallows errors).
```python
except Exception as exc:
    print(f"ailsa: record write failed: {exc}", file=sys.stderr)
```
**Apply to:** `gates.py`, gate 1/2/3 call sites. A refusal is a deliberate `SystemExit(3)`; any other exception becomes a warning and the command proceeds.

### Typed events, hash-chained, actor stamped by the writer
**Source:** `src/ailsa/record/events.py:160-195` (`REQUIRED_PAYLOAD`: `gate.result` needs `gate`, `verdict`; `validation.result` needs `validator`, `verdict`, `checks`); `log.py:300-312` (actor kind `tool` gets the env agent id automatically).
**Apply to:** every gate decision, approval, refusal and `run gate` verdict. No second store.

### Run lookup from a command
**Source:** `src/ailsa/record/resolve.py` `current_run_for_tool(command)` (finds `AILSA_RUN_DIR`, session pointer, `.ailsa-run` marker; None outside a run or after `run.finished`).
**Apply to:** gate 1 in `lsd_run`, anything in `cli/` that needs the run.

### Content hash
**Source:** `ailsa.record.fsutil.sha256_bytes` / `sha256_file`; same value as `lsd.input.registered.lsd_sha256`.
**Apply to:** gate 1 approval binding and `lsd validate --approve`.

### Agent id injection (identity source, unchanged)
**Source:** `src/ailsa/record/hook.py:60-108` (`_hook_line`, `pre_tool_use_output`); only for Bash under `bypassPermissions`, never emits a decision. Keep as is; gates only read `AILSA_AGENT_ID`.
**Apply to:** gate 3 and DA-only approval.

### Skill guard chain
**Source:** `tests/test_skill_frontier.py`, `test_skill_frontier_record.py`, `test_skill_files_unchanged.py`, `test_skill_answer_scan.py`.
**Apply to:** every skill text change; regenerate `tests/skill_files.sha256` in the same commit; text must carry one-sentence failure reasons, no capital emphasis, no dataset numbers or compound identities.

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| Gate-decision rendering (`render.py` line, `fold.py` handler for `gate.result`) | transform | transform | Only the pattern of other typed events exists (`render.py:42`, `fold.py:343` per research); no `gate.result` writer or renderer exists yet. Copy the handler of the nearest existing typed event. |
| Optional PreToolUse deny layer in `hook.py` | middleware | request-response | The hook never denies today; Claude Code deny semantics under bypass on 2.1.332 are unverified (research A1). Do only after a 60-second Sheldon probe. |

## Metadata

**Analog search scope:** `src/ailsa/{cli,record,readiness.py,ranking,database,prediction,fragments}`, `tests/`, `tests/record/`, `tests/case-benchmark/`, `scripts/`
**Files read for excerpts:** `cli/main.py`, `record/toolrec.py`, `record/finalize.py`, `record/events.py`, `record/hook.py`, `record/mechanics.py`, `record/parity.py`, `record/log.py`, `record/resolve.py`, `readiness.py`, `cli/lsd.py`, `cli/run.py`, `database/manager.py`, `prediction/stats_generator.py`, `fragments/extractor.py`, `ranking/posterior.py`, `ranking/assigned.py`, plus test fixtures `tests/record/{conftest,_fixture_record,test_tool_recording,test_finalize,test_mechanics}.py` and the skill guard tests
**Pattern extraction date:** 2026-12-07
