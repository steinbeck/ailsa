---
phase: 109
slug: rework-the-case-workflow
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-12-07
---

# Phase 109 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (pinned env `~/.venvs/ailsa-pinned`) |
| **Config file** | `pyproject.toml`; quick command in `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_lite.py tests/test_skill_frontier.py tests/test_skill_files_unchanged.py tests/test_cli_skill.py tests/test_skill_frontier_record.py tests/test_freeze.py tests/test_benchmark_scripts.py tests/test_cli_database_help.py -q` |
| **Full suite command** | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest -q` — over one minute: run on Sheldon (code by git bundle + fast-forward), never locally |
| **Estimated runtime** | quick command and single new test files under 60 s locally each |

---

## Sampling Rate

- **After every task commit:** the quick command plus the task's own new or extended test file (each under a minute locally).
- **After every plan wave:** `pytest tests/record tests/test_team_driver.py -q` locally if under a minute, otherwise on Sheldon.
- **Before `/gsd-verify-work`:** full suite green on Sheldon, then the test round (6–10 runs, D-10/D-11).
- **Max feedback latency:** 60 seconds locally.

---

## Per-Task Verification Map

Task IDs are filled in by the planner/executor; the requirement-level map from research:

| Requirement | Behavior | Test Type | Automated Command | File Exists | Status |
|-------------|----------|-----------|-------------------|-------------|--------|
| FLOW-01 | Gate 1: solver refuses an unapproved or edited LSD file, passes an approved one; untouched outside a run and for non-frontier runs | unit | `pytest tests/test_lsd_run_gate.py -q` | ❌ W0 | ⬜ pending |
| FLOW-01 | Gate 2: finalize refuses without identity verdict (and coverage PASS when multiplicity-ambiguous); passes with them | unit | `pytest tests/record/test_finalize_gates.py tests/record/test_run_gate_cmd.py -q` (plan 09) | ❌ W0 | ⬜ pending |
| FLOW-01 | Gate 3: coordinator refused for pick / lsd run / lsd rank; specialists and unattributed callers pass | unit | `pytest tests/record/test_gate_coordinator.py -q` | ❌ W0 | ⬜ pending |
| FLOW-01 | Gate infrastructure error fails open with a warning (no stall) | unit | `pytest tests/record/test_gates.py -q` | ❌ W0 | ⬜ pending |
| FLOW-01 | `gate.result` / `validation.result` events written, folded, rendered; mechanics `channels`/`gates` blocks and `--flow` criteria; refusal not counted as unusable | unit | `pytest tests/record/test_mechanics.py -k "flow or gate or channel" -q` | extend | ⬜ pending |
| FLOW-01 | `ailsa lsd validate --approve` writes the approval (DA only) | unit | `pytest tests/test_lsd_validate.py -k approve -q` | extend | ⬜ pending |
| FLOW-01 | Skill texts: no TeamCreate/Task tools, named Agent spawns, SendMessage in specialist tools, DA replies to engineer and copies coordinator | grep-contract | `pytest tests/test_skill_frontier_record.py tests/test_skill_frontier.py tests/test_skill_flow.py -q` (plans 12, 15, 17, 18) | rewrite | ⬜ pending |
| FLOW-01 | Hash manifest regenerated with every skill text change | guard | `pytest tests/test_skill_files_unchanged.py -q` | ✅ | ⬜ pending |
| FLOW-02 | Rank-1/rank-2 margin block in both ranking JSONs and the recorded ranking | unit | `pytest tests/test_ranking_margin.py tests/record/test_ranking_artefact.py -q` (plan 02) | ❌ W0 | ⬜ pending |
| FLOW-02 | `ailsa check --require-accurate` fails without a loadable accurate tier | unit | `pytest tests/test_cli_check.py -k accurate -q` | extend | ⬜ pending |
| FLOW-02 | Parity fingerprint reports the accurate tier | unit | `pytest tests/record/test_parity.py -k accurate -q` | extend | ⬜ pending |
| FLOW-02 | Atom-index invariant: every COCONUT shift row points at a carbon of the stored SMILES with the stored H count | unit | `pytest tests/test_atom_index_base.py -q` (plan 04) | ❌ W0 | ⬜ pending |
| FLOW-02 | Detection "no data" branch present in skill text | grep-contract | `pytest tests/test_skill_flow.py -q` (plans 07, 10, 12-18) | ❌ W0 | ⬜ pending |
| FLOW-03 | Every kept rule has a failure sentence; removal list present; loss audit clean | script check | `python scripts/skill_rule_inventory.py …` (outputs outside the repo) | exists (106) | ⬜ pending |
| FLOW-03 | Skill lint and answer scan stay green | lint | `pytest tests/test_skill_frontier.py tests/test_skill_answer_scan.py -q` | ✅ | ⬜ pending |
| Folded | Team driver WR-01..WR-06 fixed test-first | unit | `pytest tests/test_team_driver.py -q` | extend | ⬜ pending |
| Phase gate | Test round 6–10 runs: `ailsa run mechanics --gate --flow --expect-model claude-opus-5-5` all true | integration (Sheldon) | watchdog `--route team` | — | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] Gate test fixtures: temp run with `run.created.request.skill == "ailsa"`, `agent.spawned` events, `AILSA_AGENT_ID` env (`tests/record/test_gates.py`, `test_finalize_gates.py`, `test_gate_coordinator.py`, `tests/test_lsd_run_gate.py`)
- [ ] Fixture with a COCONUT-style and an NMRShiftDB-style shift row for the atom-index test
- [ ] PyTorch in the AILSA environments on vitus and Sheldon (accurate tier)
- [ ] One spike-run mechanics matrix checked for the coordinator's address (lead name)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Test round on Sheldon finishes unattended with channels and gate decisions visible | FLOW-01..03 (phase gate, D-11) | Needs real Claude Code team runs on the compute host | Run via `uat_watchdog.py --route team` with ceiling 50 %, then `ailsa run mechanics --gate --flow` on vitus over the copied results |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
