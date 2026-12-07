---
phase: 109-rework-the-case-workflow
plan: 03
subsystem: infra
tags: [shiftpred, torch, readiness, parity, accurate-tier]
requires: []
provides:
  - "ailsa check --require-accurate (shiftpred-accurate becomes a required item)"
  - "parity fields prediction.accurate_loads, prediction.torch_version, host.torch_build"
  - "torch 2.15.0 on vitus and Sheldon environments"
affects: [109 skill rewrite, 109 test round, 110 evaluation]
tech-stack:
  added: [torch 2.15.0]
  patterns: ["public-version comparison with raw build label as info"]
key-files:
  modified:
    - src/ailsa/readiness.py
    - src/ailsa/cli/check.py
    - src/ailsa/record/parity.py
    - tests/test_cli_check.py
    - tests/record/test_parity.py
    - docs/BENCHMARK.md
key-decisions:
  - "Parity compares the public torch version; the +cpu label is info under host.torch_build"
  - "A host whose accurate tier cannot predict CCO yields a parity probe error (exit 2)"
requirements-completed: [FLOW-02]
duration: 25min
completed: 2026-12-07
---

# Phase 109 Plan 03: Accurate tier as a checked prerequisite Summary

`ailsa check --require-accurate` and the parity fingerprint now verify that the shiftpred accurate tier loads and predicts, and torch 2.15.0 is installed on both hosts with no other library changed.

## Tasks

| Task | Commit |
|------|--------|
| 1 (RED) tests for required check and parity fields | 8a75a443 |
| 1 (GREEN) `--require-accurate`, parity fields | 54f02f05 |
| 2 torch install, cross-host agreement, BENCHMARK.md | e69d0ddb |

## Results

- Plain `ailsa check` keeps the warning (exit 0); `--require-accurate` gives a required fail with a fix line when torch is missing or the tier raises, and a required ok when it predicts. CLI default backend untouched.
- Parity: `accurate_loads` raises on failure so the soft probe records an error (exit 2, never equal); `libraries.torch` is the public version, raw string under `host.torch_build` (info).
- vitus: wheel from uv.lock, sha256 matched the lock (first 12: `593e5fd0c204`); freeze diff additions only (torch, filelock, fsspec, jinja2, markupsafe, mpmath, networkx, setuptools, sympy). Sheldon: CPU index, dry run first, `2.15.0+cpu`, same set of additions; zero removed/changed lines. Key-library diff: none on either host.
- Cross-host agreement (ethanol, toluene, menthol-like alcohol, accurate tier): max absolute per-carbon shift difference 3.1e-5 ppm (sigma difference at most 1.5e-6). Below the 1e-3 expectation.
- Freezes and outputs are in the private env folders (vitus: `~/Dropbox/develop/data/nmrdata/phase109-testset/env/`; Sheldon: `/mnt/raid_drive/chris/ailsa-109/env/`).

## Deviations from Plan

- The `ailsa check --require-accurate` run on the hosts was not done, as planned (flag reaches Sheldon with a later bundle).
- The vitus freeze records torch as a file URL in a scratch folder (wheel installed from the verified local file); the installed version is the pinned 2.15.0.
- mypy not run (cannot run on vitus). Only the two named test files plus ruff were run.
- The prior test asserting torch is None in the pinned environment was replaced (torch is now installed).

## Known Stubs

None.

## Self-Check: PASSED
