---
phase: 108-foundation
plan: 07
subsystem: skill-text
tags: [skill, check, fragment-search, lsd-validate, sanitise, FOUND-03, FOUND-04, FOUND-05, FOUND-06]
requires: ["108-02", "108-03", "108-04", "108-06"]
provides:
  - "status and coordinator prerequisite step gate on ailsa check --format json"
  - "every fragment search call in the frontier and lean skills passes --formula"
  - "devil's advocate runs ailsa lsd validate; validation references name check ids instead of shell snippets"
  - "sanitise command drives ailsa sanitise run/check with a names file outside the dataset"
affects: [108-11 final gate, 109 flow alignment]
tech-stack:
  added: []
  patterns: ["skill text calls CLI for mechanical checks, agent keeps judgement checks"]
key-files:
  modified:
    - src/ailsa/skills/ailsa/commands/status.md
    - src/ailsa/skills/ailsa/commands/case.md
    - src/ailsa/skills/ailsa/commands/sanitise.md
    - src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md
    - src/ailsa/skills/ailsa/agents/ailsa-lsd-engineer.md
    - src/ailsa/skills/ailsa/references/validation-checks.md
    - src/ailsa/skills/ailsa/references/inventory-validation.md
    - src/ailsa/skills/ailsa/references/lsd-search.md
    - src/ailsa/skills/ailsa/references/constraint-inventory.md
    - src/ailsa/skills/ailsa/INDEX.md
    - src/ailsa/skills/ailsa/CHANGELOG.md
    - src/ailsa/skills/ailsa-lite/references/lsd-input.md
    - src/ailsa/skills/ailsa-lite/SKILL.md
    - src/ailsa/skills/ailsa-lite/CHANGELOG.md
    - tests/skill_files.sha256
    - tests/test_cli_skill.py
key-decisions:
  - "Devil's advocate workflow renumbered (steps 1-9 pre-solver, step 10 G-IDENT) after the mechanical steps collapsed into one command call"
  - "Frontier skill 0.2.1, lean skill 0.3.1; tooling only, no chemistry rule changed"
requirements-completed: [FOUND-03, FOUND-04, FOUND-05, FOUND-06]
duration: 30min
completed: 2026-11-29
---

# Phase 108 Plan 07: Skill text uses the new commands Summary

Skill text now gates on `ailsa check`, passes `--formula` to every fragment search, has the devil's advocate call `ailsa lsd validate`, and sanitises through `ailsa sanitise run`/`check`.

## Tasks and commits

| Task | Commit | Content |
|------|--------|---------|
| 1 | 9ee7560 | status and coordinator use `ailsa check`; `--formula` on all fragment searches; `heavy_atoms` replaces `atom_count`; status todo closed (moved to completed with Resolution) |
| 2 | 64975d6 | DA workflow calls `ailsa lsd validate`, keeps judgement checks; validation-checks.md and inventory-validation.md name check ids, no shell snippets of mechanical checks remain |
| 3 | ec26e8a | sanitise.md rewritten around the CLI (names file outside dataset, final `ailsa sanitise check` exit 0 is the only proof); versions and changelogs; version test updated |

The manifest `tests/skill_files.sha256` was regenerated in each commit; all skill tests passed at each.

## Deviations from Plan

None - plan executed as written. The DA step list was renumbered to keep the workflow consistent (an editorial consequence of the plan, not a new rule).

## Verification

- skill tests (manifest, frontier lint, lean lint, record, cli_skill): 402 passed.
- no `fragment search --shifts` without `--formula`; no `grep -c|grep -E|awk|md5sum|md5 -q|python3 -c` in the DA file or the two validation references.
- case.md 494 lines, sanitise.md 250 lines.
- Maintainer install relinked (`ailsa skill install ailsa --target claude --link`); `ailsa check --format json` reports `skill-installed` ok.

## Issues Encountered

`ailsa check` on vitus exits 1 because `detection-hhb-data` fails (pre-existing environment state, outside this plan's scope; `nmrpipe` warns as expected). Not touched.

## Known Stubs

None.

## Self-Check: PASSED

Commits 9ee7560, 64975d6, ec26e8a exist; todo present under `.planning/todos/completed/`.
