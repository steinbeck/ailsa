---
phase: 107
slug: evaluation-bench-and-team-mode-spike
status: planned
nyquist_compliant: true
wave_0_complete: false
created: 2026-11-28
updated: 2026-11-28
---

# Phase 107 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Derived from `107-RESEARCH.md` § Validation Architecture, mapped to the tasks of plans 107-01 … 107-10
> (revisions after checker iterations 1 and 2).

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (project venv `$HOME/.venvs/ailsa/bin/python -m pytest`) |
| **Config file** | `pyproject.toml`; GSD quick set in `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `$HOME/.venvs/ailsa/bin/python -m pytest -q tests/record/test_mechanics.py tests/record/test_parity.py tests/test_eval_sample.py tests/test_team_driver.py tests/test_benchmark_scripts.py` (only the files that exist at that point) |
| **Full suite command** | `$HOME/.venvs/ailsa/bin/python -m pytest -q` — on Sheldon only (exceeds one minute on the maintainer Macs); run by the gate script in 107-07 Task 1 and, if code changed afterwards, 107-10 Task 3 |
| **Static checks** | `ruff check` on touched files locally per task; `mypy` only in the Sheldon gate (baseline ruff 268, mypy 121 errors in 33 files), never locally (one-minute rule) |
| **Estimated runtime** | per-task local checks < 30 s on vitus (`tests/record/test_launcher.py` about 20 s, run alone); full suite several minutes on Sheldon |

---

## Sampling Rate

- **After every task commit:** the task's own `<automated>` command (targeted pytest files) plus ruff on the touched files
- **After every plan wave:** quick set + `tests/test_skill_files_unchanged.py tests/test_skill_frontier.py` (no guarded skill text changed)
- **Before `/gsd-verify-work`:** full suite, ruff and mypy green on Sheldon; parity check run and its JSON kept (first run and, after a pin switch, the re-run); mechanics report and gate verdict produced for every smoke and spike run
- **Max feedback latency:** 30 seconds (local)

---

## Per-Task Verification Map

Task IDs are `<plan>-T<n>`. "W0" = test file created by that same task, tests first (TDD tasks), so no separate scaffold wave is needed.

| Task | Requirement | Behavior | Test Type | Automated Command | File Exists | Status |
|------|-------------|----------|-----------|-------------------|-------------|--------|
| 107-01-T1 | EVAL-02, TEAM-01 (folded todo) | tool-written events take the agent id from `AILSA_AGENT_ID` | unit | `pytest -q tests/record/test_tool_recording.py tests/record/test_log.py tests/record/test_schemas.py` | ✅ extend | ⬜ pending |
| 107-01-T2 | EVAL-02, TEAM-01 (folded todo) | PreToolUse hook injects the agent id into Bash calls of a bound run; 14 hook events | unit | `pytest -q tests/record/test_hook.py tests/record/test_hook_settings.py tests/test_startup_cost.py` | ✅ extend | ⬜ pending |
| 107-02-T1 | EVAL-02 | team, specialist-to-specialist matrix, inputs and nudges, runtime/attempts (launcher and slash runs), models | unit | `pytest -q tests/record/test_mechanics.py` (test_direct_messages, test_input_classification, test_runtime_attempts) | ❌ W0 (`tests/record/test_mechanics.py`) | ⬜ pending |
| 107-02-T2 | EVAL-02, TEAM-01 | tool usability rules, attribution, tokens deduplicated by message id, strict D-07 gate (caps 0/0, `launcher_ended` rule) | unit | `pytest -q tests/record/test_mechanics.py` (test_tool_usability, test_tokens_dedup, test_team_gate) | ❌ W0 (same file) | ⬜ pending |
| 107-02-T3 | EVAL-02 | `ailsa run mechanics` single run, results tree + table, `--out` refusal inside a run folder, unchanged run folder, gate exit codes incl. nudged run | CLI | `pytest -q tests/record/test_run_commands.py tests/record/test_mechanics.py` | ✅ extend | ⬜ pending |
| 107-03-T1 | EVAL-03 | per-host fingerprint of a synthetic SQLite DB (DDL hash, max rowid, sampled checksums, empty tables), Python and library versions | unit | `pytest -q tests/record/test_parity.py` (test_fingerprint) | ❌ W0 (`tests/record/test_parity.py`) | ⬜ pending |
| 107-03-T2 | EVAL-03 | compare: FAIL on any difference incl. library and Python patch level, explicit waivers, WARN rules, remote leg via fake ssh, exit 0/1/2 | unit | `pytest -q tests/record/test_parity.py tests/record/test_remote.py` (test_compare_exit_codes, test_remote) | ❌ W0 (same file) | ⬜ pending |
| 107-03-T3 | EVAL-03 | `ailsa parity` command group, registry entry, excluded from tool recording | CLI | `pytest -q tests/record/test_parity.py tests/test_cli_main.py tests/test_startup_cost.py tests/record/test_tool_recording.py` | ✅ extend | ⬜ pending |
| 107-04-T1 | EVAL-01 | seeded draw deterministic, strata, exclusions, spike disjointness, no-result cap, never emits answer columns | unit (synthetic data) | `pytest -q tests/test_eval_sample.py` | ❌ W0 (`tests/test_eval_sample.py`) | ⬜ pending |
| 107-04-T2 | EVAL-01 | real private draw: 25 rows by allocation, 3 spike rows, overlap 0, excluded-in-sample 0, no-result count <= 4 | script check (aggregates only) | `python tests/case-benchmark/draw_eval_sample.py --check ~/Dropbox/develop/data/nmrdata/eval-sample-2026-11` | created by 107-04-T1 | ⬜ pending |
| 107-05-T1 | TEAM-01 | `--result-file`; interactive runner contract and fake-binary run | unit + script contract | `pytest -q tests/test_team_driver.py` (and `tests/record/test_launcher.py` alone) | ❌ W0 (`tests/test_team_driver.py`) | ⬜ pending |
| 107-05-T2 | TEAM-01 | driver core: completion → one `/exit`, trust dialog, bypass abort, no-start, busy rule by executable, stall detected despite fence text, capped nudges, exit fallback | unit (fake tmux, fake process table, fake run folder) | `pytest -q tests/test_team_driver.py` (test_busy_rule, test_stall_detected_despite_fence_text, …) | ❌ W0 (same file) | ⬜ pending |
| 107-05-T3 | TEAM-01 | sweep touches only this run's processes; batch entry, env contract, signals, post-run evidence, summary.tsv; terminal end marker (`terminal`, `end_reason`) in every driver.json and skip on a terminal driver.json | unit | `pytest -q tests/test_team_driver.py` (test_sweep_only_this_run, test_driver_json_shape, test_terminal_marker, …) | ❌ W0 (same file) | ⬜ pending |
| 107-06-T1 | TEAM-01 | watchdog abort accepts interactive launchers by recorded pid, kills non-leader harness trees, still spares foreign processes | unit + live sleepers | `pytest -q tests/test_benchmark_scripts.py` | ✅ extend | ⬜ pending |
| 107-06-T2 | TEAM-01, EVAL-03 | launch routes with `< /dev/null`, smoke overrides (`--model`, `--claude-bin`, `--data-dir`, `--max-attempts`), `--case-glob` and the effective data folder in every probe (pending, model check, abort's `launcher.pid` lookup; probe scripts run locally against a tmp tree with a non-benchmark name), terminal-marker pending rule, parity preflight with waivers, `--local-claude-bin` and a 240 s timeout | unit (dry-run, local probe scripts, live sleepers, monkeypatched subprocess) | `pytest -q tests/test_benchmark_scripts.py` | ✅ extend | ⬜ pending |
| 107-06-T3 | EVAL-02, TEAM-01 | headless runner writes postcheck/mechanics (postcheck with terminal marker, also on refusal paths), `--agents` and fence variant, agent generator leaves the skill unchanged | unit + script contract | `pytest -q tests/test_benchmark_scripts.py tests/test_skill_files_unchanged.py` | ✅ extend | ⬜ pending |
| 107-07-T1 | all | Sheldon at the phase head; full suite, ruff, mypy no worse than baseline | integration (Sheldon) | `ssh sheldon 'git -C /mnt/raid_drive/chris/lucy-ng rev-parse HEAD; git -C /mnt/raid_drive/chris/ailsa-106.1/repo rev-parse HEAD'` + gate log | n/a | ⬜ pending |
| 107-07-T2 | EVAL-03, TEAM-01 | first real parity run (exit 1, named FAILs), spike inputs, named-helper smoke under the watchdog (`--case-glob terpineol`) | integration (real hosts) | `test -s …/spike/parity-first.json && ssh sheldon '…agents.json check…; ls …/smoke-named*/terpineol/postcheck.json'` | n/a | ⬜ pending |
| 107-07-T3 | TEAM-01, EVAL-02, EVAL-03 | team smoke under the watchdog, D-06 pin decision, named-helper re-smoke on the new pin if it switched, last parity run and "Waivers for Plan 08" | integration (Sheldon) | `ssh sheldon 'ls …/smoke-team-2.1.332*/terpineol/driver.json; tmux ls … grep -c ailsa-team-' && ls …/spike/parity-*.json` | n/a | ⬜ pending |
| 107-08-T1 | TEAM-01, EVAL-02 | route (b) three gating runs, strict gate report | integration (real model runs) | `ssh sheldon 'ls …/spike-team*-report/table.json && ls …/spike-team*/*/driver.json \| wc -l'` | n/a | ⬜ pending |
| 107-08-T2 | TEAM-01, EVAL-02 | route (a) targeted runs (three if peer messaging appears), strict gate report | integration (real model runs) | `ssh sheldon 'ls …/spike-named-report/table.json && ls …/spike-named/*/postcheck.json \| wc -l'` | n/a | ⬜ pending |
| 107-09-T1 | TEAM-01 | 107-SPIKE.md with decision, stalled runs marked, no dataset names | doc check | `test -f …/107-SPIKE.md && ! grep -qE "\bCASE[0-9]+\b" …/107-SPIKE.md && grep -q "^## Decision" …/107-SPIKE.md` | n/a | ⬜ pending |
| 107-09-T2 | TEAM-01 (D-08) | owner decision only when no route passed; otherwise "D-08 not triggered" | doc check (checkpoint) | `grep -qE "D-08 not triggered\|Owner decision" …/107-SPIKE.md` | n/a | ⬜ pending |
| 107-10-T1 | EVAL-02, TEAM-01 | RUN-RECORD docs for mechanics report, agent ids, `--result-file`; todo closed | doc check | `grep -q "ailsa run mechanics" docs/RUN-RECORD.md && grep -q "AILSA_AGENT_ID" docs/RUN-RECORD.md && …` | n/a | ⬜ pending |
| 107-10-T2 | EVAL-01, EVAL-03, TEAM-01 | BENCHMARK pin, parity, sample procedure; runner and watchdog docs | doc check + doc contract tests | `grep -q "ailsa parity check" docs/BENCHMARK.md && … && pytest -q tests/test_benchmark_scripts.py` | n/a | ⬜ pending |
| 107-10-T3 | all | final full gate on Sheldon when code changed after the 107-07 gate | integration (Sheldon) | `git log --oneline -1 && ssh sheldon 'git -C /mnt/raid_drive/chris/lucy-ng rev-parse HEAD'` | n/a | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

No separate scaffold wave: every missing test file is created test-first by the task that needs it.

- [ ] `tests/record/test_mechanics.py` — EVAL-02 (107-02-T1, invented fixtures only)
- [ ] `tests/record/test_parity.py` — EVAL-03 (107-03-T1, synthetic SQLite files only)
- [ ] `tests/test_eval_sample.py` — EVAL-01 (107-04-T1, synthetic data only)
- [ ] `tests/test_team_driver.py` — TEAM-01 (107-05-T1, fakes only)
- [ ] watchdog and runner tests extended in `tests/test_benchmark_scripts.py` — TEAM-01, EVAL-02, EVAL-03 (107-06)
- [ ] no framework install needed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real private draw: ~25 rows, no overlap with spike set, no excluded dataset, allocation met | EVAL-01 | needs the private answer-bearing data; never in the repo or CI | 107-04-T2: the draw script's `--check` mode on the private folder; it prints aggregates only |
| Parity check on the real hosts fails loudly on today's known differences | EVAL-03 | needs both real hosts | 107-07-T2: `ailsa parity check --remote sheldon …`; expect exit 1 naming each difference (LSD version, fragment DB, RDKit and Python patch level) |
| Spike: 3 of 3 runs on 3 small blind datasets meet D-07 under the strict gate (no nudge, no resume) | TEAM-01 | real model runs on Sheldon | 107-08: mechanics report per run + `ailsa run mechanics --results … --gate` with default caps |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies (checker iteration 1 confirmed)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references (each created test-first by its own task)
- [x] No watch-mode flags
- [x] Feedback latency < 30s (local per-task checks; mypy and the full suite on Sheldon)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** planned (execution pending)
