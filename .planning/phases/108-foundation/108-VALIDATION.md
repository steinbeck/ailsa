---
phase: 108
slug: foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-11-29
---

# Phase 108 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Derived from `108-RESEARCH.md` § Validation Architecture.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (Sheldon 9.1.1, vitus 9.0.2), click `CliRunner` for CLI tests |
| **Config file** | `pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `PYTHONDONTWRITEBYTECODE=1 $HOME/.venvs/ailsa/bin/python -m pytest -p no:cacheprovider -q <touched test files>` (vitus, each under 30 s) |
| **Full suite command** | `.venv/bin/python -m pytest -q` + `ruff check src tests` + `mypy src/ailsa` — **on Sheldon only** (exceeds one minute; baseline 2581 passed / 44 skipped, ruff 268, mypy 121 errors in 33 files) |
| **Estimated runtime** | quick < 30 s per file on vitus; full suite several minutes on Sheldon |

---

## Sampling Rate

- **After every task commit:** the task's own test files + `ruff check` on touched files (vitus, < 30 s)
- **After every plan wave:** quick set + `tests/test_skill_files_unchanged.py tests/test_skill_frontier.py tests/test_cli_main.py tests/test_startup_cost.py`
- **Before `/gsd-verify-work`:** full suite, ruff and mypy on Sheldon green against baseline; `ailsa check` exit 0 on both hosts; `ailsa parity check --remote sheldon …` exit 0 without `--waive`
- **Max feedback latency:** 30 seconds locally

**One-minute rule:** nothing longer than a minute runs on vitus. The bond-pair build, the full suite, mypy and zip creation run on Sheldon.

---

## Per-Task Verification Map

Task IDs bound by the planner (2026-11-29). `108-NN-Tk` = plan NN, task k.

| Task | Req | Behavior | Test Type | Automated Command | File Exists | Status |
|------|-----|----------|-----------|-------------------|-------------|--------|
| 108-01-T2 | FOUND-01 | `database generate-bond-pairs` fills table on synthetic DB, `--replace` rebuild, leaves `schema_version` unchanged, refuses 0 rows, detect hhb end to end | unit/CLI | `pytest -q tests/test_cli_bond_pairs.py tests/test_bond_pair_generator.py tests/test_cli_database_help.py` | ❌ W0 (new `tests/test_cli_bond_pairs.py`) | ⬜ pending |
| 108-08-T1 | FOUND-01 | after real build on Sheldon, `detect hhb/hybridisation/neighbours` return data | operational | `ssh sheldon '… ailsa detect hhb <formula> --format json'` | ops | ⬜ pending |
| 108-08-T3 | FOUND-01 | vitus DB holds the same bond_pair_stats rows; parity DB fields equal | operational | row counts + `ailsa parity fingerprint` comparison | ops | ⬜ pending |
| 108-10-T1 | FOUND-01 | public figshare file is schema 3 (evidence recorded); upload package ready | operational | figshare API md5/size vs local zip | ops | ⬜ pending |
| 108-11-T1 | FOUND-01 | download resolves via figshare API, verifies md5, refuses mismatch | unit/CLI | `pytest -q tests/test_cli_database.py tests/test_cli_database_help.py` | extend | ⬜ pending |
| 108-01-T1 | FOUND-02 | `detect hhb`: table missing / empty / populated (formula present, absent, HHB-free) | unit | `pytest -q tests/test_detection_hhb.py` | ❌ W0 | ⬜ pending |
| 108-01-T1 | FOUND-02 | hybridisation/neighbours on schema-3-style DB report `has_data: false` | unit | `pytest -q tests/test_detection_hybridisation.py tests/test_detection_neighbours.py` | extend | ⬜ pending |
| 108-02-T1 | FOUND-03 | guard drops fragments with heavy atoms ≥ molecule and unparseable SMILES; counted from SMILES | unit | `pytest -q tests/test_fragment_searcher.py` | extend | ⬜ pending |
| 108-02-T2 | FOUND-03 | missing `--formula` exits 2; heavy_atom_fraction in JSON; env-var lookup incl. set-but-missing | unit/CLI | `pytest -q tests/test_cli_database.py tests/test_database_finder.py` | extend | ⬜ pending |
| 108-02-T3 | FOUND-03 | watchdog exports LUCY_FRAGMENTS_DATABASE, parity gets `--remote-fragments` | unit | `pytest -q tests/test_benchmark_scripts.py -k "database or parity or fragments"` | extend | ⬜ pending |
| 108-08-T2 | FOUND-03 | on Sheldon a guarded search from a foreign cwd finds the fragment DB via env var and tier | operational | `ssh sheldon 'cd /tmp && … ailsa fragment search … --formula …'` | ops | ⬜ pending |
| 108-06-T1/T2 | FOUND-04 | `ailsa check`: each capability failing in turn → exit 1 with fix line; probe error → exit 2 | unit/CLI | `pytest -q tests/test_cli_check.py tests/test_cli_main.py tests/test_startup_cost.py` | ❌ W0 | ⬜ pending |
| 108-07-T1 | FOUND-04 | status/case call `ailsa check`; no fixed relative DB path remains | skill lint | `pytest -q tests/test_skill_frontier.py tests/test_skill_files_unchanged.py` | exists | ⬜ pending |
| 108-11-T3 | FOUND-04 | `ailsa check` exit 0 on both hosts | operational | `ailsa check --format json` (vitus) and via `ssh sheldon` | ops | ⬜ pending |
| 108-03-T1/T2 | FOUND-05 | `lsd validate`: one test per check id, diff checks, `FORM`, md5, exit codes 0/1/2 | unit/CLI | `pytest -q tests/test_lsd_validate.py tests/test_cli_lsd.py` | ❌ W0 | ⬜ pending |
| 108-07-T2 | FOUND-05 | DA text calls `ailsa lsd validate`; no mechanical shell snippet left | skill lint | `pytest -q tests/test_skill_frontier.py tests/test_skill_files_unchanged.py` + grep | exists | ⬜ pending |
| 108-04-T1/T2 | FOUND-06 | sanitise check finds every leak route (title, `$$` path, `##$NAME`, binary bytes, UTF-16, zip/tar member, directory name, root name, symlink); clean tree passes; unreadable file exit 2; output never echoes the token | unit/CLI | `pytest -q tests/test_sanitise.py` | ❌ W0 | ⬜ pending |
| 108-07-T3 | FOUND-06 | `/ailsa:sanitise` calls `ailsa sanitise run/check` | skill lint | `pytest -q tests/test_skill_frontier.py tests/test_skill_files_unchanged.py` | exists | ⬜ pending |
| 108-05-T1 | Todo (2D picker) | empty 2D result returns zero peaks, CLI text + JSON | unit | `pytest -q tests/test_peak_picker_2d.py tests/test_cli_pick.py` | extend | ⬜ pending |
| 108-05-T2 | Todo (hosegen) | with hosegen blocked, the three files skip instead of fail | unit | `PYTHONPATH=<sitecustomize blocking hosegen> pytest -q tests/test_ranking.py tests/test_prediction.py tests/test_ranking_assigned.py` | extend | ⬜ pending |
| 108-11-T3 | Todo (hosegen) | whole suite with hosegen blocked: 0 failed (Sheldon) | operational | detached pytest on Sheldon with the blocker | ops | ⬜ pending |
| 108-09-T1..T3 | Host alignment | LSD 3.5.3 + pinned libs on vitus; parity without waivers | operational | `ailsa parity check --remote sheldon …` (exit 0, no `--waive`) | ops | ⬜ pending |
| 108-11-T3 | Host alignment | final parity without waivers; full suite/ruff/mypy on Sheldon | operational | gate script + `ailsa parity check …` | ops | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_detection_hhb.py` — FOUND-02
- [ ] `tests/test_cli_bond_pairs.py` — FOUND-01 (generate-bond-pairs CLI)
- [ ] `tests/test_cli_check.py` — FOUND-04
- [ ] `tests/test_lsd_validate.py` — FOUND-05
- [ ] `tests/test_sanitise.py` — FOUND-06 (synthetic names only; repo is public)
- [ ] `tests/conftest.py` `requires_hosegen` marker — folded todo
- Framework install: none

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| New figshare version published | FOUND-01 / D-03 | no figshare token; owner uploads in the browser | owner uploads the prepared zip + record text as a new version of 10.6084/m9.figshare.31073554; then confirm via the public API that md5 matches the prepared zip |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30 s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
