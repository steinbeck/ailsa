---
phase: 107-evaluation-bench-and-team-mode-spike
verified: 2026-11-29T00:00:00Z
status: passed
score: 4/4 must-haves verified
overrides_applied: 0
gaps: []
deferred:
  - truth: "Team-driver robustness (WR-01..WR-06: harness-start detection, failed ps, re-run adoption, dotted case names, snapshot cap, tmux env)"
    addressed_in: "Phase 109"
    evidence: ".planning/todos/pending/2026-11-29-team-driver-robustness.md (resolves_phase: 109)"
---

# Phase 107: Evaluation bench and team-mode spike - Verification Report

**Phase Goal:** Every later change to the skill can be measured against the old configuration, every run reports how it actually executed, and there is a decided, working way to run the agent team unattended.
**Status:** passed. Initial verification, no previous VERIFICATION.md.

## Observable Truths

| # | Truth (ROADMAP success criterion) | Status | Evidence |
|---|---|---|---|
| 1 | Fixed sample of about 25 blind datasets, stratified by heavy-atom count, solved and unsolved mixed, recorded privately with the old configuration's result | VERIFIED | Private `eval-sample-2026-11/sample.tsv` has 25 rows. Four heavy-atom strata (4/6/7/8 datasets). 12 solved and 13 unsolved. Columns `old_verdict_kind`, `old_verdict`, `old_rank`, `old_arm` are filled for every row. `spike.tsv` has 3 datasets and 0 overlap with the sample. Seed, draw log and case list sit beside the sample. `tests/test_eval_sample.py` exists. Per D-01/D-03 the old results are orientation only and no old-skill re-run was made, as specified. |
| 2 | Every evaluation run produces a mechanics report (team formed, messages between specialists, tool outputs usable, runtime, tokens) | VERIFIED | `ailsa run mechanics` is a registered subcommand backed by `src/ailsa/record/mechanics.py`, with tests in `tests/record/test_mechanics.py`. Gate JSONs for both spike series exist privately. SPIKE.md tables show specialists, spawn events, direct messages, total messages, runtime and token counts per run. The orchestrator re-ran the 13-criterion gate after the review fixes and all six runs still passed. |
| 3 | Parity check compares Mac and compute host (reference DB schema, fragment DB, LSD version, Claude Code version) and fails loudly on any difference | VERIFIED | `ailsa parity check` exists (`src/ailsa/cli/parity.py`, `src/ailsa/record/parity.py`, `fingerprint.py`, `remote.py`). Exit code comes from `core.result_exit_code(diffs, probe_error)`. A failed probe exits 2 and is never read as "equal". Output lists FAIL, WAIVED and WARN. The waiver mechanism is explicit: the spike preflight recorded 11 FAIL fields as waived host differences and handed the alignment decision to Phase 108. Tests are in `tests/record/test_parity.py`. |
| 4 | Spike on 2-3 small datasets decides the unattended team route; mechanics report shows real messages between specialists | VERIFIED | `107-SPIKE.md` records both routes on three datasets each. Route b (driven interactive session) passed 3/3 with 3-6 direct specialist messages per run, no nudge, no resume, no human message. Route a (headless named helpers) passed 3/3 with 2-4 direct messages. The decision rule (D-07) was applied and route b chosen as the tie-break. The one route-a restart is documented with its cause (fix `ffe1c98`) and the discarded run is kept. The private gate reports `spike-team-gate.json` and `spike-named-r2-gate.json` exist. The decision was made and was not left to D-08. |

**Score:** 4/4

## Required artifacts and wiring

| Artifact | Status | Details |
|---|---|---|
| `src/ailsa/record/{mechanics,parity,fingerprint,remote,launcher}.py` | VERIFIED | Present and substantive. Wired into the CLI (`ailsa run mechanics`, `ailsa parity check`, both visible in `--help`). |
| `scripts/` team driver and watchdog with `--route team` / `named-helpers` | VERIFIED | `tests/test_team_driver.py` and `tests/test_benchmark_scripts.py` exist. SPIKE.md names the runner and driver. |
| Private sample and spike sets | VERIFIED | Present, aggregate properties as above. |
| `107-SPIKE.md` | VERIFIED | Route decision, rule, data tables and restart justification are all present. It contains labels only and no dataset identities. |

## Requirements coverage

| Requirement | Status | Evidence |
|---|---|---|
| EVAL-01 | SATISFIED | Truth 1 |
| EVAL-02 | SATISFIED | Truth 2 |
| EVAL-03 | SATISFIED | Truth 3 |
| TEAM-01 | SATISFIED | Truth 4 |

All four IDs appear in REQUIREMENTS.md and map to Phase 107 in the traceability table. No orphaned requirement IDs. The REQUIREMENTS.md checkboxes are still unticked and the orchestrator should tick them at phase close.

## Post-review state

Code review (3 critical, 19 warnings) was fixed in commits 96e6a4f..8e3a768. The orchestrator's re-validation on Sheldon: pytest 2652 passed, 44 skipped, 0 failed. mypy and ruff are equal to baseline. The stricter gate still passes all six spike runs. I did not re-run the suite on this machine because of the one-minute rule.

## Anti-patterns, deferred items and warnings

- Deferred, not a gap: WR-01..WR-06 (team-driver state-reading robustness) are tracked in the Phase 109 todo. The spike validated the driver as it stands.
- WARNING (owner decision, outside the phase goal): WR-22. `scripts/uat_watchdog.py` carries the relay endpoint and the private host layout in a public repository. This needs a decision on repository history and where host configuration should live.
- WARNING (carry-forward to Phase 108): the 11 waived parity FAIL fields (library and Python versions, LSD 3.4.9 locally against 3.5.3 on the host, fragment DB presence and row counts). Whether to align the hosts is open. This does not defeat EVAL-03, because the check fails loudly and the waivers are explicit.
- Route a passes only under the corrected gate (fix `ffe1c98`). This is documented in the spike and is not a gap.
- I did not check for TBD/FIXME/XXX debt markers exhaustively across every changed file. The review pass covered the files.

## Human verification

None required for the goal. The evidence is machine-checkable gate output.

## Gaps summary

No blocking gaps. All four success criteria are backed by code and by private data that exist as claimed. The locked decisions D-01, D-04 and D-07/D-08 are visibly honored in SPIKE.md.

_Verified: 2026-11-29_
_Verifier: Claude (gsd-verifier)_
