---
phase: 108-foundation
plan: 10
subsystem: infra
tags: [figshare, database, release, md5]

requires:
  - phase: 108-foundation
    provides: populated reference DB (bond_pair_stats filled, Plan 108-08)
provides:
  - Evidence that the public figshare file (version 3) was the outdated schema-3 database
  - Figshare version 4 published 2026-12-01 with the current DB as ailsa-derep.db.zip
affects: [108-11, download code, README]

key-files:
  created: []
  modified: []

key-decisions:
  - "Version 4 uploaded by the owner in the browser (no token stored); public md5/size match the prepared zip"
  - "Prepared 'Version 4' description paragraph not appended; add it with the next (licence-free) version"

requirements-completed: [FOUND-01]

duration: n/a (spread over 2026-11-29 to 2026-12-01, human checkpoint)
completed: 2026-12-01
---

# Phase 108 Plan 10: Figshare version 4 Summary

**The public figshare record now serves the current populated reference DB (version 4, published 2026-12-01) instead of the outdated schema-3 file.**

## Accomplishments

- Task 1: Evidence of the outdated public file saved privately (`figshare-api-before.json`, `old-db-head-strings.txt` under `~/Dropbox/develop/data/nmrdata/foundation-108/`); zip built on Sheldon (`/mnt/raid_drive/chris/ailsa-108/figshare/`, CHECKSUMS.md5) with record text prepared. No tracked-file commits.
- Task 2 (human action): the owner uploaded version 4 in the browser. Because Dropbox on the new vitus hung, the zip was passed on via scp from Sheldon to the laptop.
- Verified 2026-12-01 by a read-only GET of `https://api.figshare.com/v2/articles/31073554`: version 4, published 2026-12-01T20:48:00Z, one file `ailsa-derep.db.zip` (id 72112618), size 1069615718, md5 3761196282634119922ac6790dc6556c; identical to the prepared zip's md5 and size on Sheldon. Saved as `figshare-api-after.json` (private).
- The description keeps the COCONUT credit (zenodo.6561449, "predicted, not measured") and names no vendor.

## Deviations from Plan

- The owner did not append the prepared "Version 4" paragraph to the description. Follow-up: add it with the next version. Not a failure of the plan's goal.
- Transfer route changed (Sheldon to laptop by scp) because of the Dropbox hang; md5 verified.

## Issues Encountered

None remaining.

## Self-Check: PASSED

API md5/size compared against Sheldon CHECKSUMS.md5: match. No tracked files created by this plan.
