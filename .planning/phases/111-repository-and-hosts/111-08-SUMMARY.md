---
phase: 111-repository-and-hosts
plan: 08
subsystem: release
tags: [release, pypi, artefacts, scan]
requires: [111-07]
provides:
  - release SHA and the two release artefacts, inspected, scanned and install-checked
  - offline-equivalent PyPI checks (D-17)
affects: [111-09, 111-10]
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-08-SUMMARY.md
  modified: []
decisions:
  - "twine check run with a current twine (7.0.0 via uvx): the installed 6.2.0 cannot read Metadata-Version 2.5 written by hatchling"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 08: Release artefacts and offline checks

## Task 1: release commit, build, inspection, scan

- Release SHA `9cb97d390266a43bca7d5fba0a88e2fc71662a5e` (HEAD at build time; clean tracked tree). Built from a
  `git archive` export with `uv build` (about 1 s) into a private release folder.
- `ailsa-0.1.0-py3-none-any.whl`: 822 397 bytes, sha256 `24382b722bdd993feee11f3b76d5b0fe0ff1e7070eb328587aeea4fe82b9208c`.
- `ailsa-0.1.0.tar.gz`: 695 777 bytes, sha256 `0fde14225b492a81ebfb099b29cc3dd3c41f4933399481890ad448de224b24e9`.
- Contents: wheel top level only `ailsa/` and `ailsa-0.1.0.dist-info/` (233 entries); sdist only `src/`,
  `README.md`, `LICENSE`, `pyproject.toml`, `PKG-INFO` and the repository's `.gitignore` (hatch default; it lists only
  file patterns already public). No `.planning`, no tests, no database, no credential file.
- Metadata: `Name: ailsa`, `Version: 0.1.0`, `Requires-Python: >=3.10`, `Requires-Dist: shiftpred==1.2.0`,
  `License-Expression: MIT`, five `Project-URL` lines on `github.com/steinbeck/ailsa`; console scripts exactly
  `ailsa` and `ailsa-hook`. `Metadata-Version: 2.5`.
- `twine check --strict` (twine 7.0.0): PASSED for both. The installed twine 6.2.0 rejects metadata 2.5 as unknown,
  hence the current twine (deviation, tool only).
- Text scan of both unpacked artefacts: evaluation-sample names 0; answer-key identities 0 (the only hits are the
  generic placeholder word "sample" and a substring inside a solvent name, both reviewed); one `CASE` number in a
  code comment of the 2D peak picker (no compound, already public for months); vendor/relay pattern only in the
  wheel's RECORD hashes; the old name only in the retained silent legacy fallbacks (old DB file names, `LUCY_*`
  variables, `~/.lucy`, cleanup of old skill links) and 0 in README, PKG-INFO, pyproject.toml and the skill texts.

## Task 2: README links, anchors, rendering; PyPI precondition

- 33 README and project URLs: all 2xx, except two explained cases: the DOI of the LSD paper answers 403 to
  automated clients at the publisher (the DOI is registered, handle API responseCode 1), and the CHANGELOG URL on
  `master` exists only after the push.
- In-page anchors: 11 of 11 found; the rendered README has 25 heading ids and no relative link.
- `readme_renderer` (the renderer PyPI uses): exit 0.
- Precondition (D-16): shiftpred 1.2.0 on PyPI (HTTP 200; published by the shiftprediction lane with the owner's
  yes); `ailsa` on PyPI has only 0.0.1, so 0.1.0 is free; `~/.pypirc` has one `[pypi]` section.

## Task 3: clean install on the compute host (no TestPyPI, D-17)

The wheel installed into a fresh Python 3.12 venv with every dependency from PyPI, shiftpred 1.2.0 included.
`ailsa --version` 0.1.0, no `lucy`, the packaged skill files are present. `ailsa check` first failed on the HOSE
code generator, which is not on PyPI; after the step the README documents for 13C prediction (install it from git
with `--no-deps`) it passed, with only the optional NMRPipe and torch items as warnings.

**Known gap:** the live PyPI page (its rendering and the heading ids the in-page anchors need) and whether PyPI
accepts `Metadata-Version: 2.5` are only seen at the real upload; there is no TestPyPI check (D-17). The wheel goes
up first, so a rejection stops before the sdist.

**For the owner question (plan 09):** Both files are built from exactly the commit the tags will mark, pass the
strict format check, contain only the package and no private data, and every README link works. On Sheldon the
wheel installed into an empty environment with all dependencies from PyPI, shiftpred included, and runs after the
one extra step the README already names for 13C prediction.

**Side finding (follow-up, not in the PyPI artefacts):** `docs/INSTALLATION.md` says the HOSE code generator
"installs automatically" on Python 3.10/3.11; it is not on PyPI, so that sentence is wrong for PyPI installs.

## Self-Check: PASSED
