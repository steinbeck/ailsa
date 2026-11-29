---
phase: 107-evaluation-bench-and-team-mode-spike
reviewed: 2026-11-29T12:34:37Z
depth: standard
files_reviewed: 30
files_reviewed_list:
  - scripts/uat_watchdog.py
  - src/ailsa/cli/main.py
  - src/ailsa/cli/parity.py
  - src/ailsa/cli/run.py
  - src/ailsa/record/hook.py
  - src/ailsa/record/hooksettings.py
  - src/ailsa/record/log.py
  - src/ailsa/record/mechanics.py
  - src/ailsa/record/parity.py
  - src/ailsa/record/toolrec.py
  - tests/case-benchmark/blind_case_run.sh
  - tests/case-benchmark/blind_case_team.sh
  - tests/case-benchmark/draw_eval_sample.py
  - tests/case-benchmark/make_spike_agents.py
  - tests/case-benchmark/team_driver.py
  - tests/record/test_hook_settings.py
  - tests/record/test_hook.py
  - tests/record/test_launcher.py
  - tests/record/test_mechanics.py
  - tests/record/test_parity.py
  - tests/record/test_run_commands.py
  - tests/record/test_tool_recording.py
  - tests/test_benchmark_scripts.py
  - tests/test_cli_main.py
  - tests/test_eval_sample.py
  - tests/test_team_driver.py
  - docs/BENCHMARK.md
  - docs/RUN-RECORD.md
  - scripts/README.md
  - tests/case-benchmark/README.md
findings:
  critical: 3
  warning: 22
  info: 0
  total: 25
status: issues_found
---

# Phase 107: Code Review Report

**Reviewed:** 2026-11-29T12:34:37Z
**Depth:** standard
**Files Reviewed:** 30
**Status:** issues_found

## Summary

Reviewed the Phase 107 diff (`84aa55e..HEAD`): the parity check, the mechanics report and its
gate, the PreToolUse agent-id hook, the interactive team driver with its runner, the watchdog's
new routes and abort path, the evaluation-sample draw, the spike agents generator, plus tests and
docs.

Three defects make the tooling report "pass" when it should not:

1. `ailsa parity check` exits 0 when the database, fragment or tool probe failed on both hosts.
   The soft `{"error": ...}` sections are never compared. Verified with `compare()` directly.
2. `ailsa run mechanics --results ... --gate` passes when cases have no run folder, and also
   when there are no runs at all.
3. The watchdog's abort and its busy probe pick processes by name (`pkill -f`, `pgrep -f`). That
   catches every batch and team driver of the user on Sheldon, whatever series it belongs to,
   and also unrelated processes such as `pytest tests/test_team_driver.py`. The docstring
   promises "only the runs of this series".

The team driver has several problems in how it decides what state a run is in:

- The launcher's own `run.bound` event turns off the trust-dialog and bypass-dialog handling
  before the harness has even started.
- When `ps` fails, the driver reads that as "launcher gone" and then sweeps the live run.
- Case names that contain `.` lose their tmux session.
- The leftover snapshot fills up and is never pruned.

The mechanics metrics count some things twice or under the wrong name: the launcher's resume
nudge is counted as a human message, spawn ids are counted as distinct specialists, and
usable/unusable tool calls are double-counted.

The hook never emits a permission decision, and its quoting is safe (`shlex.quote` plus a
restrictive id pattern). Its weakness is that an agent can set its own id and the record then
hides that it did.

`draw_eval_sample.py` reads only the named columns and does not emit any identity. No compound
identity or dataset-to-answer mapping was found in the tracked files. `terpineol` is the
public BMRB example.

## Critical Issues

### CR-01: Parity check exits 0 when a probe failed on both hosts (soft errors never compared)

**File:** `src/ailsa/record/parity.py:286-311, 338-359`
**Issue:** `fingerprint()` wraps every section in `env._soft`. When a section raises,
`env._soft` returns `{"error": "..."}`. After flattening, that becomes a field such as
`database.error`, `fragments.error`, `tools.error`, `code.error` or `skill.error`. None of these
match `MUST_EQUAL_PREFIXES` or `INFO_PATTERNS`, so `compare()` drops them silently.

- **Both hosts fail:** no field that must be equal is left, so the result is exit 0, "equal".
  This holds even when the two error messages differ. Verified:
  `compare({...database:{error:A}}, {...database:{error:B}})` returns `[]` and exit code 0.
- **One host fails:** the error text never reaches the output. Only `local=None` FAIL lines are
  shown.

Realistic triggers:

- A reference DB that is not a valid SQLite file.
- A virtual table whose module is missing. The empty-table loop at line 166-168 is not wrapped
  per table, unlike `_max_rowids`, so one such table turns the whole database section into an
  error.

This breaks the module's own contract: "A probe could not run (never to be read as 'no
difference')". It also breaks the documented exit code 2.

**Fix:** treat any `error` key from a soft probe as a probe failure:
```python
def probe_errors(fp: dict[str, Any], label: str) -> list[str]:
    return [f"{label} {k}: {v}" for k, v in _flatten(fp).items()
            if k == "error" or k.endswith(".error")]   # also per-table max_rowid errors

# cli/parity.py, after both fingerprints exist:
errs = core.probe_errors(local, "local") + core.probe_errors(remote, "remote")
if errs and probe_error is None:
    probe_error = "; ".join(errs)      # -> exit 2
```
Also wrap the empty-table query in `_database_section` per table, the same way `_max_rowids`
does. Add a test where both sides carry `{"database": {"error": ...}}`.

### CR-02: The mechanics gate over a results tree passes when runs are missing

**File:** `src/ailsa/cli/run.py:816-841`
**Issue:** The targets come only from `results.glob("*/ailsa-runs/*/events.jsonl")`, and the
failure test is `failed = gate and any(not r["gate"]["pass"] for r in reports)`.

- **Some cases have no run:** a case whose launcher was refused or never started has a
  `driver.json` or `postcheck.json` but no run folder. It never appears in the report, so
  "3 cases, 2 runs, both pass" exits 0.
- **No runs at all:** with a wrong `--results` path or layout, `any([])` is `False`, so the gate
  exits 0 with an empty table.

This is the D-07 acceptance gate that later phases rely on.

**Fix:** list the cases from the post-run evidence as well, and fail on cases without a run and
on an empty result:
```python
case_dirs = {p.parent for n in _POST_FILES for p in results.glob(f"*/{n}")}
run_cases = {case_dir for _, _, case_dir in targets if case_dir is not None}
for missing in sorted(case_dirs - run_cases):
    reports.append({"run_id": None, "case": missing.name,
                    "errors": {"report": "no run folder"},
                    "gate": {"pass": False, "criteria": {}, "missing": ["run"], "caps": caps}})
failed = gate and (not reports or any(not r["gate"]["pass"] for r in reports))
```

### CR-03: The watchdog abort and busy probe pick drivers and batches by name, across series and unrelated processes

**File:** `scripts/uat_watchdog.py:558-563, 588, 604-613`
**Issue:** `_ABORT_SCRIPT` runs `pkill -TERM` and then, after 10 s, `pkill -KILL -f
'[b]lind_case_batch.py|[t]eam_driver.py'`. `chunk_running()` runs `pgrep -f
'[b]lind_case_batch|[t]eam_driver'`. Neither is limited to `results_dir`, even though
`abort_chunk` says "Only the runs of this series (``results_dir``) are stopped".

- **Other series:** another series of the same user is killed too. This phase adds a second
  route, so a team series next to a headless one is plausible.
- **Unrelated processes:** the pattern is a substring match, so it also hits
  `pytest tests/test_team_driver.py`. Under the one-minute rule, tests run on Sheldon. It also
  hits `vim team_driver.py`, `less ...team_driver...` and similar. `chunk_running()` then
  reports RUNNING for as long as such a process lives.
- **The driver's own shutdown cannot finish:** the 10 s SIGKILL is shorter than the driver's
  shutdown. Its `_drive` loop polls `stop` only every 15 s, and the end sequence then waits
  `term_grace_s` (20 s). So the driver is regularly SIGKILLed before it writes a terminal
  `driver.json`, sweeps, or closes its tmux sessions.

The team driver's own docstring promises it "never matches processes by name alone". The
watchdog does exactly that to the driver.

**Fix:**
- Have `blind_case_batch.py` and `team_driver.py` write their pid to `<results_dir>/batch.pid`.
  Signal only that pid, after checking that its args contain `--results <results_dir>`.
- Use the same pid file in `chunk_running(results_dir)`.
- Make the SIGKILL grace longer than the driver's worst-case shutdown, for example 60 s.
- In the driver, sleep on `stop.wait(cfg.poll_s)` instead of `time.sleep`.

## Warnings

### WR-01: Team driver treats the launcher's `run.bound` as "harness started", which disables the trust and bypass dialog handling

**File:** `tests/case-benchmark/team_driver.py:85, 287, 455-478`; launcher order in
`src/ailsa/record/launcher.py:624-634`
**Issue:** The launcher appends `run.bound` (via `launcher`) before it starts the harness. So
`read_state(...)["first"]` is True as soon as the run folder exists, and `first_seen` turns True
at once. After that, the `if not first_seen:` branch never runs again: no answer to the trust
dialog, no `bypass_warning` stop, no `first_event_s` timeout.

If a dialog appears, for example the bypass confirmation on a fresh config, the driver waits
`stall_s` (900 s) and then types the nudge plus Enter into the dialog. Enter picks the default
option, which is "No, exit" in the bypass dialog. The case then ends as "closed", and the
watchdog retires it (see WR-18). `first_event_s` also measures the launcher, not the harness.

**Fix:** count only harness evidence as the first event, for example
`e.get("type") == "session.started"`, or `run.bound` with `payload.via != "launcher"`. Keep
screen checking until that event arrives.

### WR-02: A failed `ps` is read as "launcher gone", and the driver then sweeps a live run

**File:** `tests/case-benchmark/team_driver.py:151-168, 418-428, 506-517, 580-584`
**Issue:** On OSError or a timeout, `ps_table()` returns `{}`. Then:

- `_launcher_alive({}, pid, ...)` is False, so `_drive` records `launcher_ended` and returns.
- `_finish` waits up to 60 s for a `meta.json` that will not come.
- `sweep_run` then SIGTERMs, and later SIGKILLs, every snapshot pid that is still alive, which
  includes the launcher and the harness of a healthy run.

`_wait_gone` reads an empty table the same way. A transient fork or `ps` failure on the loaded
shared host thus kills a benchmark run and records it as ended by the launcher.

**Fix:** return `None` from `ps_table()` on failure and skip that poll, without making any
liveness decision:
```python
table = ps()
if not table:            # ps failed: no decision this round
    clock.sleep(cfg.poll_s); continue
```
Do the same in `_wait_gone`, `_end_sequence` and `sweep_run.candidates()`.

### WR-03: On a re-run, the driver adopts the previous attempt's run folder and launcher pid

**File:** `tests/case-benchmark/team_driver.py:256-265, 296-301, 369-376, 413-436`
**Issue:** A case without a terminal `driver.json` is re-run, for example after the driver was
SIGKILLed (CR-03) or the host rebooted.

- **Stale run folder:** `find_run_dir` returns the newest existing run folder before the new
  launcher has created its own. `state["run_dir"]` is set once and never refreshed. The new
  blind launcher refuses to run, because a prior run exists in the workspace. After that,
  `end_reason`, `verify` and `mechanics.json` all describe the old attempt, and
  `exit_path=launcher_ended` with no error makes it look like a clean case.
- **Stale pid file:** the driver reads `launcher.pid` before the runner overwrites it, so a
  still-living old launcher is adopted.
- **Loose path check:** `_launcher_alive` checks `str(case_dir) in args`, a substring match, so
  `/data/CASE1` also matches the launcher of `/data/CASE10`.

**Fix:**
- Before `new_session`, refuse to start when `case_results/ailsa-runs` holds runs or
  `launcher.pid` exists; or record the existing run folders and accept only a new one.
- Delete a stale `launcher.pid` first.
- Compare argv tokens exactly: `str(case_dir) in _argv(args)`.

### WR-04: Case names that contain `.` lose their tmux session, so the run is left without a driver

**File:** `tests/case-benchmark/team_driver.py:65, 345-347, 429-431, 586-588`
**Issue:** `NAME_RE` allows `.`, but tmux replaces `.` and `:` in session names with `_`.
Verified with tmux 3.6a: `new-session -s x.y-…` creates `x_y-…`, and `has-session -t =x.y-…`
fails.

- On the first poll, `has_session` is False, so the case records `no_start`.
- `_finish` cannot find the session to kill.
- The real run goes on in tmux with nobody to type `/exit`.
- The next case starts while that run is still going, so concurrency silently goes above `k`.

**Fix:** tighten the name to `^[A-Za-z0-9_-]+$` for the session part, or map `.` to `_` when
building `session` and keep the case name separately.

### WR-05: The leftover snapshot stops growing at 2000 pids and is never pruned

**File:** `tests/case-benchmark/team_driver.py:86, 438-442, 612-618`
**Issue:** `snap` collects every pid seen below the launcher during the whole run. Short-lived
tool shells fill it, and once `len(snap) >= 2000` no new pid is ever added or updated.

A long team run makes thousands of tool calls, and there are four specialists in process. A
background `LSD` started late in the run then never enters the snapshot. When the harness exits,
that process is re-parented to init and is no longer a descendant. So `sweep_run` cannot find
it: `leftover` is empty, the gate's `no_leftovers` passes, and the process keeps running on the
shared host.

**Fix:** on every poll, drop snapshot entries whose pid is gone or whose args changed. The cap
then only limits processes that are alive at the same time.

### WR-06: Environment handed to the run through tmux `-e` argv on a multi-user host; the default tmux server leaks stale variables

**File:** `tests/case-benchmark/team_driver.py:125-130, 846-855`
**Issue:**
- **Secrets in argv:** `_env_for_runner` forwards every `CLAUDE_*` and `ANTHROPIC_*`
  variable (API keys, `CLAUDE_CODE_OAUTH_TOKEN`) as `tmux new-session -e KEY=VALUE` arguments.
  These show up in `ps`/`/proc/<pid>/cmdline` for every user on Sheldon while the tmux client
  runs.
- **Stale variables from an existing server:** the session joins the user's default tmux
  server. If that server already exists (tmux is the standing way to start jobs on Sheldon),
  the session inherits that server's global environment from whenever it was started. Variables
  missing from the driver's env, such as `CLAUDE_CODE_SUBAGENT_MODEL` (which overrides every
  model pin) or `ANTHROPIC_MODEL`, then leak into blind benchmark runs. The filter in
  `_env_for_runner` gives no isolation.

**Fix:** use a private socket per driver (`tmux -L ailsa-bench-<pid>`, also for
`kill-server` at the end). Write the env to a 0600 file and have the runner `source` it, or
start the command with `env -i` and an explicit allow-list. Never put values in argv.

### WR-07: An agent-written `export AILSA_AGENT_ID=` line skips the rewrite and is stripped from the record

**File:** `src/ailsa/record/hook.py:81-82, 116-118, 133`
**Issue:**
- **Self-asserted id:** `pre_tool_use_output` does nothing when the command already starts with
  `export AILSA_AGENT_ID=`. So an agent that writes that line itself, with any valid id
  (`main`, another specialist), sets the id the tools record.
- **Hidden in the record:** `_strip_prefix` in PostToolUse then removes that line from
  `tool.shell`. The record shows neither the impersonation nor that the id was self-asserted,
  and the mechanics report counts it as "recorded" attribution.
- **Unverified on 2.1.332:** if Claude Code checks prefix-based permission rules
  (`Bash(git push:*)`) against `updatedInput`, the added first line may stop such rules from
  matching. The spike only covered bypass mode. Worth one check on the pinned version.

**Fix:** always prepend, even when the command already starts with the prefix (a later line
written by the agent then shows in the record). In PostToolUse, strip only the exact line the
hook would have produced for this payload:
```python
expected = AGENT_PREFIX + shlex.quote(data.get("agent_id") or "main") + "\n"
cmd = cmd[len(expected):] if cmd.startswith(expected) else cmd
```

### WR-08: The agent-id pattern accepts a trailing newline

**File:** `src/ailsa/record/log.py:45-52`; used in `src/ailsa/record/hook.py:84`
**Issue:** `AGENT_ID_RE = r"^...$"` with `.match()`. `$` also matches before a final `\n`, so
`"main\n"` passes (verified). `agent_id_from_env` then stamps an id with a newline, against the
docstring's "invalid values are ignored". In the hook, `shlex.quote("main\n")` spreads the
export over two lines, `_PREFIX_LINE` strips only the first, and a stray `'` line is left in
the recorded command.
**Fix:** use `AGENT_ID_RE.fullmatch(value)` or end the pattern with `\Z`.

### WR-09: The launcher's resume nudge is counted as a human message

**File:** `src/ailsa/record/mechanics.py:281-303`; `src/ailsa/record/launcher.py:97-99`
**Issue:** `_input` skips only the first `prompt.submitted`. A resumed headless attempt submits
`RESUME_NUDGE` ("Continue the CASE workflow…"). It does not start with `<` or `[ailsa-driver]`,
so it adds to `human_messages`. As a result:
- every resumed run reports human input in the mechanics table;
- `--max-resumes 1` cannot pass, because `no_human_messages` fails for the same resume.

**Fix:** match the launcher's nudge, preferably by marking it at the source, for example by
starting `RESUME_NUDGE` with `[ailsa-launcher]`. Count it as `launcher_resumes`, not as human
input.

### WR-10: "distinct_specialists" and "formed" count spawn ids, not specialist types

**File:** `src/ailsa/record/mechanics.py:226-241`
**Issue:** `distinct` counts agent ids whose type is a specialist. In hub-and-spoke mode
(headless `-p`, the mode of the 69 % benchmark), every Agent call gets a new id. So two calls
to `nmr-chemist` give `distinct_specialists = 2` and `formed = True`. The sample-table column
"specialists" and the docs ("Distinct specialists") then claim a team that did not exist.
**Fix:** `distinct = len(specialists)`, the set of types. Do not derive `formed` from spawns
alone; tie it to direct specialist messages or to named spawns.

### WR-11: Usable and unusable tool outputs are counted twice

**File:** `src/ailsa/record/mechanics.py:434-469`
**Issue:**
- **Solver runs:** one `ailsa lsd run` writes `tool.invoked` (exit 0, so usable+1) and
  `solver.finished` (`solutions`, so usable+1 again). A failing run counts twice under
  `exit_code` and `solver_error`.
- **Harness errors:** `harness_tool_error` adds every tool result that the transcript marks as
  `is_error`. That includes non-ailsa calls (a `grep` with no match, a Read of a missing file),
  and it repeats failing ailsa calls that were already counted under `exit_code`.

So `usable + unusable` has no relation to `invoked`, and the "unusable_tools" column overstates
failures.
**Fix:** count one unit per tool invocation. Attach the solver outcome to the matching
`tool.invoked` instead of adding to the counts. Report harness errors from non-ailsa tools as a
separate `harness_errors` number, not as unusable tool outputs.

### WR-12: The gate ignores report errors and hook errors; missing evidence reads as zero

**File:** `src/ailsa/record/mechanics.py:590-669`
**Issue:** The docstring says a criterion without evidence is None and fails the gate. But:
- `report["errors"]` (a failed section, an unclean log) is not looked at.
- When the `input` or `execution` section failed, `inp`/`ex` are `{}`, so `permission_waits`,
  `human_messages`, `driver_nudges` and `resumes` read as 0 and pass.
- `hooks.hook_errors > 0` means some hook events (for example a `PermissionRequest`) were lost,
  yet the wait criteria still pass.
- `exit_path == "exit_command"` sets `clean_exit = True` whatever `launcher_rc` was, and the
  driver also sets `exit_command` on its hard-limit path.

**Fix:** add `"report_complete": not report.get("errors") and hooks.get("hook_errors") == 0`
and `"hooks_recorded": hooks.get("recorded") is True`. Map an empty section to `None`, not
`0`. Require `post.get("launcher_rc") in (0, None)` for `exit_command`.

### WR-13: `--expect-model` uses a prefix match and skips agents without a reported model

**File:** `src/ailsa/record/mechanics.py:654-662`
**Issue:**
- **Prefix match:** `a == expect_model or a.startswith(expect_model)` lets
  `--expect-model claude-opus-5` accept `claude-opus-5-5`. That is a different model, and
  telling 5 and 5.5 apart is exactly what the benchmark series has to do.
- **Agents without a model:** agents with no `actual` are dropped before `all(...)`, so a
  specialist with no model evidence passes as long as another agent has one.

**Fix:** accept only the exact id or the id plus a bracket suffix
(`re.fullmatch(re.escape(m) + r"(\[[^\]]*\])?", a)`). Treat any specialist with no `actual`
as missing (`None`).

### WR-14: `ailsa run mechanics --out` builds file names from the run id stored in the record

**File:** `src/ailsa/cli/run.py:832-836`; `src/ailsa/record/mechanics.py:913-914`
**Issue:** `report["run_id"]` comes from `events[0]["run_id"]`, the content of the log, and is
used unchanged in `out / f"{stem}.mechanics.json"`. A tampered or damaged record whose id is
`../../x` writes outside `--out`. The record is only tamper-evident, and agents run with
permission prompts off.
**Fix:** use the folder name (`run_dir.name`) for the file name, or reject a stem that is not
`^[A-Za-z0-9._-]+$` or that contains `..`.

### WR-15: Further parity contract gaps: no database on either host, unescaped URI, ssh OSError

**File:** `src/ailsa/record/parity.py:101-102, 362-407, 410-421`; `src/ailsa/cli/parity.py:134-137`
**Issue:**
- **No database anywhere:** with `database.present` False on both hosts, all database fields
  are equal (None), so the result is exit 0 with no WARN (verified). `warnings()` covers a
  missing fragment DB but not a missing reference DB.
- **Unescaped URI:** `_connect_ro` builds `file:{path}?mode=ro&immutable=1` without
  percent-encoding. A path containing `?`, `#` or `%` opens the wrong file.
- **Wrong exit code on ssh failure:** `subprocess.run(["ssh", …])` raising `OSError` (for
  example ssh missing) is not turned into `ProbeError`. The check then crashes with a traceback
  and exit 1, which the contract reserves for "differences". The watchdog reports this as
  "vitus and Sheldon differ".

**Fix:**
- WARN, or better FAIL, when either side has `database.present is False`.
- Build the URI with `path.resolve().as_uri() + "?mode=ro&immutable=1"`.
- Catch `OSError` in `check_remote` and raise `ProbeError`.

### WR-16: `_STOP_RUNS` accepts a recorded pid on a generic pattern; the `getpgid` race aborts the sweep

**File:** `scripts/uat_watchdog.py:489-500, 529-537`
**Issue:**
- **Identity not checked:** `recorded_launchers` signals the pid from a stale `launcher.pid`
  whenever that process matches the generic `ailsa run start … --skill ailsa
  --(headless|interactive) --blind` pattern. It does not check that the args name this case's
  dataset or `AILSA_WORKSPACE`. The comment claims "the runner's exact launcher arguments".
  Stale pid files do occur: the team driver's `kill-session` can kill the runner before it
  writes `meta.json`. If that pid is reused, another blind launcher of the user is SIGTERMed,
  for example one from another series or an interactive frontier run.
- **Race:** `os.getpgid(pid)` at line 533 runs outside any try. A harness that exits between
  `ps` and `getpgid` raises `ProcessLookupError`, the script dies, and the remaining victims and
  the `agents_left` line are skipped.

**Fix:** require `os.path.join(root, case)` (the case results folder) or the dataset path in
the launcher args before signalling. Wrap the `getpgid` call:
`try: leader = os.getpgid(pid) == pid` / `except ProcessLookupError: continue`.

### WR-17: `launch()` puts `--results-dir` unquoted into the remote bash command

**File:** `scripts/uat_watchdog.py:893-903` (pre-existing line, now in a reworked function)
**Issue:** `--results {results_dir}` goes unquoted into `cmd`, which runs through
`bash -lc` on Sheldon. `check_results_dir` only checks for a leading `/`. A space breaks the
launch, and `;`/`$()` in the operator's argument run as commands on the shared host.
`_refuse_options` checks every other path argument against a strict character class, but not
this one. `CASE_RESULTS_DIR` in the same command is quoted.
**Fix:** `--results {shlex.quote(results_dir)}`, and add `--results-dir` to the character-class
check in `_refuse_options`.

### WR-18: Any terminal marker retires the case, so a systematic early failure empties the series in minutes

**File:** `scripts/uat_watchdog.py:676-706`
**Issue:** `marker()` returns any `end_reason`, including `no_start`/`error` from the team
driver and every `write_refusal` of the headless runner, and that puts the case in `done`.

The runtime floor (`EXHAUSTED_MIN_RUNTIME_S`) exists to stop exactly this: "the watchdog would
march through all 155 remaining cases in minutes and retire every one of them". It is skipped
for markers. Failures that preflight does not catch then hit every case:
- the bypass dialog on a fresh config (made worse by WR-01);
- a missing `--agents` file (WR-19);
- tmux missing on the host.

The series folder is then used up.
**Fix:** keep `no_start` and `error` markers pending, or halt the watchdog when a chunk ends
with `no_start`/`error` on most of its cases. Only `declared`, `deadline`, `closed`, `forced`
and `aborted` should close a case.

### WR-19: The named-helpers inputs fall back silently and are not recorded in provenance

**File:** `tests/case-benchmark/blind_case_run.sh:73-75, 123-126, 129-130`
**Issue:**
- **Silent fallback:** if `CASE_HEADLESS_FENCE_FILE` is set but unreadable, the run quietly uses
  the default headless paragraph.
- **Agents file not checked:** `CASE_AGENTS_FILE` is not checked for existence.
- **Not recorded:** `meta.json` records `route: named-helpers` but neither file nor a hash of
  it. A mistyped fence path thus produces "named-helpers" runs with the headless fence, and
  nothing afterwards shows it.

**Fix:** refuse to start (`write_refusal`) when either variable is set but the file is not
readable. Add `"agents_sha256"` and `"fence_sha256"` to `PROV`.

### WR-20: `make_spike_agents.py` splits a scalar `tools:` value into characters

**File:** `tests/case-benchmark/make_spike_agents.py:70-73, 85-87`
**Issue:** For `tools: Read, Bash` (a common frontmatter form), `fields["tools"]` is a string,
and `list(...)` makes `['R','e','a','d',',',…]`. The agents JSON then carries garbage tool
names. Today's files use the list form, so this has not shown up yet.
**Fix:**
```python
raw = fields.get("tools") or []
tools = [t.strip() for t in raw.split(",")] if isinstance(raw, str) else list(raw)
```

### WR-21: The "outside any git work tree" guards treat a git error as "outside"

**File:** `tests/case-benchmark/team_driver.py:772-786`, `tests/case-benchmark/draw_eval_sample.py:213-223`, `tests/case-benchmark/make_spike_agents.py:96-103`, `tests/case-benchmark/blind_case_team.sh:72`
**Issue:** These checks protect blindness, because the harness loads every parent's CLAUDE.md,
and they keep the private sample out of repositories. When git exits non-zero, all of them
answer "not in a work tree". That happens for example with "detected dubious ownership" in a
repository owned by another user on the shared host. `draw_eval_sample.py` crashes with
`FileNotFoundError` when git is missing, and its git call has no timeout.
**Fix:** walk up and look for a `.git` entry yourself, as a second check, and refuse whenever
git fails with anything other than a clean "not a git repository" (exit 128 with that message).

### WR-22: The public repo carries the relay endpoint and the private host layout

**File:** `scripts/uat_watchdog.py:46-47, 49-56, 80-95, 866`
**Issue:** The tracked script, in a public repo, holds:
- the SSH relay address, port and user (since replaced by the `sheldon` SSH alias);
- the raid layout (`/mnt/raid_drive/chris/...`);
- the names and location of the former answer-key files (`case-smiles.txt`,
  `downloaded_datasets.tsv`);
- the new `REMOTE_DB` path added in this phase.

None of this is a compound identity, but it is private infrastructure. Most of it predates the
phase; this phase adds to it.
**Fix:** read host and paths from a local config file or the environment (default `sheldon`,
the SSH alias, which the parity check already uses), and keep the literal values out of tracked
files.

### WR-23: `run start --result-file`: a failed write after the run hides the result

**File:** `src/ailsa/cli/run.py:617-627`
**Issue:** After `launch()` returns, which can take hours, `atomic_write_json(result_file,
result)` runs before `_emit`. A missing parent folder or a full disk raises there. The
traceback replaces the result JSON on stdout, and the exit code becomes 1, not the launcher's.
**Fix:** wrap the write in `try/except OSError`, print a warning to stderr, and always run
`_emit` afterwards.

---

_Reviewed: 2026-11-29T12:34:37Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
