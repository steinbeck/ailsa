---
phase: 111-repository-and-hosts
plan: 05
subsystem: hosts
tags: [compute-host, checkout, venv, gate, shiftpred]
requires: [111-01, 111-02, 111-03, 111-04]
provides:
  - new compute-host checkout /mnt/raid_drive/chris/ailsa with a replayed venv and DB link
  - full gate on the compute host (pytest, ruff, mypy)
  - D-16 request to the shiftprediction lane (done; shiftpred 1.2.0 is on PyPI)
affects: [111-06, 111-07, 111-08, 111-10]
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-05-SUMMARY.md
  modified: []
decisions:
  - "Venv built with a package cache on the RAID (UV_CACHE_DIR) after an unreadable file in the default cache on the compute host's system disk"
  - "mypy gate recorded as an environment deviation: blocked identically in old and new checkout by third-party stub syntax"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 05: New compute-host checkout and gate

## Task 1: shiftpred request (D-16)

`https://pypi.org/pypi/shiftpred/1.2.0/json` answered 404 at the start of execution; the request went out by
SendMessage to the shiftprediction lane before wave 1 (route recorded privately in `env/shiftpred-request.txt`).
That lane built 1.2.0 from the unchanged tag v1.2.0 and published it with the owner's yes; at this task the JSON
answered 200 and the published wheel and sdist checksums match that lane's build. Nothing of shiftpred was edited or
uploaded by this lane.

## Task 2: fresh clone, staging branch, replayed venv, database link

- Clone of `https://github.com/steinbeck/ailsa.git` at `/mnt/raid_drive/chris/ailsa`; the vitus commit
  `e2c6508b` (recorded in `env/vitus-head.txt` immediately before the push) reached it through
  `git push sheldon:/mnt/raid_drive/chris/ailsa <SHA>:refs/heads/staging`; branch `proof` checked out at exactly
  that commit; `origin` is the new HTTPS URL; `git rev-parse HEAD:src/ailsa` equal on both hosts (`0bbb617e`);
  working tree clean.
- Package list: the old venv's freeze (64 lines) minus the two editable project lines (`ailsa` and the stale
  `lucy_ng` remnant) and the torch line gives 61 pins; torch `2.15.0+cpu` from the documented CPU index. The new
  venv's freeze equals the pinned list exactly (`freeze-diff.txt` empty). `uv pip check` reports the same single
  known item on old and new (`hose-code-generator` wants `xmlrunner`).
- `ailsa --version` 0.1.0; no `bin/lucy`; `import lucy_ng` fails (ModuleNotFoundError).
- `data/reference/ailsa-derep.db` links into `/mnt/raid_drive/chris/ailsa-db/` (the only link the old checkout has;
  the fragment DB is passed by the watchdog's environment). Nothing downloaded.
- `ailsa lsd check`: LSD and outlsd available. `ailsa check --format json` with the watchdog's database
  variables: exit 0, ok.
- Globals unchanged: `~/.local/bin/ailsa` still resolves into the old checkout; the old checkout is untouched.

**Deviation (infrastructure):** the first venv build stopped with an input/output error while copying a numpy file
from uv's package cache on the compute host's system disk. The cached file (written 2026-06-30) is unreadable; the
RAID accepts writes. The venv was rebuilt (`uv venv --clear` on the just-created folder) with a fresh cache on the
RAID (`UV_CACHE_DIR=/mnt/raid_drive/chris/ailsa-111/uv-cache`); same versions. A read test of the demo chain's files
on the system disk (LSD, the Claude installation, the skill links' targets: 2145 files) found no further unreadable
file. Reported to the owner; the damaged cache entry was left in place.

## Task 3: full gate on the compute host (commit `e2c6508b`)

| check | result | baseline |
|---|---|---|
| pytest | 3599 passed, 28 skipped, 1 xfailed, 0 failed (316 s) | 3578 passed, 1 failed (the environmental entry-point test, replaced in plan 03) |
| ruff | 267 | 267 |
| mypy `src/ailsa` | stops early: "20 errors in 17 files (errors prevented further checking)" | 121 errors in 33 files |

**Deviation (mypy):** the run is blocked by syntax errors inside third-party type stubs (numpy 2.5.0's
`__init__.pyi` uses a `type` statement, which mypy rejects under the configured `python_version = 3.10`; with
`--python-version 3.12` it stops instead at `rdkit-stubs`). The old checkout with its own venv gives the identical
result under both targets, so this is a property of the shared environment, not a change made by this phase. The
121-error baseline from Phase 109 cannot be reproduced in this environment; the remaining 19 findings are missing
stub packages (`import-untyped`).

Passed count for the deck (plan 07): **3599**.

## Self-Check: PASSED
