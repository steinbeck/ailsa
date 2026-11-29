---
phase: 108-foundation
plan: 04
subsystem: sanitise
tags: [sanitise, blindness, cli, stdlib]
requires: []
provides:
  - "ailsa sanitise run|check: copy-and-redact plus a mechanical final check (exit 0 clean / 1 a name remains / 2 usage error or unreadable)"
  - "ailsa.sanitise (stdlib only): load_tokens, TokenMatcher, scan_tree, sanitise_copy"
affects: [108-07 skill text rewrite (/ailsa:sanitise)]
tech-stack:
  added: []
  patterns: ["findings carry masked paths and token numbers only", "failed read is exit 2, never clean"]
key-files:
  created:
    - src/ailsa/sanitise/__init__.py
    - src/ailsa/sanitise/tokens.py
    - src/ailsa/sanitise/scan.py
    - src/ailsa/sanitise/redact.py
    - src/ailsa/cli/sanitise.py
    - tests/test_sanitise.py
  modified:
    - src/ailsa/cli/main.py
    - src/ailsa/record/toolrec.py
    - tests/test_startup_cost.py
key-decisions:
  - "Archives detected by magic bytes (zip, tar, gzip, bzip2, xz), nested to depth 3, caps 10000 members / 8 GiB decompressed per top-level file; breach is an error"
  - "Text vs binary: UTF-16 BOM or no NUL in the first 64 KiB (and under 256 MiB); everything else is copied byte-identical and left to the final check"
  - "A tree with no regular file scanned gives exit 2"
requirements-completed: [FOUND-06]
duration: 40min
completed: 2026-11-29
---

# Phase 108 Plan 04: Sanitise script and final check Summary

`ailsa sanitise run SRC --names-file N --out DST` copies a dataset without touching the source (structure files and audit files left out, symlinks not copied, path components containing a name renamed X001..., text files redacted including `##$NAME=`/`##$NAME2=` values and `$$` path comments), then runs the same scan on the copy. `ailsa sanitise check PATH --names-file N` scans contents (UTF-8, Latin-1, UTF-16LE/BE), archive members and member names, every file/directory name including the root's, and symlink names and targets. Matching is case-insensitive and tolerant to space/underscore/hyphen/no separator; `--min-prefix N` also matches the first N characters.

Output never contains a name: findings print the path with the name as `[token K]`, kind, offset, token number, encoding. Error messages carry exception class names only. The names file is refused inside the dataset or its copy. `sanitise` is in `toolrec.EXCLUDED` and the lazy registry; `sanitise --help` imports no heavy modules.

## Commits
- 31d2e9a token matcher and tree scanner (30 tests)
- 0be37df copy-and-redact, CLI, registry, toolrec exclusion (10 more tests)

## Deviations from Plan
None in scope. One test flake fixed during the work: a binary fixture with random bytes sometimes has no NUL byte and is then (correctly, by the rule above) treated as text; the test now uses fixed NUL-bearing padding.

## Notes
- A binary file without any NUL in its first 64 KiB is treated as text and redacted as Latin-1 (lossless round trip); UTF-16 without BOM is copied unchanged and caught by the final check if it holds a name.
- Tests ran locally (touched files only, 81 passed plus ruff clean); no full-suite or mypy run here.

## Self-Check: PASSED
