---
phase: 111-repository-and-hosts
plan: 07
subsystem: release-docs
tags: [deck, changelog, release-notes]
requires: ["111-05", "111-06"]
provides: [current deck, CHANGELOG.md 0.1.0, release page text]
affects: [111-08, 111-09]
key-files:
  created: [CHANGELOG.md, .planning/phases/111-repository-and-hosts/111-RELEASE-NOTES.md]
  modified: [docs/infographics/build.py, docs/infographics/deck.html, docs/infographics/ailsa-infographics.pdf, docs/infographics/README.md, CLAUDE.md]
requirements: [REPO-04]
completed: 2026-12-15
---

# Phase 111 Plan 07: Deck, changelog and release notes Summary

Deck rebuilt with the corrected benchmark figures; first root changelog (0.1.0, milestone v11.0, neutral wording) and release-page text written; CLAUDE.md build and changelog paths corrected.

## Commits
- 8bf17e31: deck figures, rebuilt deck.html and PDF
- second commit (see git log, subject "changelog and release notes for AILSA 0.1.0"): CHANGELOG.md, release notes, CLAUDE.md

## Deck changes (all from docs/BENCHMARK.md)
Slide 6: 71.1 %, 182 / 256, 193 / 256 (75.4 %), 21-25 row 53 / 70 76 %, pair line 69 / 101 vs 39 / 101, won 33, lost 3, p = 2.3 · 10⁻⁷. Slide 8: tests 3599 (passed count of the compute-host gate, plan 05), 71.1 % with 182 / 256, unique formulas 100 K, command groups 24. Deck README: 71.1 %. Stale-value grep gives 0.

## Checks
- `grep -ci lucy` on CHANGELOG.md and release notes: 0 and 0.
- `coconut_credit.py check --group docs`: OK.
- Leak check (`--file`, base HEAD) on both files: all counts 0 (sample names, CASE numbers, vendor/relay hits, file names).
- CLAUDE.md: `hatch build` replaced by `uv build`; skill changelog path named; root CHANGELOG.md rule added.

## Deviations
- Command groups: `ailsa --help` printed two lists (a custom one with 23 entries and the Click list with 24, including `pylsd`). I used 24, the Click-registered count; the old value was 16.
- Commit trailer uses "Claude Sonnet 5.5" per the session's attribution reminder instead of the plan's Opus line.
- The PDF export printed a harmless Chrome "Invalid mailbox" GPU message; PDF written (672703 bytes). Two pre-existing headless Chrome processes (PIDs 19688, 19692, older than this run) were present before and not started by this plan; left alone.
- Changelog date is 2026-12-15 (the day of the commit); plan 09 may need to adjust it if the release slips.

## Self-Check: PASSED
