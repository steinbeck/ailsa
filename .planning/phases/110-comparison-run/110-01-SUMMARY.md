---
phase: 110-comparison-run
plan: 01
subsystem: measurement
tags: [benchmark, pre-registration, statistics]
requires: []
provides:
  - reworded Phase 110 goal and criteria (bar: at least 20 rank-1 hits in 50 runs)
  - 110-COMPARISON.md with conditions and decision rules fixed before any run
  - private working folder with seeded pass orders, labels, leak check, infrastructure classifier, statistics script
affects: [110-02, 110-03, 110-04, 110-05, 110-06]
key-files:
  created:
    - .planning/phases/110-comparison-run/110-COMPARISON.md
  modified:
    - .planning/ROADMAP.md
    - .planning/REQUIREMENTS.md
decisions:
  - "Bar, infrastructure re-run rule, loss definition and no-tuning boundary committed before the first run (90e218c6)"
metrics:
  tasks: 3
  completed: 2026-12-10
---

# Phase 110 Plan 01: Bar wording, pre-registered rules, private tooling

The phase is now worded to the owner's "not worse" bar (at least 20 rank-1 hits in 50 runs against 12 of 25 before), the decision rules are committed before any run, and the private tools that apply them exist and pass their self-tests.

## Tasks

| Task | Result | Commit |
|---|---|---|
| 1 Private folder, seeded orders and labels, leak check | folder with ten subfolders; two pass orders and the label map are permutations of the 25 sample datasets; three seeds recorded privately (not copied here); `orders: 25 25 labels: 25 permutations: ok` | private, untracked |
| 2 Classifier and statistics script | both print `selftest ok`; standard library only; no case name on stdout | private, untracked |
| 3 ROADMAP, MEAS-02, 110-COMPARISON.md | goal, criteria, phase-list line and open decision 2 reworded; MEAS-02 carries the "Not chosen in Phase 110" note, both boxes unticked; report skeleton with conditions and rules | 90e218c6 |

Leak check before the commit: `sample_names=0 added_case_numbers=0 phase_dir_case_numbers=0 vendor_relay_hits=0`.

## Deviations from Plan

None. The plan executed as written. Git was run without the developer-directory override and worked.

## Known Stubs

None.

## Self-Check: PASSED

- 110-COMPARISON.md, 110-01-SUMMARY.md exist; commit 90e218c6 exists
- private folder scripts exist, self-tests pass, leak check prints all-zero counts
