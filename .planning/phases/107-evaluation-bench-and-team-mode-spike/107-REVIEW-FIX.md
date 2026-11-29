---
phase: 107-evaluation-bench-and-team-mode-spike
fixed_at: 2026-11-29T13:19:29Z
review_path: .planning/phases/107-evaluation-bench-and-team-mode-spike/107-REVIEW.md
iteration: 1
findings_in_scope: 19
fixed: 19
skipped: 0
deferred: 7
status: all_fixed
---

# Phase 107: Code Review Fix Report

**Fixed at:** 2026-11-29T13:19:29Z
**Source review:** .planning/phases/107-evaluation-bench-and-team-mode-spike/107-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 19 (CR-01 to CR-03, WR-07 to WR-21, WR-23)
- Fixed: 19, one commit each, test-first (each new test was run and seen failing on the old code)
- Skipped: 0
- Deferred by decision (not in scope): 6 (WR-01 to WR-06 to Phase 109)
- WR-22 fixed after the owner decision of 2026-11-29 (commit d631868)

Fixes marked "requires human verification" change a counting rule, a gate criterion or a
process-selection rule; the tests pin the behaviour, but the choice itself should be confirmed.

## Fixed Issues

### CR-01: Parity check exits 0 when a probe failed on both hosts

**Files modified:** `src/ailsa/record/parity.py`, `src/ailsa/cli/parity.py`, `tests/record/test_parity.py`, `docs/BENCHMARK.md`
**Commit:** 96e6a4f
**Status:** fixed
**Applied fix:** New `probe_errors(fp, label)` collects every `error` / `*.error` field of a
fingerprint (section errors, per-table `max_rowid` errors, `tools.claude.error`). `parity check`
turns any of them, on either host, into `probe_error`, so the exit code is 2 and the error text is
printed, also when both hosts failed the same way. The empty-table query in `_database_section` is
wrapped per table (`empty_errors`), so one unreadable table no longer replaces the whole database
section with a single error.
**Tests:** `test_soft_probe_errors_are_collected_not_dropped`,
`test_unreadable_table_keeps_the_database_section` (a virtual table with a missing module),
`test_cli_probe_error_on_both_hosts_exit_two`, `test_cli_probe_error_on_one_host_exit_two_with_its_text`.
The real vitus/Sheldon waivers of Plan 07 contain no error field, so the spike's parity result is unaffected.

### CR-02: The mechanics gate over a results tree passes when runs are missing

**Files modified:** `src/ailsa/cli/run.py`, `tests/record/test_run_commands.py`, `docs/RUN-RECORD.md`
**Commit:** d28438b
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** `ailsa run mechanics --results` lists every case folder that was attempted
(`driver.json`, `postcheck.json` or `meta.json`) and every case named in the new
`--cases-file FILE` (one folder name per line, `#` comments; path-like names refused, exit 2).
Each such case without a run folder gets a report with the error `no run folder` and a failing
gate (`missing: ["run"]`); a tree without any run fails the gate too. Both are also said on stderr.
**Tests:** `test_mechanics_gate_fails_a_case_without_a_run`, `test_mechanics_gate_fails_without_any_run`,
`test_mechanics_cases_file_names_the_expected_cases`, `test_mechanics_cases_file_refuses_paths`,
`test_mechanics_cases_file_needs_results`.

### CR-03: The watchdog abort and busy probe pick drivers and batches by name

**Files modified:** `scripts/uat_watchdog.py`, `tests/case-benchmark/blind_case_batch.py`, `tests/case-benchmark/team_driver.py`, `scripts/README.md`, `tests/test_benchmark_scripts.py`, `tests/test_team_driver.py`
**Commit:** 9f09da1
**Status:** fixed; confirmed by the owner on 2026-11-29 (kept as implemented)
**Applied fix:** `blind_case_batch.py` and `team_driver.py` write their pid to
`<results>/batch.pid` at start and remove it at the end (only while it still names them). A new
`_SERIES_BATCH` helper (run remotely) trusts that pid only while the process still runs one of the
two batch scripts with `--results <results>`; `chunk_running(results_dir)` and the abort use it.
No `pkill`/`pgrep` is left. The abort sends SIGTERM and waits `BATCH_STOP_GRACE_S = 150` s before
SIGKILL (the team driver's worst-case shutdown is about 107 s: one poll, the launcher's SIGTERM
grace and SIGKILL wait, the wait for `meta.json`, the sweep); a test derives that bound from the
driver's own defaults. The ssh timeout of the abort grows accordingly.
**To confirm:** the busy check is now per series, so two watchdogs on two series no longer block
each other. A chunk started before this change has no pid file and is not seen. The driver's own
loop (stop flag checked every `poll_s`, the review's `stop.wait` suggestion) was not changed, as it
belongs to the deferred live-driver area; it is listed in the Phase 109 todo.
**Tests:** `test_watchdog_abort_and_chunk_check_select_by_the_series_pid_file`,
`test_batch_stop_grace_covers_the_team_drivers_shutdown`, `test_series_batch_touches_only_this_series`
(another series, a pytest run of the driver: untouched), `test_series_batch_waits_for_a_graceful_end_then_kills`,
`test_batch_pid_file_is_written_and_removed`, `test_main_records_its_pid_for_the_watchdog`.

### WR-07: An agent-written `export AILSA_AGENT_ID=` line skips the rewrite and is stripped

**Files modified:** `src/ailsa/record/hook.py`, `src/ailsa/record/mechanics.py`, `tests/record/test_hook.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** 8c34d3f
**Status:** fixed; confirmed by the owner on 2026-11-29 (kept as implemented)
**Applied fix:** The PreToolUse hook always prepends its own line, also before a command that
already sets the id. PostToolUse strips only the exact line the hook produced for that payload
(same agent id, permission prompts off, valid id), never an agent-written line. The mechanics report
counts shell commands that set `AILSA_AGENT_ID=` themselves (`agent_id_overrides`) and labels the
attribution `self_asserted` when there are any.
**To confirm:** this makes a self-asserted id distinguishable, not impossible: the agent's own
`export` still runs after the hook's line, so the tools stamp the asserted id, but the record and the
report now show it. An authoritative id (a value the agent cannot set) would need a different
channel. The review's question whether prefix permission rules match against `updatedInput` on
2.1.332 was not checked (bypass mode only in the benchmark).
**Tests:** `test_pre_tool_use_prepends_even_before_an_agent_written_id`,
`test_post_tool_use_strips_only_the_hooks_own_line` (three cases), `test_self_asserted_agent_id_is_flagged`.

### WR-08: The agent-id pattern accepts a trailing newline

**Files modified:** `src/ailsa/record/log.py`, `src/ailsa/record/hook.py`, `tests/record/test_tool_recording.py`, `tests/record/test_hook.py`
**Commit:** a4cea36
**Status:** fixed
**Applied fix:** `AGENT_ID_RE` ends in `\Z` (starts with `\A`) and both callers use `fullmatch`.
**Tests:** `test_agent_id_with_a_newline_is_invalid`, `test_agent_id_invalid_is_ignored[main\n]`,
`test_pre_tool_use_declines[agent_id main\n]`.

### WR-09: The launcher's resume nudge is counted as a human message

**Files modified:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** 97cb6f0
**Status:** fixed
**Applied fix:** A prompt whose text equals the launcher's `RESUME_NUDGE` is counted as
`launcher_resumes`, not as a human message. The nudge text itself was not changed (no
`[ailsa-launcher]` prefix), so resumed runs keep sending the model the same prompt as before.
**Tests:** `test_launcher_resume_nudge_is_not_a_human_message`; in
`test_team_gate_headless_launcher_ended` a resumed run gated with `max_resumes=1` now passes.

### WR-10: "distinct_specialists" and "formed" count spawn ids, not specialist types

**Files modified:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** cc42c9e
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** `distinct_specialists` is the number of specialist types. `formed` needs at least
two types that were spawned as named teammates (two types or more) or that messaged each other
directly at least once; one-at-a-time spawns alone are no team.
**Tests:** `test_spawn_ids_are_not_specialists_and_spawns_alone_form_no_team`.

### WR-11: Usable and unusable tool outputs are counted twice

**Files modified:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** 346ce76
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** One unit per tool call: solver outcomes written during an `ailsa lsd` call are
attached to that call of the same agent (a non-zero exit wins, then `solutions`, then the unusable
outcomes, then the negative ones); a solver run without such a call counts as its own unit
(`solver_only`). Transcript tool results marked `is_error` are reported as `harness_errors` (and
per agent), outside the unusable count. The usability rule table says so (`one_unit`,
`harness_errors`).
**Tests:** `test_each_tool_call_counts_once` (`usable + negative + unusable == invoked + solver_only`),
`test_tool_usability` updated.

### WR-12: The gate ignores report errors and hook errors; missing evidence reads as zero

**Files modified:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** 219464f
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** A failed `input`, `execution` or `messages` section makes its criteria None
(missing), not zero. New criteria `report_complete` (no report error and `hook_errors == 0`) and
`hooks_recorded`. `exit_command`/`self` count as a clean exit only with `launcher_rc` 0 or unknown.
The launcher-result fallback of `ffe1c98` (headless run sealed by the agent) is unchanged and its
test still passes.
**Tests:** `test_team_gate_reads_a_failed_section_as_missing_not_zero`,
`test_team_gate_fails_on_lost_hook_events_and_unrecorded_hooks`,
`test_team_gate_exit_command_needs_a_clean_launcher_rc`.

### WR-13: `--expect-model` uses a prefix match and skips agents without a reported model

**Files modified:** `src/ailsa/record/mechanics.py`, `tests/record/test_mechanics.py`, `docs/RUN-RECORD.md`
**Commit:** 3196f20
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** Only the exact id or the id plus a bracket suffix (`[1m]`) matches. The model of
every agent is judged, including each spawn of one specialist type (kept per label as
`all_actual`); a wrong model gives False, an agent without a model gives None (missing).
**Tests:** `test_expect_model_is_an_exact_match`, `test_expect_model_flags_an_agent_without_a_model`,
`test_team_gate_models_and_sigkill` updated.

### WR-14: `ailsa run mechanics --out` builds file names from the run id in the record

**Files modified:** `src/ailsa/cli/run.py`, `tests/record/test_run_commands.py`
**Commit:** 5ee50d1
**Status:** fixed
**Applied fix:** The stem comes from the case folder and the run folder found on disk (kept as
`run_folder` in the report), with characters other than letters, digits, `.`, `_`, `-` replaced and
no leading dot or `..`.
**Tests:** `test_mechanics_out_names_come_from_the_folder_not_the_record` (a record whose run id is
`../../escaped` writes nothing outside `--out`).

### WR-15: Parity contract gaps (no database anywhere, unescaped URI, ssh OSError)

**Files modified:** `src/ailsa/record/parity.py`, `src/ailsa/cli/parity.py`, `tests/record/test_parity.py`, `docs/BENCHMARK.md`
**Commit:** e846856
**Status:** fixed
**Applied fix:** No reference database on either host is a FAIL on `database.present` with a
message (waivable only by naming the field); FAIL/WAIVED lines and JSON rows now carry the message.
The read-only URI is built with `Path.resolve().as_uri()`. An `OSError` starting ssh becomes a
`ProbeError` (exit 2).
**Tests:** `test_no_reference_database_on_either_host_fails`, `test_database_path_with_uri_characters`
(`?`, `#`, `%`, space), `test_remote_ssh_oserror_is_a_probe_error`, `test_cli_no_database_anywhere_fails`,
`test_cli_ssh_missing_exit_two`.

### WR-16: `_STOP_RUNS` accepts a recorded pid on a generic pattern; the `getpgid` race

**Files modified:** `scripts/uat_watchdog.py`, `tests/test_benchmark_scripts.py`, `scripts/README.md`
**Commit:** 31f9c90
**Status:** fixed; re-validated 2026-11-29: the stricter gate still passes all six spike runs
**Applied fix:** A recorded launcher pid is signalled only while the launcher's dataset argument
(after `run start`) is this case's folder, exactly `<data dir>/<case>` when the data folder is
passed (the watchdog now passes it to the abort), and, where `/proc/<pid>/environ` is readable, its
`AILSA_WORKSPACE` is this case's workspace. `os.getpgid` is wrapped; a harness that ended between
`ps` and `getpgid` is skipped and the sweep goes on.
**Tests:** `test_abort_launcher_must_name_this_case`, `test_abort_survives_a_harness_that_ends_during_the_sweep`,
`test_abort_launcher_of_another_workspace_survives` (Linux only, skipped on macOS; runs in the Sheldon gate),
`test_watchdog_abort_signals_recorded_launchers_only` extended by a reused pid of another case.

### WR-17: `launch()` puts `--results-dir` unquoted into the remote bash command

**Files modified:** `scripts/uat_watchdog.py`, `tests/test_benchmark_scripts.py`
**Commit:** 1655047
**Status:** fixed
**Applied fix:** `--results {shlex.quote(results_dir)}`, and `--results-dir` goes through the
absolute-path character check in `_refuse_options` (exit 2 before any ssh call).
**Tests:** `test_launch_quotes_the_results_dir`, `test_results_dir_with_shell_characters_is_refused`.

### WR-18: Any terminal marker retires the case, so a systematic early failure empties the series

**Files modified:** `scripts/uat_watchdog.py`, `tests/test_benchmark_scripts.py`, `scripts/README.md`
**Commit:** db59bdb
**Status:** fixed; confirmed by the owner on 2026-11-29 (kept as implemented)
**Applied fix:** Markers with `no_start` or `error` still retire their case (the batch and the
driver skip such a case in that folder, so keeping it pending would only launch empty chunks), but
after `EARLY_FAILURE_HALT = 2` consecutive early ends among the cases this watchdog launched, it
halts loudly before the next launch and names the cases. `declared`, `closed`, `deadline` and
`forced` close a case as before; `aborted` stays separate.
**To confirm:** the threshold of two, and that the streak counts only cases launched by the running
watchdog (a restart after fixing the cause continues the series).
**Tests:** `test_early_failure_streak`, `test_watchdog_halts_a_series_after_consecutive_early_failures`.

### WR-19: The named-helpers inputs fall back silently and are not recorded in provenance

**Files modified:** `tests/case-benchmark/blind_case_run.sh`, `tests/case-benchmark/README.md`, `tests/test_benchmark_scripts.py`
**Commit:** b7db994
**Status:** fixed
**Applied fix:** `CASE_AGENTS_FILE` or `CASE_HEADLESS_FENCE_FILE` set to something that is not a
readable file ends the runner with a refusal (`agents_file_unreadable` / `fence_file_unreadable`
in `meta.json`, terminal `postcheck.json`, exit 2). `meta.json` records `agents_sha256` and
`fence_sha256` (null when unset).
**Tests:** `test_runner_refuses_an_unreadable_named_helpers_file` (both variables),
`test_runner_records_the_named_helpers_file_hashes`; `test_runner_passes_the_agents_file_and_records_the_route`
now uses a real file.

### WR-20: `make_spike_agents.py` splits a scalar `tools:` value into characters

**Files modified:** `tests/case-benchmark/make_spike_agents.py`, `tests/test_benchmark_scripts.py`
**Commit:** 7dab845
**Status:** fixed
**Applied fix:** A scalar `tools:` value is split on commas; the list form is unchanged.
**Tests:** `test_generator_reads_a_scalar_tools_line`.

### WR-21: The "outside any git work tree" guards treat a git error as "outside"

**Files modified:** `tests/case-benchmark/gitguard.py` (new), `tests/case-benchmark/team_driver.py`, `tests/case-benchmark/draw_eval_sample.py`, `tests/case-benchmark/make_spike_agents.py`, `tests/case-benchmark/blind_case_team.sh`, `tests/case-benchmark/blind_case_run.sh`, `tests/case-benchmark/README.md`, `tests/test_benchmark_scripts.py`, `tests/test_team_driver.py`, `tests/test_eval_sample.py`
**Commit:** 3219daf
**Status:** fixed
**Applied fix:** New shared `gitguard.py` (`git_worktree_state` -> inside / outside / unknown):
a `.git` entry in the folder or a parent is inside (also when git is missing or refuses); git
`true` is inside; `false`, exit 128 with "not a git repository" (git run with `LC_ALL=C`, since
this host's git speaks German) or no git at all is outside; anything else (dubious ownership, a
timeout, a broken config) is unknown and refused like inside. The team driver, the sample draw and
the agents generator use it; both runners carry the same rules in shell (`git_state`) and refuse
with `results_git_state_unknown`. The headless runner (`blind_case_run.sh`) had the same guard and
was fixed with the team runner. A new file was created because four callers share the rule.
**Tests:** `test_gitguard_reads_a_git_failure_as_unknown` (German locale, a repository, a fake git
with dubious ownership, a failing git, no git), `test_generator_refuses_when_git_cannot_tell`,
`test_runner_refuses_when_git_cannot_tell`, `test_main_refuses_when_git_cannot_tell`,
`test_team_runner_refuses_when_git_cannot_tell`, `test_refuses_output_when_git_cannot_tell`.

### WR-23: `run start --result-file`: a failed write after the run hides the result

**Files modified:** `src/ailsa/cli/run.py`, `tests/record/test_launcher.py`
**Commit:** 3069e51
**Status:** fixed
**Applied fix:** The result file is written through a helper that catches `OSError`, warns on
stderr and carries on; the result is always printed and the exit code is the run's own (also on the
refusal path, exit 2).
**Tests:** `test_result_file_write_failure_keeps_the_result`,
`test_result_file_write_failure_on_refusal_still_exits_two`.

## Deferred Issues

### WR-01 to WR-06: team driver live behaviour (deferred to Phase 109)

**File:** `tests/case-benchmark/team_driver.py`
**Reason:** These concern how the tmux driver reads the state of a live run (WR-01 launcher
`run.bound` read as harness start; WR-02 failed `ps` read as "launcher gone"; WR-03 a re-run adopting
the previous attempt; WR-04 case names with `.` losing their tmux session; WR-05 the leftover snapshot
cap; WR-06 the environment in tmux argv and the shared tmux server). The spike validated the driver
as it is, and a change needs real runs on the compute host to re-validate. Recorded in
`.planning/todos/pending/2026-11-29-team-driver-robustness.md` (`resolves_phase: 109`, commit 0647fc2).

### WR-22: The public repo carries the relay endpoint and the private host layout

**File:** `scripts/uat_watchdog.py:46-47, 49-56, 80-95`
**Status:** fixed in `d631868` (owner decision 2026-11-29): the watchdog reaches the compute host
through the `sheldon` SSH alias from `~/.ssh/config`; address, port and user are gone from all
tracked files, and `test_watchdog_reaches_the_host_by_alias_only` guards against their return.
The git history is left as it is (owner decision). The directory layout on the host stays in
the script: paths are not credentials and appear throughout the docs and planning history.

## Verification

- Targeted pytest per touched file on vitus, each file under one minute, with
  `PYTHONPATH=<worktree>/src` so subprocess calls of `ailsa` used the fixed code:
  `tests/record/test_parity.py`, `test_run_commands.py`, `test_mechanics.py`, `test_hook.py`,
  `test_tool_recording.py`, `test_hook_settings.py`, `test_launcher.py`, `test_remote.py`,
  `tests/test_cli_main.py`, `test_startup_cost.py`, `test_skill_files_unchanged.py`,
  `tests/test_benchmark_scripts.py` (91 passed, 1 skipped: the `/proc` test), `test_team_driver.py`,
  `test_eval_sample.py`: all passed.
- The hook's subprocess tests (`run_hook`) start the hook with `python -I`, which ignores
  `PYTHONPATH` and loads the editable install of the main checkout; the new hook logic is therefore
  covered by in-process tests (`map_hook_event`, `pre_tool_use_output`), and `tests/record/test_hook.py`
  is rerun from the main checkout after the merge.
- `ruff check` on every touched Python file: clean except one pre-existing E501 in
  `tests/case-benchmark/blind_case_batch.py:133` (a line this pass did not touch).
- Not run here (one-minute rule): the full suite and mypy; the orchestrator runs both on Sheldon.
- Not re-checked: the 107-08 gate verdicts. WR-10, WR-12 and WR-13 tighten the gate (two new
  criteria, every agent needs a model, `formed` needs named teammates or direct messages);
  rerunning `ailsa run mechanics --results <series> --gate --expect-model claude-opus-5-5` over the
  two spike series on Sheldon would show whether the 3 + 3 passes still hold.
- `src/ailsa/skills/`, `STATE.md`, `ROADMAP.md`, `REQUIREMENTS.md` and `config.json` untouched; the
  gate defaults (`GATE_MAX_NUDGES = 0`, `GATE_MAX_RESUMES = 0`) and the 30 % weekly ceiling unchanged.
  Nothing pushed.

---

_Fixed: 2026-11-29T13:19:29Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
