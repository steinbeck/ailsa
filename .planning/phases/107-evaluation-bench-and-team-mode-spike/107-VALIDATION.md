---
phase: 107
slug: evaluation-bench-and-team-mode-spike
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-11-28
---

# Phase 107 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Derived from `107-RESEARCH.md` § Validation Architecture.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (project venv `$HOME/.venvs/ailsa/bin/python -m pytest`) |
| **Config file** | `pyproject.toml`; GSD quick set in `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `$HOME/.venvs/ailsa/bin/python -m pytest tests/record/test_mechanics.py tests/record/test_parity.py tests/test_eval_sample.py tests/test_benchmark_scripts.py -q` |
| **Full suite command** | `$HOME/.venvs/ailsa/bin/python -m pytest -q` — on Sheldon only (exceeds one minute on the maintainer Macs) |
| **Estimated runtime** | quick set < 30 s on vitus; full suite several minutes on Sheldon |

---

## Sampling Rate

- **After every task commit:** Run the quick run command (only the files that exist at that point)
- **After every plan wave:** quick set + `tests/test_skill_files_unchanged.py tests/test_skill_frontier.py` (no guarded skill text changed)
- **Before `/gsd:verify-work`:** full suite green on Sheldon; parity check run once and its JSON kept; mechanics report produced for every spike run
- **Max feedback latency:** 30 seconds (local)

---

## Per-Task Verification Map

Rows are per requirement; the planner maps them to task IDs.

| Requirement | Behavior | Test Type | Automated Command | File Exists | Status |
|-------------|----------|-----------|-------------------|-------------|--------|
| EVAL-02 | specialist-to-specialist message matrix from a fixture event log | unit | `pytest tests/record/test_mechanics.py -k direct_messages -x` | ❌ W0 | ⬜ pending |
| EVAL-02 | tokens de-duplicated by `message.id`, per agent | unit | `pytest tests/record/test_mechanics.py -k tokens -x` | ❌ W0 | ⬜ pending |
| EVAL-02 | usable/unusable tool-output rule table | unit | `pytest tests/record/test_mechanics.py -k tool_usability -x` | ❌ W0 | ⬜ pending |
| EVAL-02 | runtime/attempts for launcher and slash-started runs | unit | `pytest tests/record/test_mechanics.py -k runtime -x` | ❌ W0 | ⬜ pending |
| EVAL-02 | `ailsa run mechanics --format json` + across-sample table; writes nothing into the run folder | CLI | `pytest tests/record/test_run_commands.py -k mechanics -x` | ❌ W0 (extend) | ⬜ pending |
| EVAL-02 (folded todo) | tool events carry the agent id in team runs | unit | `pytest tests/record/test_hook.py tests/record/test_events.py -k agent -x` | ✅ extend | ⬜ pending |
| EVAL-03 | fingerprint of a synthetic SQLite DB (DDL hash, counts, sampled checksum, empty tables) | unit | `pytest tests/record/test_parity.py -k fingerprint -x` | ❌ W0 | ⬜ pending |
| EVAL-03 | compare: named difference per field → exit 1; probe failure → exit 2 | unit/CLI | `pytest tests/record/test_parity.py -k exit -x` | ❌ W0 | ⬜ pending |
| EVAL-03 | remote leg via fake ssh | unit | `pytest tests/record/test_parity.py -k remote -x` | ❌ W0 | ⬜ pending |
| EVAL-01 | seeded draw deterministic, honours strata and exclusions, never emits answer columns | unit (synthetic data) | `pytest tests/test_eval_sample.py -x` | ❌ W0 | ⬜ pending |
| TEAM-01 | watchdog accepts interactive launchers, still rejects foreign processes | unit | `pytest tests/test_benchmark_scripts.py -k watchdog -x` | ✅ extend | ⬜ pending |
| TEAM-01 | driver: done detection → exit, stall → capped nudge, process sweep (fake tmux + fake run folder) | unit | `pytest tests/test_benchmark_scripts.py -k driver -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/record/test_mechanics.py` — EVAL-02 (fixtures from public-example run records only)
- [ ] `tests/record/test_parity.py` — EVAL-03
- [ ] `tests/test_eval_sample.py` — EVAL-01 (synthetic data only)
- [ ] driver + watchdog tests in `tests/test_benchmark_scripts.py` — TEAM-01
- [ ] no framework install needed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real private draw: ~25 rows, no overlap with spike set, no excluded dataset, allocation met | EVAL-01 | needs the private answer-bearing data; never in the repo or CI | run the draw script's check mode on the private folder; it prints aggregates only |
| Parity check on the real hosts fails loudly on today's known differences | EVAL-03 | needs both real hosts | `ailsa parity check --remote sheldon`; expect exit 1 naming each difference |
| Spike: 3 of 3 runs on 3 small blind datasets meet D-07 | TEAM-01 | real model runs on Sheldon | mechanics report per run + the D-07 gate over the spike results |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
