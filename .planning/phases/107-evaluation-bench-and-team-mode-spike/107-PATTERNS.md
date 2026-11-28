# Phase 107: Evaluation bench and team-mode spike - Pattern Map

**Mapped:** 2026-11-28
**Files analyzed:** 19 new or modified files
**Analogs found:** 19 / 19 (two are role-match only)

> Public-repository rule: file paths, code shapes and procedures only. No compound identity, no dataset-to-answer mapping, no per-dataset result. The draw script and its tests use synthetic data only; the real sample files live outside the repo.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `src/ailsa/record/mechanics.py` (new) | service (pure analytics) | transform (event log + transcripts to dict) | `src/ailsa/record/fold.py` + `src/ailsa/record/transcript.py` | exact |
| `src/ailsa/cli/run.py` (add `run mechanics`) | controller (CLI) | request-response | `status_cmd` / `verify_cmd` in the same file | exact |
| `src/ailsa/record/parity.py` (new) | service (probe + compare) | request-response (local probe, ssh probe) | `src/ailsa/record/env.py` + `src/ailsa/record/remote.py::_ssh` | exact |
| `src/ailsa/cli/parity.py` (new) | controller (CLI group) | request-response | `src/ailsa/cli/run.py` group + `_emit`/`_FORMAT` | role-match |
| `src/ailsa/cli/main.py` (register `parity`) | config (lazy registry) | n/a | existing `_COMMANDS` entries | exact |
| `src/ailsa/record/hook.py` (+ new PreToolUse mapping) | middleware (hook) | event-driven | `_post_tool_use` / `map_hook_event` / `_run` in the same file | exact |
| `src/ailsa/record/hooksettings.py` (subscribe `PreToolUse`) | config | event-driven | `HOOK_EVENTS` / `TOOL_MATCHER` in the same file | exact |
| `src/ailsa/record/toolrec.py` (+ tool-side `AILSA_AGENT_ID` read) | middleware (recorder) | event-driven | `_record` / `_actor_name` in the same file | exact |
| `src/ailsa/record/tooldata.py`, `cli/spectra.py` (same actor change) | utility | event-driven | `tooldata.py:164,227`, `spectra.py:44` | exact |
| `tests/case-benchmark/team_driver.py` (new) | utility (driver) | event-driven (poll loop, tmux keys) | `tests/case-benchmark/blind_case_batch.py` + `src/ailsa/record/launcher.py::_wait_with_limit/_terminate` | role-match |
| `tests/case-benchmark/blind_case_team.sh` (new, runner variant) | utility (runner) | file-I/O + request-response | `tests/case-benchmark/blind_case_run.sh` | exact |
| `scripts/uat_watchdog.py` (interactive-aware `_STOP_RUNS`) | utility | event-driven | itself, lines 409-507 | exact |
| `tests/case-benchmark/draw_eval_sample.py` (new) | utility (batch) | batch (TSV in, TSV out) | `tests/case-benchmark/grade_blind.py` (private inputs by env/arg) | role-match |
| `tests/record/test_mechanics.py` (new) | test | transform | `tests/record/test_fold.py` + `tests/record/_fixture_record.py` | exact |
| `tests/record/test_parity.py` (new) | test | request-response | `tests/record/test_remote.py` + `tests/record/_fake_ssh.py` + `tests/record/test_env.py` | exact |
| `tests/record/test_run_commands.py` (+ mechanics cases) | test | request-response | itself | exact |
| `tests/record/test_hook.py`, `test_hook_settings.py`, `test_tool_recording.py` (extend for agent id) | test | event-driven | themselves | exact |
| `tests/test_eval_sample.py` (new) | test | batch | `tests/test_benchmark_scripts.py` | role-match |
| `tests/test_benchmark_scripts.py` (+ driver, interactive watchdog cases) | test | event-driven | itself | exact |
| `docs/BENCHMARK.md`, `docs/RUN-RECORD.md`, `tests/case-benchmark/README.md` | docs | n/a | existing sections | exact |

## Pattern Assignments

### `src/ailsa/record/mechanics.py` (service, transform)

**Analog:** `src/ailsa/record/fold.py` (pure, stdlib only) and `src/ailsa/record/transcript.py` (transcript layout).

**Imports pattern** (`fold.py` lines 9-19, `transcript.py` lines 8-18):
```python
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ailsa.record.events import HEARTBEAT, HOOK_TYPES, MANIFEST
from ailsa.record.log import read_events
```
Module is stdlib-only at module level; no pydantic, numpy, rdkit (docstrings of `env.py`, `fold.py`).

**Reading the record** (usage in `tests/record/test_fold.py` lines 17-19, and `rebuild_manifest` at `fold.py` line 565):
```python
r = read_events(run)
m = fold(r["events"], r["integrity"], now=NOW)
```
Use `read_events(run_dir)["events"]` plus `rebuild_manifest(run_dir)`; never write into the run folder (`verify` flags unregistered files).

**Agent resolution to copy** (`fold.py` lines 283-296): specialist-to-specialist matching must reuse this alias logic (`from` is `main` or a hex agent id; `to` is a name string, an agent type, `ailsa-<name>` or an id; `coordinator`/`main`/`team-lead` are the lead):
```python
def _resolve_agent(key: str, s: dict[str, Any]) -> str:
    if key in s["spawned"]:
        return key
    if key == "coordinator":
        return "main"
    for table, probe in (
        (s["name_to_agent"], key),
        (s["type_to_agent"], key),
        (s["type_to_agent"], "ailsa-" + key),
        (s["type_to_agent"], key.removeprefix("ailsa-")),
    ):
        if probe in table:
            return str(table[probe])
    return key
```
Build `name_to_agent` from `agent.message` kind `task` payloads with `name` and `agent_id` (`fold.py` `_h_message`, lines 273-277) and `type_to_agent` from `agent.spawned` (`_h_spawned`, lines 263-270). Distinct ids, not spawn events, define "team formed" (spawn events repeat per turn).

**Hook event payload shapes the report reads** (`hook.py` lines 96-145): `agent.message` payload keys `from`, `to`, `kind` in {`task`, `message`, `handback`}, `text`, `name`, `agent_id`; `tool.shell` payload `command`, `response_bytes`, `response_sha256`; `tool.invoked` payload `argv`, `exit_code`, `duration_s`, `stdout_bytes` (`toolrec.py` lines 196-208). Permission waits are `human.waiting` events; human messages are `manifest.human_messages` (`fold.py` `_h_prompt`, lines 255-260). Driver nudges arrive as non-auto `prompt.submitted`, so the report must classify them by the fixed machine prefix and count them as `driver_nudges`.

**Transcript walk for tokens** (pattern from `transcript.py::models_from_transcript`, lines 149-172; add usage with dedup by `message.id`, per `agentId`, default `"main"`):
```python
try:
    fh = open(path, encoding="utf-8", errors="replace")
except OSError:
    return []
with fh:
    for line in fh:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict) or obj.get("type") != "assistant":
            continue
        message = obj.get("message")
        ...
        agent = str(obj.get("agentId") or "main")
```
Transcript layout: `<run>/transcript/<session>.jsonl` and `<run>/transcript/subagents/agent-*.jsonl` (`transcript.py` `TRANSCRIPT_DIR`, `_sources` lines 50-61). Flag `tokens_incomplete` when a `warning.raised` has code `transcript_size_cap` or `transcript_path_refused` (emitted at `transcript.py` lines 123-143).

**Error handling:** soft-fail style of `env.py::_soft` (lines 288-292): one failed sub-derivation returns `{"error": ...}` and never aborts the report. Missing transcripts yield "not available", not an exception.

**Report contract:** return a plain dict (`mechanics(run_dir)`), `render_markdown(report)`, `sample_table(reports)`; echo the usable/unusable rule table in the report header.

---

### `src/ailsa/cli/run.py` - add `run mechanics` (controller, request-response)

**Analog:** `status_cmd` (lines 222-254) and `verify_cmd` (line 307 onward); helpers `_emit`, `_resolve_run`, `_run_option`, `_format_option` (lines 43-48, 203-219).

**Lazy import and format pattern** (lines 222-232, 254):
```python
@run.command("status")
@_run_option
@_format_option
def status_cmd(run_ref: str | None, fmt: str) -> None:
    """Rebuild the manifest from the log and show the state of the run."""
    from ailsa.record.fold import rebuild_manifest

    run_dir = _resolve_run(run_ref)
    m = rebuild_manifest(run_dir)
    ...
    _emit(data, fmt, [f"{k}: {v}" for k, v in data.items()])
```
For `mechanics`: `--run` (single), `--results DIR` (walk `<DIR>/CASE*/ailsa-runs/<run-id>/`), `--out DIR` (never inside a run folder), `--format text|json` (text = Markdown). Import `ailsa.record.mechanics` inside the function body (REC-04: no heavy import at module level). `run` is in `toolrec.EXCLUDED` (`toolrec.py` line 24), so the command is not recorded as a tool call. Errors: `raise click.ClickException(...)` as in `_resolve_run` (lines 203-211).

---

### `src/ailsa/record/parity.py` (service, request-response)

**Analog:** `src/ailsa/record/env.py` (probes) and `src/ailsa/record/remote.py` (ssh).

**Reuse, do not re-implement** (`env.py`): `probe_lsd`, `probe_outlsd` (lines 76-81, return `{path, version, sha256}`), `ailsa_version_info` (88-109), `database_info`, `_cached_sha256` (117-135, for opt-in `--deep`), `command_skill_files` (224-251), `harness_version` (277-285), `resolve_database_path` (138-144), `_soft` (288-292). Existing gaps the new code fills: DDL hash and row counts, sampled-row checksums, fragment DB, library versions, code tree hash.

**Read-only DB open** (existing style `env.py` line 160; add `immutable=1` for the parity read):
```python
conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
```
Table names for counts and windows come from a constant tuple, never from input (RESEARCH, Security domain).

**ssh leg** (`remote.py` lines 27, 61-104): use `validate_alias`, `_ssh(alias, script, timeout=...)` and `RemoteUnreachable`; the remote command must be an absolute path to the remote `ailsa` (non-interactive ssh lacks `~/.local/bin`):
```python
ALIAS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

def validate_alias(alias: str) -> str:
    if not isinstance(alias, str) or not ALIAS_RE.match(alias) or ".." in alias:
        raise ValueError(f"invalid host alias: {alias!r}")
    return alias

def _ssh(alias, script, *, stdin=None, timeout=60) -> subprocess.CompletedProcess[bytes]:
    # prints a unique marker first so login-shell banners never corrupt stdout
    ...
```
Quote any interpolated path with `shlex.quote` (as `_probe_script`, `remote.py` line 130).

**Exit-code contract:** 0 equal, 1 at least one `FAIL <field>: local=... remote=...`, 2 a probe could not run (unreachable, remote `ailsa` missing). Never report "no difference" on a probe failure. WARN (not fail) for empty tables and absent fragment DB.

### `src/ailsa/cli/parity.py` (controller, new group) and `src/ailsa/cli/main.py`

**Analog:** `cli/run.py` group definition (lines 38-40) and `cli/main.py` registry (lines 11-35).

```python
@click.group()
def run() -> None:
    """Run record: create, note, finalize, render, verify."""
```
Add to `_COMMANDS` in `main.py` (fixed registry, T-106.1-01): `"parity": "ailsa.cli.parity:parity",`, and add a line to the help text block (lines 94-116). Check `tests/test_cli_main.py` for any contract test over the registry or help list and extend it. `LazyGroup.invoke` records every non-excluded command via `invoke_recorded`; outside a run `current_run_for_tool` returns None so `parity` records nothing, but decide whether to add `"parity"` to `toolrec.EXCLUDED` (lines 24) so a parity check run inside a run never lands as a tool call.

---

### `src/ailsa/record/hook.py` + `hooksettings.py` (Gap A: agent attribution of tool events)

**Analog:** the same files.

Where attribution is decided today: `hook.py::map_hook_event` copies `agent_id` into the envelope `extra` (lines 168-170), and `_run` stamps it on the actor (lines 346-353):
```python
actor={**actor_base, "agent_id": extra.get("agent_id")},
```
Only the hook sees `agent_id`; `tool.invoked` is written by the ailsa process (`toolrec.py` line 206: `actor={"kind": "tool", "name": _actor_name(argv)}`) and has no agent id.

**Subscribing a new event** (`hooksettings.py` lines 23-40): add a row to `HOOK_EVENTS`, with a Bash matcher, in the same tuple shape:
```python
TOOL_MATCHER = "Bash|Agent|SendMessage|SubagentHandback"
HOOK_EVENTS = [
    ...
    ("PostToolUse", TOOL_MATCHER, {"timeout": 10, "async": True}),
    ...
]
```
A `PreToolUse` row must be synchronous (no `async`), because it returns `updatedInput`. Note the stdout rule: `hook.py` module docstring says the hook never writes stdout (injected into context); a PreToolUse hook that returns `updatedInput` is the one deliberate exception and needs its own output path, so keep it in a separate function and test that every other event still prints nothing. Add `"PreToolUse"` to `_KNOWN_KEYS` (lines 40-54) with `tool_name`, `tool_input`.

Existing test pins that must be updated in the same commit: `tests/record/test_hook_settings.py::test_build_settings_shape` asserts `len(s["hooks"]) == 13` (line 28) and the exact PostToolUse matcher.

**Tool-side read:** `toolrec._record` (lines 196-208) and `tooldata.py` lines 164/227, `cli/spectra.py` line 44 build the actor dict; read `os.environ.get("AILSA_AGENT_ID")`, validate against `^[A-Za-z0-9_-]+$`, and add `agent_id` to the actor only when valid. Environment is never recorded wholesale (`toolrec.py` docstring); read exactly this one variable.

**Fallback:** report-time join against neighbouring `tool.shell` events, labelled `attribution: inferred` (matched 15 of 26 in the measured runs, per RESEARCH). Never the headline.

---

### `tests/case-benchmark/blind_case_team.sh` (runner variant, interactive route)

**Analog:** `tests/case-benchmark/blind_case_run.sh`.

Keep verbatim: model must be named (lines 55-59), `CLAUDE_BIN` resolved to an absolute path and recorded in `meta.json` (44-48, 60-63), results folder inside a git work tree refused (81-85), formula read from `molecular-formula.txt` or `molecularformula.txt` (70-73), per-case workspace (117), launcher run in background only so `launcher.pid` is written (113-126), `jfield`/`jjson` readers of `launch.json` (130-149), proposal-only copy of `final_results.md` (167-183), `meta.json` writer (189-192).

Change for the interactive route (RESEARCH, missing piece 7):
```bash
# blind_case_run.sh lines 117-123 (headless; the watchdog keys on this argument order)
AILSA_WORKSPACE="$RESULTS_DIR/ailsa-runs" "$AILSA_BIN" run start "$CASE_DIR" --skill ailsa --headless --blind \
  --model "$CLAUDE_MODEL" --formula "$MF" --time-limit "$CALL_TIMEOUT" \
  --resume-attempts "$ATTEMPTS_ARG" --deadline "$DEADLINE_S" --no-views --format json \
  --harness-bin "$CLAUDE_BIN" ...
  -- --append-system-prompt "$FENCE" ...
```
Interactive variant: `--interactive` instead of `--headless` (launcher rejects `--resume-attempts` unless headless, `launcher.py` line 206), no `--resume-attempts`, extra args `-- --teammate-mode in-process`, and a fence without the "HEADLESS EXECUTION ... never background a teammate" paragraph (lines 103) which is wrong for a team. The process must run inside a tmux pane (driver-owned pty), so the variant is called by the driver rather than backgrounded with `&`. Both the interactive variant and the watchdog regex must agree on the argument order (`--skill ailsa --interactive --blind`).

---

### `tests/case-benchmark/team_driver.py` (driver, event-driven)

**Analog (role-match):** `blind_case_batch.py` for structure (argparse, env contract, ThreadPool-free sequential loop, `finally` cleanup) and `launcher.py` for process handling.

**Structure to copy** (`blind_case_batch.py` lines 26-45 env block, 115-153 main with `try/finally`): required env named in the docstring, results root outside any repository, `finally:` restore step. For the driver the `finally` is the sweep (kill tmux session, exact-pattern leftover check, write `driver.json`).

**Process handling to mirror, not rewrite** (`launcher.py` lines 356-416): `_descendants(pid)` collects the tree via `ps` before signalling; `_terminate(proc, group)` signals the group (headless) or the tree (interactive, since the TUI shares the terminal's foreground group). The driver must wait for the launcher pid to end after `/exit` (it copies transcripts and renders in `finally`) before killing the tmux session (RESEARCH pitfall 6).

**Completion detection:** `finished.json` in the run folder or `ailsa run status --run <dir> --format json` (keys `state`, `final.valid`, `heartbeat_utc`; `cli/run.py` lines 239-253); `launcher._run_is_settled` (line 583) encodes "closed or valid current declaration"; `fold.NO_HEARTBEAT_AFTER_S = 900` is the existing stall threshold. Nudge text carries a fixed machine prefix so the mechanics report can count it (`launcher.RESUME_NUDGE`, line 97, is the headless analog).

**Input safety:** case and tmux session names matched against `^[A-Za-z0-9._-]+$`; argv lists, `shlex.quote` for the pane command; never `pkill -f claude`; `launcher.pid` written for the `ailsa run start` process inside the pane (the watchdog convention).

**Test seam:** write the driver so tmux and the clock are injectable (a `tmux` callable and a fake run folder built like `tests/record/_fixture_record.py`), so `tests/test_benchmark_scripts.py -k driver` needs no real tmux.

---

### `scripts/uat_watchdog.py` (interactive-aware stop)

**Analog:** itself, `_STOP_RUNS` (lines 419-507). Current predicates:
```python
LAUNCHER = re.compile(r"(^|[ /])ailsa run start .* --skill ailsa --headless --blin[d]( |$)")

def is_runner_harness(args, root):
    pattern = (r"(^| )--settings " + re.escape(root.rstrip("/"))
               + r"/[^/ ]+/ailsa-runs/[^ ]+/hooks\.json( |$)")
    return bool(re.search(pattern, args or ""))

def _signal(pid, sig, group=False):
    try:
        if group and os.getpgid(pid) == pid:
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass
```
Needed: (a) `LAUNCHER` accepts `--interactive` (keep the bracket trick `blin[d]` so the script text never matches itself); (b) the harness kill falls back to the descendant tree when `os.getpgid(pid) != pid` (interactive harness shares the pane's group); (c) driver writes `launcher.pid`. Keep `recorded_launchers` rule "only while no `meta.json`" (lines 453-464). Also bump `PINNED_CLI_VERSION` constants (lines 83-85) only if D-06 changes the pin.

**Test analog to extend:** `tests/test_benchmark_scripts.py`:
- `INNOCENT` tuple (lines 100-114) currently lists `--skill ailsa --interactive --model m` as a command the watchdog must NOT touch. This test (and `test_watchdog_abort_signals_recorded_launchers_only`, which spawns an `interactive` sleeper at lines 182 and asserts it survives, line 195) encodes the old rule; both must be edited deliberately, keeping the "foreign interactive process without a recorded launcher.pid is untouched" assertion.
- `_stop_runs()` (lines 90-94) loads the predicates via `exec`; reuse it.
- Live-process test pattern at lines 158-201 (sleeper processes with fake argv, `start_new_session`, `launcher.pid` files, exit codes -15 / -9).

---

### `tests/case-benchmark/draw_eval_sample.py` (batch, private data by argument)

**Analog (role-match):** `tests/case-benchmark/grade_blind.py` (docstring lines 1-16, `HERE`, env-supplied private TSV, stdout scorecard plus a TSV).

**Private-input pattern to copy** (`grade_blind.py` lines 8-16): ground truth is supplied externally, never committed; the script names the columns it reads. For the draw script every private path is an argument or env variable (`--index`, `--scorecards`, `--exclude-from`, `--out`), the script reads only the columns `case`, `mf`, `experiments`, `verdict`, `matched_rank` (never `name`, `true_name`, `true_ik`, `top_ik`, `smiles`, `inchikey`), computes heavy atoms from the formula, and refuses to write under a git work tree or into a path containing the repo (same check as `blind_case_run.sh` lines 81-85).

**Determinism pattern:** `rng = random.Random(seed)` over a candidate list sorted by case number, per cell `rng.sample(cell, k)`; shortfall recorded, not hidden; write `seed.txt`, `draw.log` (Python version, sha256 of each input, exclusion list, rows used and precedence applied), `sample.tsv`, `spike.tsv`. Draw the spike set first (separate seed, small molecules, extra eligibility such as COSY), then remove it from the sample pool. `--check <private-dir>` prints aggregates only. Heavy-atom function: sum of non-H element counts parsed from the formula string with a regex; stdlib only (no RDKit needed).

**Tested with synthetic index and scorecard files in `tmp_path`** (see `tests/test_eval_sample.py` below); the real draw output is never committed and only a bare `cases.txt` goes to Sheldon.

---

### `tests/record/test_mechanics.py` (test, transform)

**Analog:** `tests/record/test_fold.py` (lines 1-30) and `tests/record/_fixture_record.py`.

**Fixture and call pattern:**
```python
from ailsa.record.fold import fold, rebuild_manifest
from ailsa.record.log import append_event, read_events, write_heartbeat
from ._fixture_record import HOST, build_fixture_record

def _fold(run: Path, **kw: object) -> dict:
    r = read_events(run)
    return fold(r["events"], r["integrity"], now=NOW, **kw)
```
Build a run with `build_fixture_record(tmp_path / "r1")`, then append team events with `append_event(run, "agent.spawned", {...}, actor=..., allow_after_finish=True)` (pattern at `test_fold.py` lines 61-68). Write transcript fixtures as small JSONL files (pattern at `test_fold.py` lines 57-59: `json.dumps(line) + "\n"`), including duplicate lines with the same `message.id` to prove dedup. Fixtures come from invented data only (fixture label `example`), per the public-repo rule. Required tests (RESEARCH Validation): `test_direct_messages`, `test_tokens_dedup`, `test_tool_usability`, `test_runtime_attempts`.

### `tests/record/test_parity.py` (test, request-response)

**Analog:** `tests/record/test_remote.py` + `tests/record/_fake_ssh.py` + `tests/record/test_env.py`.

**Fake ssh** (`_fake_ssh.py` lines 48-57): `install_fake_ssh(bin_dir, fake_root)` writes an executable `ssh` that runs the remote command locally under a fake HOME; alias `unreachable` exits 255 (use it for the exit-2 test). Remote leg test: put a fake `ailsa` printing a fingerprint JSON into `fake_root/bin`, call by absolute path. Combine with `shim_path` / `make_shim` from `tests/record/conftest.py` (lines 36-48). Synthetic SQLite DB built in `tmp_path` for `test_fingerprint`; DB lookups monkeypatched as in `test_run_commands.py` lines 21-24:
```python
@pytest.fixture(autouse=True)
def _no_database(monkeypatch, tmp_path):
    monkeypatch.setattr(record_env, "resolve_database_path", lambda: None)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
```
`conftest.py` also provides `workspace` and an autouse fixture deleting `CLAUDE_CONFIG_DIR`.

### `tests/record/test_run_commands.py` (+ mechanics CLI cases)

**Analog:** itself (lines 1-35).
```python
def _invoke(args: list[str]) -> Any:
    return CliRunner().invoke(run, args)
```
Add cases that run `mechanics` on `build_fixture_record(...)` and on a results tree, assert `--format json` keys, and assert the run folder listing is identical before and after (nothing written into the run).

### `tests/record/test_hook.py`, `test_hook_settings.py`, `test_tool_recording.py` (agent id)

**Analog:** themselves. Hook payload to event mapping tests already assert `sp["actor"]["agent_id"] == "agent-sub-0001"` (`test_hook.py` line 120) and named-agent payloads (lines 386-404). Extend with: PreToolUse only rewrites Bash commands containing `ailsa` and only when `agent_id` is present; invalid id rejected; tool recorders put `agent_id` on the actor when `AILSA_AGENT_ID` is set and omit it otherwise.

### `tests/test_eval_sample.py` (test, batch)

**Analog (role-match):** `tests/test_benchmark_scripts.py` loads scripts by path with `importlib.util.spec_from_file_location` (lines 61-67) and drives them with `subprocess` and `tmp_path`. Copy `_load_watchdog` as `_load_draw`. Synthetic index and scorecards only; assert determinism (same seed, same list), honoured strata and exclusions, and that no answer column name appears in any output file.

## Shared Patterns

### Stdlib-only record modules, lazy CLI imports
**Source:** `src/ailsa/record/env.py` (docstring lines 1-5), `src/ailsa/cli/run.py` (lines 1-6, function-level imports).
**Apply to:** `mechanics.py`, `parity.py`, `cli/parity.py`. Nothing heavy at module level (`ailsa run note` loads no pydantic, numpy or rdkit).

### `--format text|json` output
**Source:** `src/ailsa/cli/run.py` lines 20, 43-48, 218-219.
```python
_FORMAT = click.Choice(["text", "json"])

def _emit(data: Any, fmt: str, lines: list[str] | None = None) -> None:
    if fmt == "json":
        click.echo(json.dumps(data, indent=2, sort_keys=True, default=str))
    else:
        for line in lines or []:
            click.echo(line)
```
**Apply to:** `run mechanics`, `parity check|fingerprint`.

### Soft-fail probes
**Source:** `src/ailsa/record/env.py::_soft` (lines 288-292) and 5 s subprocess timeouts (`_run`, lines 34-45).
**Apply to:** every sub-probe in `parity.py` and every derivation in `mechanics.py`. Exception for parity: a probe that cannot run is exit 2, loud, not a silent "no difference".

### Private data never in the repo, never answer-bearing on Sheldon
**Source:** `tests/case-benchmark/grade_blind.py` (docstring lines 8-16), `blind_case_batch.py` (`CASE_ANSWERKEY_PATHS` lockout, lines 53-78), `blind_case_run.sh` git-work-tree refusal (lines 81-85).
**Apply to:** `draw_eval_sample.py`, `team_driver.py`, all fixtures (invented data, label `example`).

### Process safety on the shared host
**Source:** `scripts/uat_watchdog.py::_STOP_RUNS` (pid files plus exact argument patterns), `src/ailsa/record/launcher.py::_descendants/_terminate`.
**Apply to:** `team_driver.py`, watchdog changes. Never signal by name alone; after each run sweep by exact pattern and record the result.

### Hook-file discipline
**Source:** `src/ailsa/record/hook.py` module docstring (never stdout, always exit 0) and `main()` (lines 382-399).
**Apply to:** the PreToolUse addition; document its single stdout exception and keep `main()` swallowing every error.

### Guarded skill text
**Source:** `tests/test_skill_frontier.py`, `tests/test_skill_files_unchanged.py`, `tests/skill_files.sha256` (CLAUDE.md).
**Apply to:** the whole phase. Do not edit files under `src/ailsa/skills/`; the headless spike uses `--agents` overrides outside the repo. If a skill file must change, regenerate the hash file in the same commit (Phase 109 owns text rework).

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| Interactive-session "keys into a tmux pane" step inside `team_driver.py` | utility | event-driven | No tmux automation exists in the repo; the proven sequence exists only as manual shell steps in the 106.2 summaries (read these, plus RESEARCH "Interactive driver skeleton"). Process-tree handling still follows `launcher.py`. |
| Token usage extraction (`message.usage`) | service | transform | Nothing in `src/ailsa/record/` reads usage (grep: no hits). Use the transcript-walk shape of `models_from_transcript` and the dedup example in RESEARCH "Code Examples". |
| Fast DB fingerprint (DDL hash, sampled rowid windows) | service | batch | `env.database_info` only reads schema_version and compound count. Use RESEARCH "Fast DB fingerprint" snippet (opened `mode=ro&immutable=1`, constant table list). |

## Metadata

**Analog search scope:** `src/ailsa/record/`, `src/ailsa/cli/`, `tests/record/`, `tests/case-benchmark/`, `tests/test_benchmark_scripts.py`, `scripts/uat_watchdog.py`
**Files read:** about 22 (full: transcript.py, env.py, hook.py, hooksettings.py, toolrec.py, main.py, blind_case_run.sh, blind_case_batch.py, _fake_ssh.py; targeted ranges: fold.py, remote.py, cli/run.py, launcher.py, grade_blind.py, uat_watchdog.py, test_benchmark_scripts.py, test_fold.py, test_run_commands.py, test_hook_settings.py, conftest.py, _fixture_record.py)
**Pattern extraction date:** 2026-11-28
