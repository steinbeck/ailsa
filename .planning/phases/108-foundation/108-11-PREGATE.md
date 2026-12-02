# Plan 108-11 pre-gate (before the figshare upload)

Date: 2026-11-30. Scope: Task 2 (docs) in full, plus the host steps of Task 3 (steps 1, 2, 3, 5, 6) on the
current code. Not done on purpose: Task 1 (download switch), Task 3 step 4 (real download), SUMMARY.
The final gate on the final code is for the executor that finishes plan 11 after the upload.

## Commits (vitus master, nothing pushed)

| Commit | Content |
|--------|---------|
| `9a86693` | docs(108-11): README, INSTALLATION, SERVER_BOOTSTRAP, BENCHMARK (new download size ~1.07 GB / ~4.0 GB, `ailsa check`, fragment DB + `LUCY_FRAGMENTS_DATABASE`, `generate-bond-pairs`, `--remote-fragments`, `ailsa sanitise`); Task 2 verify prints OK |
| `84709de` | style(108-11): two new ruff findings (stray blank line, I001, in `cli/pick.py` and `database/finder.py`) and two new mypy `type-arg` findings (`dict` annotations added in `cli/lsd.py` by the lsd-validate work) |
| `f776797` | test(108-11): `requires_hosegen` on `tests/test_lsd_runner.py::TestLSDRunnerFixed::test_lsd_rank_end_to_end` |

Pre-gate HEAD on vitus and on both Sheldon checkouts (`/mnt/raid_drive/chris/lucy-ng`, `/mnt/raid_drive/chris/ailsa-106.1/repo`): `f776797`, status clean. Bundles in `/mnt/raid_drive/chris/ailsa-108/bundles/` (`pregate-9a86693`, `pregate2-84709de`, `pregate3-f776797`), fetched and `merge --ff-only`.

## Gate numbers (Sheldon, area checkout, LSD 3.5.3 on PATH, niced, detached)

| Run | Code | pytest | ruff | mypy |
|-----|------|--------|------|------|
| `pregate/` | `9a86693` | 2805 passed, 27 skipped, 1 xfailed, 0 failed | 269 (over 268) | 123 errors in 33 files (over 121) |
| `pregate-2/` | `84709de` | 2805 passed, 27 skipped, 1 xfailed, 0 failed | 267 | 121 errors in 33 files |
| `pregate-3/` | `f776797` | 2805 passed, 27 skipped, 1 xfailed, 0 failed | 267 | 121 errors in 33 files |

Baseline (Phase 107 gate): 2581 passed / 44 skipped, ruff 268, mypy 121 in 33 files. Passed rose by 224, skipped fell by 17.
All logs under `/mnt/raid_drive/chris/ailsa-108/pregate*/` (`p108-repo.*`, `.rc` files; ruff and mypy rc 1 are the standing findings, the counts are what is compared).
How the new findings were identified: finding lists of the Phase 107 gate and the first run diffed after stripping line numbers. New: two mypy `type-arg` in `cli/lsd.py` (lines of `_read_inventory` and `prev_inventory`), ruff I001 in `pick.py` and `finder.py`; ruff gone: one in `tests/test_fragment_searcher.py`.

## Whole-suite sweep with hosegen blocked

`sitecustomize.py` sets `sys.modules["hosegen"] = None` (probe printed `None`, so it was active), `PYTHONPATH` to that folder.

| Run | Code | Result |
|-----|------|--------|
| `nohose/` | `9a86693` | 1 failed, 2740 passed, 91 skipped: `test_lsd_rank_end_to_end` (ImportError hosegen in `resolve_c13_predictor`) |
| `nohose-2/` | `f776797` | **0 failed**, 2740 passed, 92 skipped, 1 xfailed |

Fix: `@requires_hosegen` on that one test (commit `f776797`).
Setup slip, harmless: the first script for `nohose-2/` had a doubled path suffix from a double `sed` (`nohose-2-2`), so the sweep would not have blocked hosegen; caught before it started, corrected with `sed -i` on the Sheldon copy, and the probe in `nohose-2/probe.log` shows `None`.

## `ailsa check`

Run at `9a86693` (first) and again at `f776797` (exit codes only for the second): all exit 0.

- Sheldon, from `/tmp`, LSD directory on PATH, no env vars: exit 0 (`check-pregate-sheldon-noenv.txt`).
- Sheldon, from `/tmp`, with `LUCY_DATABASE` and `LUCY_FRAGMENTS_DATABASE` set: exit 0 (`check-pregate-sheldon-env.txt`).
- vitus, from the repo through `~/.local/bin/ailsa`: exit 0 (`check-pregate-vitus.json`, `check-pregate-vitus-f776797.json`); only warn is nmrpipe.
- No env vars are set in Sheldon's default ssh environment (checked with `env | grep`).

## Parity (no `--waive`)

Command as in the plan's interfaces block plus `--remote-fragments /mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db` and `--fragments data/reference/lucy-ng-fragments.db`, local Claude Code binary `~/.local/share/claude/versions/2.1.332`.

- At `f776797` (clean trees on both sides): exit 0, `fail: []`, `waived: []`. Output: `~/Dropbox/develop/data/nmrdata/foundation-108/parity-108-pregate.json`.
- WARN only: `operation_checkpoint` table empty on both sides (allowed). No dirty-tree warning because the work was committed.
- The first run at `9a86693` (same result, exit 0) was kept as `parity-108-pregate-at-9a86693.json`.

## Failures and how they were handled

1. First gate over the limits: fixed in `84709de`, see above.
2. hosegen-blocked sweep: one test, fixed in `f776797`.
3. `setsid` does not exist on vitus (macOS), so the first detached local parity launch never started; ran it as a background Bash call instead. No state change.
4. Waiting: a few wait commands were duplicated by mistake (harmless, read-only).

## Note for the finishing executor

- Re-run the gate on the final code (after the Task 1 download-switch commit): bundle, `pregate-N/` folder, same script (copy `/mnt/raid_drive/chris/ailsa-108/pregate-3/run_gate_108.sh` with a new suffix), hosegen sweep, `ailsa check` x3, parity to `parity-108-final.json`.
- New tests in Task 1 and any `requests` import changes must stay free of new ruff/mypy findings (budget: ruff 267 vs 268 allowed, mypy 121 equals the limit, so any new mypy error is over).
- No deletions, no push.

## Task 1 code (pre-upload)

Commit `c9cfa18` (`feat(108-11): download resolves through the figshare API and verifies md5`): `FIGSHARE_API_URL`, `_resolve_download()` and the md5 check in `download()`, with tests that mock `requests.get` (API URL distinguished from file URL, fake zip bytes), including the case that `ailsa-derep.db.zip` is chosen among several .zip files. The publication check was skipped; `DATABASE_URL` and `DATABASE_SIZE_MB` still point at the old file id 61078393.

Results: `tests/test_cli_database.py tests/test_cli_database_help.py tests/test_cli_bond_pairs.py` 39 passed. mypy on `src/ailsa/cli/database.py`: 0 errors before and after. ruff: the 4 E501 findings in the two touched files all sit on lines this change did not touch; no new ones.

Remaining step after the owner has published the new version:
1. Set `DATABASE_URL` to the new .zip file's `download_url` from `https://api.figshare.com/v2/articles/31073554` and `DATABASE_SIZE_MB` to its size in MB (CHECKSUMS.txt: zip md5 3761196282634119922ac6790dc6556c, 1069615718 bytes).
2. Run the Task 1 verify command (pytest, ruff, version > 3 check on `figshare-api-after.json`).
3. `grep -c "files/61078393" src/ailsa/cli/database.py` must print 0.

## Pre-gate 2 (after review fixes)

Date: 2026-11-30. Code: `2c84c9b` (master after the code-review fixes of `108-REVIEW-FIX.md` and the Task 1
download code `c9cfa18`; 26 commits on top of `f776797`). No fix commit was needed in this run, so the code
checked by every step below is `2c84c9b`. Still not done: the real download, SUMMARY, STATE/ROADMAP.

### Code to Sheldon

Bundle `f776797..master` as `/mnt/raid_drive/chris/ailsa-108/bundles/pregate2-review-2c84c9b.bundle` (md5
`c3399f63…` equal on both ends, `git bundle verify` ok), fetched and `merge --ff-only` in both checkouts
(`/mnt/raid_drive/chris/lucy-ng`, `/mnt/raid_drive/chris/ailsa-106.1/repo`, the latter detached as before).
Both heads `2c84c9b` = vitus HEAD, status clean.

### Gate (Sheldon, area checkout, LSD 3.5.3 on PATH, niced, detached)

| Run | Code | pytest | ruff | mypy |
|-----|------|--------|------|------|
| `pregate2/` | `2c84c9b` | 2920 passed, 27 skipped, 1 xfailed, 0 failed (200 s) | 267 | 121 errors in 33 files (168 source files checked; new `sanitise/decode.py`) |

All limits met (0 failed, ruff 267 <= 268, mypy 121 in 33 files <= 121). Passed rose by 115 over pre-gate 3
(2805), skipped unchanged at 27. Finding lists diffed against `pregate-3/` with line numbers stripped (mypy:
path + message, ruff: path + rule code): identical, 121 = 121 and 267 = 267. So there is no new finding in any
file, phase-touched or not, and no swap of one finding for another hides behind equal counts.

### Whole-suite sweep with hosegen blocked

`nohose2/` at `2c84c9b`, same `sitecustomize.py` setup: probe printed `None` (block active), **0 failed**,
2855 passed, 92 skipped, 1 xfailed (216 s). No `requires_hosegen` marker was missing. Both runs total 2948
tests (2920 + 27 + 1 = 2855 + 92 + 1).

### `ailsa check`

The probe now executes LSD (banner must parse) and runs outlsd once without arguments; the outlsd detail
says `(runs)`. Both executions succeeded on both hosts.

- Sheldon, from `/tmp`, LSD 3.5.3 directory prepended to PATH inside the ssh command, no env vars (0
  `LUCY_*`/`AILSA_*` variables in the ssh environment): exit 0. LSD 3.5.3, outlsd runs, reference DB
  `~/.lucy/ailsa-derep.db` and fragment DB `~/.local/share/ailsa/ailsa-fragments.db` found via search.
  `check-pregate2-sheldon-noenv.json`.
- Sheldon, from `/tmp`, with `LUCY_DATABASE` and `LUCY_FRAGMENTS_DATABASE`: exit 0, both DBs found via the
  variables. `check-pregate2-sheldon-env.json`.
- vitus, from the repo through `~/.local/bin/ailsa` (pinned env, editable on this checkout): exit 0, LSD
  3.5.3 (`~/.local/bin/LSD`), outlsd runs. `check-pregate2-vitus.json`.
- Only warn on all three: nmrpipe (needed for NUS reconstruction only). Not re-tested: plain ssh without the
  LSD directory on PATH, which fails LSD as recorded in 108-08.

### Parity (no `--waive`)

Same command as pre-gate 1 (incl. `--remote-fragments` and `--fragments`, local Claude Code 2.1.332), clean
trees on both sides: exit 0, `fail: []`, `waived: []`, `probe_error: null`. Code `tree_hash` `b820c3c1…`
equal on both sides, `dirty: false` on both. WARN only: `operation_checkpoint` table empty on both sides
(allowed). Output `~/Dropbox/develop/data/nmrdata/foundation-108/parity-108-pregate2.json` (plus `.stdout`,
`.stderr`, `.rc`).

### Slips (harmless)

1. The first Sheldon no-env check also printed the env-variable count, so the JSON file began with a line
   `0`. Moved aside with `mv -n` to `check-pregate2-sheldon-noenv-envcount-prefixed.txt` and re-ran cleanly
   (same result, exit 0).
2. The launch ssh call stayed attached until the chain finished; the job itself ran under `setsid`/`nohup`
   and wrote `chain.exit` 0.
3. One wait command was duplicated (read-only).

Logs: `/mnt/raid_drive/chris/ailsa-108/pregate2/` (gate, `head.txt`, `chain.*`) and `nohose2/`. Budget for
the finishing executor is unchanged: ruff 267 of 268, mypy 121 of 121, so any new mypy error is over.
