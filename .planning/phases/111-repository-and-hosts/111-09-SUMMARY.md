---
phase: 111-repository-and-hosts
plan: 09
subsystem: release
tags: [push, tags, release, owner-decision, scan]
requires: [111-08]
provides:
  - independent push-range scan (private record)
  - owner decisions on publishing and on the PyPI upload
  - public push, annotated tags v11.0 and v0.1.0, GitHub release page
  - compute-host checkout on the public history
affects: [111-10, 111-11]
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-09-SUMMARY.md
  modified: []
decisions:
  - "Owner 2026-12-15: question 1 (push, tags, release page) yes; question 2 (PyPI upload of ailsa 0.1.0) yes"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 09: Push scan, owner decisions, publication

## Task 1: push-range scan (history-wide, re-derived from the definitions)

Range `origin/master..HEAD` before the push: 32 commits (first `74cf660b`, last `7813f59c`), 49 files, 4 286
insertions, 231 deletions; 4 328 added lines scanned.

- evaluation-sample names: 0
- answer-key identities: 0 real hits; the hits are the generic placeholder word "sample" and the case label of the
  group-meeting demo dataset (label only; no source record or formula remains anywhere in the range after the local
  history clean-up of the unpushed STATE.md commits, done earlier on 2026-12-15 with the owner's yes)
- dataset numbers: 2, both reviewed: one in the phase research text about the deck's example structures, one in
  the STATE.md handover naming the demo fallback; neither is an evaluation-sample member, neither reveals an identity
- vendor/relay pattern: 0
- old name in README.md, CHANGELOG.md, the release notes and pyproject.toml: 0
- credit check (`scripts/coconut_credit.py check --group docs`): exit 0
- release SHA `9cb97d39` is an ancestor of HEAD; `src/`, README.md, LICENSE and pyproject.toml unchanged since it
- untracked and never staged: `data/reference/superseded-109/`, `.planning/research/skill-rebuild/`

## Task 2: owner decisions

Asked in German with the content of the commits, the compute-host state (3 599 tests green, parity without
waivers, demo proof run correct at rank 1 in 20 minutes), the scan result, what becomes public, and for PyPI the
checks of plan 08 and the known gap (live page and metadata-format acceptance only visible at upload).
Answers 2026-12-15: **publish: yes**; **PyPI upload: yes**.

## Task 3: publication

- `git push origin master`: `391a2825..7813f59c`; `origin/master` equals the local HEAD.
- Annotated tags on the release SHA `9cb97d390266a43bca7d5fba0a88e2fc71662a5e`: `v11.0` ("v11.0: first release
  under the name AILSA") and `v0.1.0` ("ailsa 0.1.0"); pushed by name; both present on the remote; no other tag.
- Release page: https://github.com/steinbeck/ailsa/releases/tag/v0.1.0, title "AILSA 0.1.0 (milestone v11.0)",
  text from `111-RELEASE-NOTES.md`, not draft, not prerelease; no files attached, no repository settings touched
  (no Zenodo, D-11).
- `https://github.com/steinbeck/ailsa/blob/master/CHANGELOG.md` answers 200.
- Compute host: `/mnt/raid_drive/chris/ailsa` fetched, on `master` = `origin/master` (`7813f59c`), branches `proof`
  and `staging` deleted (`-d`, both merged), `origin` = `https://github.com/steinbeck/ailsa.git`, clean tree; no code
  change between the proof-run commit and this head (`src`, `scripts`, `tests`, `pyproject.toml` identical), so
  parity and the proof run stay valid. User links still resolve into this checkout.

## Self-Check: PASSED
