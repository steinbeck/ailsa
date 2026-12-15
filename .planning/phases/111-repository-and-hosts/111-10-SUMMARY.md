---
phase: 111-repository-and-hosts
plan: 10
subsystem: release
tags: [pypi, upload, owner-decision]
requires: [111-09]
provides:
  - ailsa 0.1.0 on PyPI (wheel and sdist), verified by checksum and a clean install
affects: [111-11]
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-10-SUMMARY.md
  modified: []
decisions:
  - "Uploaded with twine 7.0.0: the installed 6.2.0 cannot handle Metadata-Version 2.5"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 10: PyPI upload

## Task 1: precondition gate

- Owner: publish yes (executed in plan 09), PyPI upload yes.
- shiftpred 1.2.0 on PyPI: HTTP 200 (published by the shiftprediction lane after this lane's request, D-16).
- `ailsa` on PyPI before the upload: only `0.0.1`.
- Both artefacts' sha256 equal the plan-08 record; `v0.1.0^{commit}` equals the release SHA `9cb97d39`; the
  CHANGELOG URL answers 200.
- PyPI-only install of this exact wheel: done in plan 08 (fresh venv, index pypi.org only, fresh cache;
  shiftpred from the index); success, `ailsa` 0.1.0.
- `~/.pypirc`: one `[pypi]` section (never printed).

## Task 2: confirmation

Not needed: the recorded yes was unconditional and the situation had not changed.

## Task 3: upload and verification

- Wheel first, then sdist, with explicit file names and the stored credential (twine 7.0.0). PyPI accepted
  `Metadata-Version: 2.5`. The credential's project scope could only be proven at upload; it worked on the first
  file, so no sdist could follow a failed wheel.
- PyPI JSON: `info.version` 0.1.0; release 0.1.0 has exactly two files, sha256
  `24382b72…b9208c` (wheel) and `0fde1422…24b24e9` (sdist), equal to the plan-08 record.
- https://pypi.org/project/ailsa/0.1.0/ answers 200. Whether the README's in-page anchors work on the live page
  could not be checked automatically (PyPI answers scripted requests with a bot-protection page); the same renderer
  keeps all 25 heading ids locally. To be glanced at in a browser.
- Clean install from PyPI on the compute host (fresh venv, `--no-cache`, index pypi.org only):
  `pip install ailsa==0.1.0` gives `ailsa` 0.1.0, no `lucy` command, shiftpred 1.2.0 from PyPI.
- PKG-01 is satisfied (`pip install ailsa` gives the real package, pyproject names the project `ailsa`); the
  orchestrator ticks it.

## Self-Check: PASSED
