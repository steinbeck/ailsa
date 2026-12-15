---
phase: 111-repository-and-hosts
plan: 03
subsystem: packaging
tags: [pyproject, console-scripts, pypi-metadata]
requires: ["111-02"]
provides:
  - package installs only the commands `ailsa` and `ailsa-hook`
  - "[project.urls] with five entries"
affects: [pyproject.toml, src/ailsa/cli/main.py, src/ailsa/cli/__init__.py, tests/test_cli_entry_points.py]
key-files:
  modified: [pyproject.toml, src/ailsa/cli/main.py, src/ailsa/cli/__init__.py]
  created: [tests/test_cli_entry_points.py]
decisions:
  - "Legacy database fallbacks (old DB file name, old checkout directory name) left untouched"
metrics:
  completed: 2026-12-15
requirements: [PKG-01]
---

# Phase 111 Plan 03: lucy command removed, project URLs added

The package now declares exactly two console scripts (`ailsa`, `ailsa-hook`) and a `[project.urls]` table (Homepage, Repository, Issues, Documentation, Changelog, all under https://github.com/steinbeck/ailsa). `lucy_deprecated`, `LUCY_DEPRECATION_MESSAGE` and the unused `Sequence` import are gone.

## Commits
- `a6ac02c0` test: four failing tests (RED, all 4 failed for the expected reasons). The old test file was replaced wholesale, so git records delete plus add rather than a rename (content similarity too low).
- `426a094b` feat: pyproject.toml, cli/main.py, cli/__init__.py.

## Results
- Editable re-install (`uv pip install --no-deps -e`, same path) done. `~/.venvs/ailsa-pinned/bin/lucy` is **gone**; only `ailsa` and `ailsa-hook` remain. `ailsa --version` prints 0.1.0; the `.pth` still points at the repo `src`.
- Verify command: 412 passed. `uv.lock` unchanged. No ruff finding in `cli/main.py`, `cli/__init__.py` or the new test (other findings in `src/ailsa/cli` are pre-existing, out of scope).
- Legacy fallbacks untouched (no edit to `database/finder.py`).
- Trial build in the scratchpad (not kept): `ailsa-0.1.0-py3-none-any.whl` (822397 bytes), `ailsa-0.1.0.tar.gz` (695777 bytes). Wheel `entry_points.txt` lists exactly `ailsa` and `ailsa-hook`; METADATA has five `Project-URL` lines, `License-Expression: MIT`, plus the redundant MIT license classifier (kept, no problem found).

## Deviations / open item
**`twine check --strict` could not run.** twine 6.2.0 (with pkginfo 1.12.1.2) rejects the hatchling output with "'2.5' is not a valid metadata version". This is a tool-age limit, not a metadata defect. Upgrading twine/pkginfo needs a PyPI download, which the hard rules forbid, so I did not. Substitute checks: `packaging` 26.2 strict `Metadata.from_email(validate=True)` passes for both wheel and sdist (metadata 2.5, five URLs, markdown content type). The README render check (part of `twine check`) could not be run, because `readme_renderer[md]` is not installed. To do before release (plan 08): upgrade twine and pkginfo (or pin hatchling to a release that writes metadata 2.4) and re-run `twine check --strict`.

## Known stubs
None.

## Self-Check: PASSED
Both commits exist; `tests/test_cli_entry_points.py` present; old test file not restored untracked.
