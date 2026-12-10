---
phase: 110
slug: comparison-run
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-12-10
---

# Phase 110 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.
> This phase measures; it adds no feature code. Verification is by commands and checked
> artefacts (see `110-RESEARCH.md` § Validation Architecture). The existing guard tests prove the
> skill is unchanged (D-09).

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (existing) for the unchanged-skill guard; command checks for the measurement |
| **Config file** | `pyproject.toml` / `.planning/config.json` `workflow.test_command` |
| **Quick run command** | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_files_unchanged.py tests/test_skill_frontier.py -q` |
| **Full suite command** | not required (nothing in `src/` changes); after a runner fix: the touched tests on one command line, never mixing `tests/` and `tests/record/`, on Sheldon if over one minute |
| **Estimated runtime** | ~10 seconds (quick run) |

---

## Sampling Rate

- **After every task that edits a tracked file:** name-leak check (sample names from the private `cases.txt` against tracked files and the diff, prints only a count, must be 0); for `docs/` edits also `python scripts/coconut_credit.py check --group docs` (exit 0).
- **Per pass:** 25 case folders with `meta.json`; model `claude-opus-5-5`, Claude Code 2.1.332, `time_budget.limit_s == 10800` in every run; mechanics `--gate --flow` over the pass (exit recorded, 0 not required, D-02); scorecard with 25 rows and the correction line; hygiene (no leftover processes on Sheldon, lane panes closed, Ponder backup with equal file count and byte sum).
- **Before `/gsd:verify-work`:** both scorecards, statistics output, `110-COMPARISON.md`, docs section, paper note, leak checks, quick run green, `git diff <start commit> HEAD -- src scripts tests pyproject.toml` empty or only reported runner fixes.
- **Max feedback latency:** a pass takes about a day; checks run at its end.

---

## Per-Task Verification Map

| Check | Requirement / decision | Threat Ref | Secure Behavior | Test Type | Automated Command | Status |
|-------|------------------------|------------|-----------------|-----------|-------------------|--------|
| 50 runs under stated conditions | MEAS-01, D-04, D-06, D-07 | — | N/A | command | `ailsa run mechanics --results … --cases-file … --gate --flow --expect-model claude-opus-5-5 --out …` + `meta.json` count = 25 per pass | ⬜ pending |
| 50 graded runs | MEAS-01 | T-110 answer key | grading on vitus only | command | `grade_blind.py` (with `CASE_GROUNDTRUTH`) stderr "applied N answer-key correction(s)"; 25 rows per scorecard | ⬜ pending |
| Bar evaluated | D-01 | — | N/A | artefact | `110-COMPARISON.md` states H1, H2, H1+H2 ≥ 20 | ⬜ pending |
| Variation stated | MEAS-01, D-04 | — | N/A | artefact | both/one/neither sum to 25, agreement rate in report | ⬜ pending |
| MEAS-02 not chosen | MEAS-02, D-05 | — | N/A | grep | `grep -n "MEAS-02" .planning/REQUIREMENTS.md` shows the note, box unticked | ⬜ pending |
| Roadmap reworded | D-03 | — | N/A | grep | `grep -n "not worse" .planning/ROADMAP.md` in § Phase 110 | ⬜ pending |
| Skill and tools unchanged | D-09 | — | N/A | unit + git | quick run + `git diff <start> HEAD -- src scripts tests pyproject.toml` | ⬜ pending |
| Infrastructure re-runs documented | D-02 | — | N/A | artefact | report table lists each re-run with end reason and fresh folder | ⬜ pending |
| Public text safe | D-10 | T-110 leak | no names, identities, vendor, access details | grep | name-leak count 0; vendor/relay greps empty; `coconut_credit.py check --group docs` exit 0 | ⬜ pending |
| Push only with owner's yes | D-10 | T-110 publish | no push before the final owner step | review | no `git push` in any non-final plan | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] Private statistics script (pairs, sign test, Wilson interval, strata, mechanics aggregates), standard library only, in the private folder (or in `scripts/` without names, with a unit test on synthetic data).
- [ ] Private ordered case lists for the two passes with the recorded seed.
- [ ] Name-leak check command prepared once (reads `cases.txt`, prints only a count).

*No new framework install.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Push of the public repo | D-10 | outward-facing, owner's decision | final wave: owner says yes; orchestrator re-scans the push range, then pushes |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency acceptable for a measurement phase (checks at pass end)
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
