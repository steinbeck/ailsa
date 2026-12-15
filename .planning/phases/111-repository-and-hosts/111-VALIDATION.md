---
phase: 111
slug: repository-and-hosts
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-12-15
---

# Phase 111 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> Source: `111-RESEARCH.md` § "I. Validation Architecture".

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (`~/.venvs/ailsa-pinned` on vitus; `.venv` of the new checkout on the compute host) |
| **Config file** | `pyproject.toml` (`[tool.pytest.ini_options]`); quick command in `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `PATH="$HOME/opt/ailsa-bin:$PATH" $HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_lite.py tests/test_skill_frontier.py tests/test_skill_files_unchanged.py tests/test_cli_skill.py tests/test_skill_frontier_record.py tests/test_freeze.py tests/test_benchmark_scripts.py tests/test_cli_database_help.py -q` plus the new test files of the task |
| **Full suite command** | `.venv/bin/python -m pytest` in `/mnt/raid_drive/chris/ailsa` on the compute host (never on vitus: over one minute) |
| **Estimated runtime** | quick < 60 s on vitus; full suite several minutes on the compute host |

---

## Sampling Rate

- **After every task commit:** quick command plus the task's new test files
- **After every plan wave:** quick command plus `ruff check src tests`
- **Before `/gsd:verify-work`:** full suite and `mypy src/ailsa` green on the compute host in the new checkout
- **Max feedback latency:** 60 seconds on vitus

---

## Per-Task Verification Map

| Item | Requirement | Test Type | Automated Command | File Exists | Status |
|------|-------------|-----------|-------------------|-------------|--------|
| No `lucy` entry point or symbol | PKG-01 (D-14) | unit | `pytest tests/test_cli_entry_points.py -x` | ❌ W0 | ⬜ pending |
| Watchdog halts on repeated skip / no case folder | folded todo | unit | `pytest tests/test_benchmark_scripts.py -k relaunch -x` | ❌ W0 | ⬜ pending |
| `has_dataset` accepts formula file name case-insensitively | folded todo | unit | `pytest tests/test_blind_case_batch.py -x` (or `-k has_dataset`) | ❌ W0 | ⬜ pending |
| `REMOTE_REPO` is `/mnt/raid_drive/chris/ailsa`; old `_KEEP` entry gone | REPO-01 (D-05) | unit | `pytest tests/test_benchmark_scripts.py -x` | partly | ⬜ pending |
| Local and compute-host `origin` = `https://github.com/steinbeck/ailsa.git` / `git@github.com:steinbeck/ailsa.git` | REPO-01 | scripted | `git remote -v`; `ssh sheldon 'git -C /mnt/raid_drive/chris/ailsa remote -v'` | n/a | ⬜ pending |
| Skill links, editable `.pth`, LaunchAgent gone, bridge symlink | REPO-02 | scripted | `readlink` on the skill links; `cat …/_editable_impl_ailsa.pth`; `launchctl list \| grep -ci lucy` = 0; `ls -la ~/Dropbox/develop` | n/a | ⬜ pending |
| Planning docs speak the new name; history untouched | REPO-03 | grep | `grep -n "^# " .planning/PROJECT.md .planning/STATE.md .planning/ROADMAP.md`; `git diff --stat <base> -- .planning/phases .planning/milestones` touches only `111-*` | n/a | ⬜ pending |
| Parity without waivers; DEMO1 proof run rank 1 | D-07 | integration (compute host) | `ailsa parity check` exit 0; grading on vitus | n/a | ⬜ pending |
| Deck values match `docs/BENCHMARK.md` | folded | grep | no stale 180/256, 70.3 %, 191, 74.6 % in `docs/infographics/build.py` | n/a | ⬜ pending |
| Wheel and sdist clean, metadata valid, install works | PKG-01 | integration | `twine check`; file listing; clean venv install on the compute host | n/a | ⬜ pending |
| Tags `v11.0`, `v0.1.0` annotated on the same commit | REPO-04 | scripted | `git for-each-ref refs/tags/v11.0 refs/tags/v0.1.0 --format='%(objecttype) %(*objectname)'` | n/a | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_cli_entry_points.py` — replaces `tests/test_cli_deprecated_alias.py` in the same commit
- [ ] `has_dataset` tests (new `tests/test_blind_case_batch.py` or additions to an existing test that already imports `tests/case-benchmark`)
- [ ] relaunch-guard tests in `tests/test_benchmark_scripts.py`
- [ ] assertion for the new `REMOTE_REPO`
- [ ] new test files added to `workflow.test_command` in `.planning/config.json` (same edit as the REPO-03 project-name change)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Public push of commits and tags; GitHub release page | REPO-04 | outward-facing, owner yes | owner approves; lane pushes; check release page in browser/`gh release view` |
| PyPI upload, PyPI page rendering, `pip install ailsa` from PyPI | PKG-01 | irreversible, owner yes | after the yes: upload explicit files; fresh venv on the compute host installs 0.1.0 |
| Folder rename and lane restart in `~/Dropbox/develop/ailsa` | REPO-02 | the lane ends itself; owner restarts it | new lane finds its memory and the STATE.md block |
| Dropbox behaviour on the laptop after the rename | REPO-02 | laptop not reachable from the lane | owner checks once that `~/Dropbox/develop/ailsa` and the bridge appear |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60 s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
