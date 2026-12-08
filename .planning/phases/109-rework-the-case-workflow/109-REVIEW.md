---
phase: 109-rework-the-case-workflow
reviewed: 2026-12-08T00:00:00Z
depth: standard
files_reviewed: 40
files_reviewed_list:
  - scripts/skill_rule_inventory.py
  - scripts/uat_watchdog.py
  - src/ailsa/cli/check.py
  - src/ailsa/cli/lsd.py
  - src/ailsa/cli/run.py
  - src/ailsa/data/schemas/run_ranking.json
  - src/ailsa/database/manager.py
  - src/ailsa/ranking/margin.py
  - src/ailsa/readiness.py
  - src/ailsa/record/finalize.py
  - src/ailsa/record/gates.py
  - src/ailsa/record/mechanics.py
  - src/ailsa/record/models.py
  - src/ailsa/record/parity.py
  - src/ailsa/record/rankrec.py
  - src/ailsa/record/render.py
  - src/ailsa/record/toolrec.py
  - tests/case-benchmark/blind_case_team.sh
  - tests/case-benchmark/draw_test_set.py
  - tests/case-benchmark/team_driver.py
  - tests/record/test_finalize_gates.py
  - tests/record/test_gate_coordinator.py
  - tests/record/test_gates.py
  - tests/record/test_mechanics.py
  - tests/record/test_parity.py
  - tests/record/test_ranking_artefact.py
  - tests/record/test_run_commands.py
  - tests/record/test_run_gate_cmd.py
  - tests/test_benchmark_scripts.py
  - tests/test_cli_check.py
  - tests/test_cli_skill.py
  - tests/test_draw_test_set.py
  - tests/test_lsd_run_gate.py
  - tests/test_lsd_validate.py
  - tests/test_ranking_margin.py
  - tests/test_skill_flow.py
  - tests/test_skill_frontier_record.py
  - tests/test_skill_rule_inventory.py
  - tests/test_team_driver.py
  - tests/test_uat_watchdog_stale_gate.py
findings:
  critical: 2
  warning: 4
  info: 2
  total: 8
status: issues_found
---

# Phase 109: Code Review Report

**Reviewed:** 2026-12-08
**Depth:** standard
**Files Reviewed:** 40

## Summary

The gate decision code in `gates.py`, `finalize.py`, `lsd.py` and `run.py` was traced end to end, and the diffs of the other source files were read. The fail-open structure is sound, but two defects in how the gates read their own decision log weaken or stall the gates. Both come from the same cause: `gate.result` events of different kinds (`approved`, `passed`, `refused`, `ok`) share one stream, and the readers do not filter by kind. No test covers either case. The tests use hand-written verdicts such as `"ok"`, and the only "refused" case is the one in `test_withdraw_unaffected`.

## Critical Issues

### CR-01: A refused identity attempt counts as an identity review and lets `finalize` through

**File:** `src/ailsa/record/gates.py:202-211` (consumer `src/ailsa/record/finalize.py:332-350`)
**Issue:** `identity_verdict_for` returns the latest `gate=identity` event for the structure, whatever its verdict. `gate identity` records every refusal through `refuse()` -> `record_refusal()` as a `gate.result` with `gate=identity`, `verdict="refused"` and `smiles=<canonical>` (`run.py` builds `extra` with `smiles`). The sequence below passes gate 2 without any identity review:
1. The coordinator runs `ailsa run gate identity --verdict passed` and is refused, because the caller is not the devil's advocate. A `refused` event with this SMILES is recorded.
2. In `_final_checks`, `verdict` is that `refused` event. It is not `None` and not `"unavailable"`, so `missing` stays `None`.
3. Finalize proceeds, and a `final-checks passed` decision is recorded with `identity="refused"`.

The "identity review exists" gate is therefore satisfied by the very act it forbids. `actor_role` is computed but never used by `_final_checks`.

The same defect hits coverage. `latest_coverage` returns the latest `gate=coverage` event, so a stray refused attempt after a recorded `pass` flips the latest verdict to `refused`, and finalize is blocked. This is the stall direction. The coordinator can re-record `pass` to clear it.

**Fix:** Count only decisions of the recording kinds, and ignore `refused` events.
```python
_DECISIONS = {GATE_IDENTITY: {"passed", "flagged", "unavailable"},
              GATE_COVERAGE: {"pass", "fail"}}

def _gate_events(events, gate, verdicts=None):
    return [(ev, p) for ev in events
            if ev.get("type") == "gate.result" and (p := _payload(ev)).get("gate") == gate
            and (verdicts is None or p.get("verdict") in verdicts)]
```
Use it in `identity_verdict_for` and `latest_coverage`. Also require `actor_role == DA_ROLE` for `passed` and `flagged`, or `coordinator` for `unavailable`, when the actor is attributed. Add a test: a refused identity attempt followed by finalize must be refused.

### CR-02: Re-running the solver on an unchanged approved file is refused (run stall)

**File:** `src/ailsa/record/gates.py:179-187`, written at `src/ailsa/cli/lsd.py:262-271`
**Issue:** After a successful gate-1 check, `_solver_gate_after` records `gate=solver-input, verdict="passed", lsd_sha256=<same hash>`. `approval_for` takes the latest event for this hash, whatever its verdict, and returns it only if it is `"approved"`. After the first run, the latest event for the hash is therefore `"passed"`, not `"approved"`, and `approval_for` returns `None`. A second `ailsa lsd run` on the same, unedited, approved file is then refused with "no approval ... for this file content".

Cases that hit this:
- A retry after a timeout with a larger `--timeout`. The default is 60 s and timeouts are routine in this workflow.
- A `diagnostic` or `control` run on the same file.
- A re-run after a transient solver failure.

The agents can only get out by sending the file to the devil's advocate again for an identical re-approval. That is a stall caused by the gate's own bookkeeping. A refused `lsd.py` hash-race event also revokes an approval of the pre-race hash.

**Fix:** Only revocation-type verdicts should override an approval. Ignore the gate's own `passed` events and its `refused` events.
```python
for _ev, p in _gate_events(events, GATE_SOLVER_INPUT):
    if p.get("lsd_sha256") == sha256 and p.get("verdict") in {"approved", "revoked"}:
        latest = p
```
Update `test_approval_other_verdict_wins`, which currently asserts the opposite for `refused`. Add a test: approve, run (`passed`), run again, and expect the second run to be allowed.

## Warnings

### WR-01: `unavailable_evidence` counts any devil's-advocate message as a reply, so "unavailable" can become unprovable

**File:** `src/ailsa/record/gates.py:231-232, 242-243`
**Issue:** Every `agent.message` whose sender is the devil's advocate is added to `replies`, including messages to the lsd-engineer or the nmr-chemist, which the direct review-loop traffic makes frequent. A single such message after the last G-IDENT request makes the function return `False, "...replied after the G-IDENT request"`, although the coordinator was never answered. If the devil's advocate then neither records a verdict nor answers the coordinator, the coordinator cannot record `unavailable`, finalize stays refused, and the run stalls with no sanctioned way out. In the opposite direction, `verdicts` counts a verdict for any candidate (`v > first`), so a verdict for another structure hides the "two replies without a verdict" case.
**Fix:** Count only DA messages addressed to the coordinator as replies (`_label(p.get("to"), table) == "coordinator"`). Filter `verdicts` by the SMILES being reviewed, or pass the SMILES into the function.

### WR-02: The hash-race check is incomplete; the solver reads the file after the check

**File:** `src/ailsa/cli/lsd.py:248-259` (use at 296-310)
**Issue:** `_solver_gate_after` compares the hash registered by `_begin_record` with the pre-check hash. The solver (`runner.run_file` or `_solve_on_host`) then reads the file again later. An edit after the second hash still reaches the solver unapproved. When `_begin_record` returns `None` (`registered is None`), the second check is skipped entirely. A `passed` decision is then recorded for content that was not verified.
**Fix:** Copy the verified bytes into a private temporary or run-owned file and hand that path to the solver. Alternatively, re-hash immediately before launch, and treat `record is None` in a gated run as fail-closed or warn.

### WR-03: `dispatcher_gate` takes the first two non-dash argv items as the command words

**File:** `src/ailsa/record/gates.py:296`
**Issue:** Any option value placed before the subcommand shifts the words. Example: `pick --opt value 1d` gives `("pick", "value")`, which misses the deny list. The gate is a process guard, but this makes it weaker than its documentation says.
**Fix:** Derive the words from click's resolved command path (`ctx.command_path` or `ctx.invoked_subcommand`). `toolrec._pending_argv` should already have the context.

### WR-04: `_launcher_alive` now needs the case directory as an exact argv element

**File:** `tests/case-benchmark/team_driver.py:432` with `_argv` at 209-213
**Issue:** The change from substring matching to `str(case_dir) in _argv(args)` fixes false positives. `ps -ww -o args=` joins the argv elements with plain spaces, though, so if the dataset path contains a space, `shlex.split` yields fragments and the check never matches. A path with a trailing slash, or a different spelling of the same directory, also breaks the match. The launcher then reads as dead. A live run is declared `launcher_ended` and its processes are swept, which gives a wrong result.
**Fix:** Reject case or results paths containing whitespace or a non-canonical form up front (`NAME_RE` covers only the case name), or compare `Path(arg).resolve()` per element.

## Info

### IN-01: `abort_overshoot` raises for a `resets_at` without an offset

**File:** `scripts/uat_watchdog.py:333`
**Issue:** `datetime.fromisoformat` returns a naive datetime for a string with no offset. The comparison with `datetime.now(timezone.utc)` then raises `TypeError` inside the watchdog main loop.
**Fix:** Normalise in `window()`: `if reset and reset.tzinfo is None: reset = reset.replace(tzinfo=timezone.utc)`.

### IN-02: `_rdkit_index` turns a stored index 0 into -1

**File:** `src/ailsa/database/manager.py:36-38`
**Issue:** COCONUT rows are 1-based, so a malformed row with `atom_index == 0` yields -1. The consumers differ: `stats_generator` swallows the resulting RDKit error, while `fragments/extractor.py` passes the index into `extract_fragments_for_compound` unchecked.
**Fix:** Return `None` when the result would be negative: `return atom_index - 1 if atom_index >= 1 else None`.

---

_Reviewed: 2026-12-08_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
