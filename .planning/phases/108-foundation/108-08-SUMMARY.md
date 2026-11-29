---
phase: 108-foundation
plan: 08
subsystem: operations
tags: [sheldon, vitus, bond_pair_stats, fragment-db, ailsa-check]
requires: [108-01, 108-02, 108-06, 108-07]
provides:
  - "Sheldon reference DB with populated bond_pair_stats (37,506 rows)"
  - "fragment DB on Sheldon, found from any directory"
  - "vitus DB with identical bond_pair_stats rows"
affects: [phase-107-runs, benchmark-series]
tech-stack:
  added: []
  patterns: ["build on copy, verify, swap with mv -n", "git bundle + ff-only to Sheldon"]
key-files:
  created: []
  modified: []
key-decisions:
  - "Sheldon `ailsa check` is run with PATH including the LSD directory, because non-interactive ssh does not read the .bashrc export; no profile edited"
metrics:
  completed: 2026-11-29
requirements-completed: [FOUND-01, FOUND-03]
---

# Phase 108 Plan 08: Operations on Sheldon and vitus Summary

Host state only (no repo file changes): bond-pair statistics built on Sheldon's reference DB and copied to vitus, fragment DB installed on Sheldon, `ailsa check` passes on both hosts.

## What was done

- **Code to Sheldon:** git bundle from Sheldon's head (`8e3a768`, ancestor of local master) to local `e534f19`; both Sheldon checkouts (`/mnt/raid_drive/chris/lucy-ng`, `/mnt/raid_drive/chris/ailsa-106.1/repo`) fast-forwarded, heads equal vitus. Nothing pushed.
- **Build:** no watchdog or run active (checked before build and before swap); load about 24 of 80 cores. Copy + `ailsa database generate-bond-pairs` detached and niced: exit 0, 333 s total (329 s build), 37,506 rows, 895,099 compounds processed, 0 failed, 29,724 formulas, schema_version 7.
- **Verification on the build copy:** `detect hhb` for C6H5N3O (N-N and N-O pairs) and C10H14O2 (O-O) have_data true; `detect hybridisation 130.5` and `detect neighbours 170.5` has_data true. After the swap `detect hhb` via LUCY_DATABASE from /tmp returns pairs.
- **Swap (mv -n):** old file is `ailsa-derep-pre-bp-2026-11-29.db` (inode shared with `ailsa-derep-schema7.db`, unchanged); new file is `ailsa-derep.db` (new inode). The checkout's `data/reference/ailsa-derep.db` already resolved to the RAID file.
- **Fragment DB:** rsync in a herdr pane (exit 0), md5 `c23c87cc...` equal on both ends, renamed from `.part` by `mv -n`. Symlink `~/.local/share/ailsa/ailsa-fragments.db` created. Dangling `~/.lucy/lucy-ng-derep.db` moved to `.dangling-2026-11-29`; `~/.lucy/ailsa-derep.db` links to the current DB.
- **Guarded search on Sheldon from /tmp:** exit 0, molecule_heavy_atoms 17, fragments heavy_atoms [11, 10, 8, 7, 8] (all smaller); without `--formula` exit 2. `fragment info` without env var finds the home-tier path.
- **`ailsa check` on Sheldon:** exit 0 with and without env vars (home tiers found both DBs); only warn is nmrpipe.
- **vitus:** `bond_pair_stats` verified at 0 rows, rows exported from Sheldon (md5 equal on both ends), inserted with explicit rowids in one transaction (0.15 s): 37,506 rows, max rowid 37,506. Parity database section of both hosts equal in all 19 fields except the path. `detect hhb` returns pairs; `ailsa check` exits 0.
- Evidence (private, outside repo): `~/Dropbox/develop/data/nmrdata/foundation-108/` (build JSON, detect outputs, both Sheldon checks, vitus check, parity comparison).

## Deviations from Plan

1. **[Rule 3] `ailsa check` on Sheldon failed with a bare ssh PATH:** LSD/outlsd live in `/home/chris/opt/LSD-3.5.3`, put on PATH only by `.bashrc` (interactive shells). Ran the check with that directory on PATH (as real runs do); no profile edited per plan. Anyone running `ailsa check` through plain non-interactive `ssh sheldon` will see the LSD fail until PATH is set.
2. **Export file name:** first attempt (`bond-pairs-export.db`, 0 bytes) failed because the main connection lacked `uri=True`; left in place (no deletions), used `bond-pairs-export-2.db`.
3. **Mistake, harmless:** I appended `PRAGMA integrity_check` on the 4 GB vitus DB to a verification call; it exceeded the one-minute rule and I killed it. The insert had already committed; row count and rowids were verified afterwards, and parity fields match.

## Known Stubs

None.

## Self-Check: PASSED

Sheldon verify-state checked in-run (rows 37,506, schema 7, old file kept, md5 match, parity equal, checks exit 0).
