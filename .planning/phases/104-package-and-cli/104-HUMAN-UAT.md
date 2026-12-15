---
status: complete
phase: 104-package-and-cli
source: [104-VERIFICATION.md]
started: 2026-10-03T13:35:41Z
updated: 2026-12-15T15:50:00Z
---

## Current Test

[none — the deferred PyPI upload was done in Phase 111 on 2026-12-15]

## Tests

### 1. ailsa published on PyPI after the README rewrite (PKG-01, PyPI half)
expected: After Phase 111 (repository and hosts phase; README rewritten in 105), rebuild (`rm -rf dist && uv build`), re-present the manifest for approval, upload with explicit filenames, then in a fresh venv `pip install ailsa==<version>` gives a working `ailsa`, `lucy` warns once on stderr, `import ailsa` reports the version and `import lucy_ng` fails (104-06-PLAN.md Task 3, "upload" branch).
result: pass (2026-12-15, Phase 111). ailsa 0.1.0 is on PyPI (owner's go-ahead 2026-12-15); the PyPI JSON lists releases 0.0.1 and 0.1.0, and the wheel and sdist match the local build byte for byte. A clean install from PyPI on the compute host gives ailsa 0.1.0 and no lucy package. The `lucy` alias and its stderr warning were removed before 0.1.0, so that part of the expectation no longer applies. Evidence: 111-VERIFICATION.md (PKG-01, PyPI half); upload log in the private `checks/upload.txt`. Earlier status: deferred by user decision 2026-10-03, moved to after the repository phase on 2026-10-06.

## Summary

total: 1
passed: 1
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps
