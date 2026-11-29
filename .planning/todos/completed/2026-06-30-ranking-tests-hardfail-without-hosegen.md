---
created: 2026-06-30
title: hosegen-dependent ranking tests hard-fail instead of skipif(not HOSEGEN_AVAILABLE)
area: tests
files:
  - tests/test_ranking.py
---

## Problem

The hosegen-dependent tests in `tests/test_ranking.py` (TestRankCLIBackendWiring,
TestRankPredictParity, TestRankMAEAgreement, TestRankOrderingNonCircular,
TestRankRealDBOrderingFix, TestResolveC13Predictor.test_resolve_propagates_max_radius)
**hard-fail** when `hose-code-generator` is not installed — the CLI returns
`hosegen package not installed` (exit 1) and the assertions fail.

Surfaced during PR #1 review (2026-06-30): a fresh `uv sync` env (no hosegen — it is a
separate `--no-deps` install) produced 44 spurious failures that were purely the missing
hosegen, not a real regression. This is a confounder for CI / any clean env.

DB-dependent tests already use `skipif(... find_*_database() is None)`; the
hosegen-dependent ones should similarly `@pytest.mark.skipif(not HOSEGEN_AVAILABLE, ...)`
(import `HOSEGEN_AVAILABLE` from `lucy_ng.prediction`). Low priority, test-hygiene only —
no production code involved.

## Acceptance
- A clean env without hosegen runs `pytest tests/test_ranking.py` with the hosegen-dependent
  tests SKIPPED (not failed); they still run + pass when hosegen is present.

## Resolution

Closed by Plan 108-05 (2026-11-29). `tests/conftest.py` defines `requires_hosegen`
(skipif on `ailsa.prediction.hose.HOSEGEN_AVAILABLE`; the todo's `lucy_ng.prediction` is now
`ailsa.prediction.hose`). Applied to exactly the 42 tests that failed with hosegen blocked in
`tests/test_ranking.py`, `tests/test_prediction.py`, `tests/test_ranking_assigned.py`. Blocked
run: 73 passed, 42 skipped, 0 failed. With hosegen: 115 passed, 0 skipped.
