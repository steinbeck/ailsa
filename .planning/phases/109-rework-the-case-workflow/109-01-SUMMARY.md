---
phase: 109-rework-the-case-workflow
plan: 01
subsystem: record
tags: [gates, run-record, coordinator, dispatcher]
requires: []
provides:
  - "ailsa.record.gates: frontier switch, caller role, approval/identity/coverage lookups, decision writers, dispatcher gate"
  - "gate 3 (coordinator does not compute) and refusal of alternate solver entries at the CLI dispatcher"
  - "progress-log lines for gate.result and validation.result"
affects: [109-08, 109-09, 109-11]
tech-stack:
  added: []
  patterns: ["fail-open readers with one gate_error warning", "refusal = gate.result event + exit code 3"]
key-files:
  created:
    - src/ailsa/record/gates.py
    - tests/record/test_gates.py
    - tests/record/test_gate_coordinator.py
  modified:
    - src/ailsa/record/toolrec.py
    - src/ailsa/record/render.py
key-decisions:
  - "Refusals live in the ailsa CLI (dispatcher inside the recorded try), so tool.invoked carries exit code 3; no Claude Code deny hook"
  - "dispatcher_gate does a strict log read before the coordinator check so a broken log fails open"
requirements-completed: []
duration: 25min
completed: 2026-12-07
---

# Phase 109 Plan 01: Gate core and coordinator gate Summary

Gate core module `ailsa.record.gates` plus gate 3 at the single dispatcher: in frontier runs the coordinator is refused for peak picking, solver runs and ranking (exit 3, recorded), `pylsd run` and `case solve` are refused for everyone, everything else fails open.

## Tasks

| Task | Commit | Result |
|------|--------|--------|
| 1 tests (red) | 22fc2fbf | 19 tests of readers, writers, fail-open |
| 1 impl | 32e8c005 | gates.py with the full contract |
| 2 tests (red) | 7b3aaf27 | CLI-level tests with stand-in commands, render lines |
| 2 impl | 14c21f1c | `dispatcher_gate` call in `invoke_recorded`, two render templates |

## Verification

- tests/record/test_gates.py, test_gate_coordinator.py, test_tool_recording.py, test_render.py: 76 passed
- project quick command: 502 passed, 1 skipped
- ruff clean on all touched files

## Deviations from Plan

None in behaviour. Notes:
- `mypy src/ailsa/record/gates.py` cannot run on vitus: the installed rdkit stubs have a syntax error (`rdchem.pyi:347`), unrelated to this change. Type hints are written for strict mode but unchecked.
- `refuse` for `case solve` in a coordinator call reports the solver-input gate (alternate entry) rather than the coordinator gate; both exit 3.
- `warn` and `record_decision` swallow write errors with the `record write failed` stderr line, as specified.

## Known Stubs

None.

## Threat Flags

None. All five threats of the plan's register are handled or accepted as planned.

## Self-Check: PASSED

Files gates.py, test_gates.py, test_gate_coordinator.py exist; commits 22fc2fbf, 32e8c005, 7b3aaf27, 14c21f1c exist.
