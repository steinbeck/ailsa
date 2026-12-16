---
created: 2026-12-16
title: ailsa lsd run reports "0 solutions, missing ring filter files" when outlsd rejects an over-long line
area: lsd
files:
  - src/ailsa/lsd/
---

## Problem (owner's laptop run 2026-12-15T2152Z_DEMO1_gyut, reported 2026-12-16 by the owner and the herdr admin lane)

In iteration 1 LSD found 40 solutions, but `outlsd` rejected the solution file because one line
was longer than about 180 characters. The long line came from a comment in the head of the LSD
input. `ailsa lsd run` then reported "0 solutions, failed" and named missing ring-filter files as
the cause, which was wrong. The LSD engineer worked around it by shortening the comment lines.

Evidence (outside the repo): `~/Dropbox/temp/ailsa-bug-outlsd-2026-12-16/` — `iteration_01/` with
`compound.lsd` (still has lines of 187 to 288 characters), `compound.sol`, `ring3`/`ring4`,
`solutions.smi`, and `events-auszug.jsonl`. The full run is only on the laptop under `~/ailsa-runs/`.
The same false ring-filter message appeared in every benchmark toolkit state (paper audit,
2026-11-22: "`lsd run` turned 'no solution' into a false ring-filter error").

## Expected

The runner shortens or wraps over-long comment lines itself before calling LSD/outlsd (comments
carry no constraint), or checks the line length up front; in any case it reports the real cause
(outlsd line-length limit) instead of missing ring filters. A test with a 250-character comment
line reproduces the failure first.

## When

After the owner's AILSA talk on 2026-12-16 (no change to the live-demo chain on the talk day).

## Resolved 2026-12-16

The root cause was not line length. outlsd rejects the `.sol` file when the copy of the LSD
input inside it contains a `#` anywhere (here the comment "rank #1 contains P and S ..."):
LSD closes that copy with a line `#`, and outlsd takes any `#` for that marker. A 300-character
comment line passes; "; rank #1" alone fails. Shortening the comments only helped because the
line with the `#` went away. Fix in `src/ailsa/lsd/runner.py` (`_sol_for_outlsd`): outlsd gets a
temporary copy with `#` removed from the copied input; the `.sol` file stays byte-identical.
The misleading ring-filter message is corrected. Tests: `test_hash_in_lsd_comment_still_converts`
(real LSD + outlsd) and `test_sol_for_outlsd_removes_hash_from_echo_only`. The real `.sol` from
the laptop run now converts to the same 40 SMILES the engineer's workaround produced.
