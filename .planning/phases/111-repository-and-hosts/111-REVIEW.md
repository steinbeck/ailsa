---
phase: 111-repository-and-hosts
reviewed: 2026-12-15T13:32:09Z
depth: standard
files_reviewed: 11
files_reviewed_list:
  - docs/infographics/build.py
  - pyproject.toml
  - scripts/uat_watchdog.py
  - src/ailsa/cli/__init__.py
  - src/ailsa/cli/main.py
  - tests/case-benchmark/blind_case_batch.py
  - tests/case-benchmark/blind_case_run.sh
  - tests/case-benchmark/blind_case_team.sh
  - tests/test_benchmark_scripts.py
  - tests/test_blind_case_batch.py
  - tests/test_cli_entry_points.py
findings:
  critical: 1
  warning: 4
  info: 8
  total: 13
status: issues_found
---

# Phase 111: Code Review Report

**Reviewed:** 2026-12-15T13:32:09Z
**Depth:** standard
**Files Reviewed:** 11
**Status:** issues_found

## Narrative Findings (AI reviewer)

## Summary

Scope: the changes since `c09dd57d`. These are the watchdog's `REMOTE_REPO` move, the new
`--remote-repo` option and the relaunch guard; the case-insensitive formula-file lookup in
`blind_case_batch.py` and both shell runners; the removal of the `lucy` console script; the
project URLs; and the refreshed deck figures.

The removal of the old entry point is clean. Nothing in `src/`, `scripts/`, the skills,
`tests/case-benchmark/` or `docs/*.md` still calls `lucy`. The deck's benchmark figures match
`README.md`, `docs/BENCHMARK.md` and `STATE.md`, and their arithmetic holds: 182/256 = 71.1 %,
193/256 = 75.4 %, 53/70 = 76 %, and the size rows sum to 182. The exact two-sided McNemar test
for 33 against 3 gives 2.27·10⁻⁷. The shell lookup blocks are identical, they survive
`set -euo pipefail` with an empty folder, and the new tests pass (19 + 9 run locally).

The main defect is in the relaunch guard. It counts every case in a launched chunk as
"launched", including cases the chunk never reached because a quota abort stopped it. Two quota
aborts in one watchdog start are normal operation under the standing 30 % ceiling, and they halt
a healthy series with a wrong diagnosis. A simulation confirms this (CR-01). Smaller problems:
the `--remote-repo` validator can be bypassed with a trailing newline before an unquoted shell
interpolation; the new option does not check which checkout the installed skill comes from; the
case-insensitive fix exists only in the harness, while the package's own formula lookup still
matches exact names; and the deck claims mypy-strict and ruff pass, which they do not.

## Critical Issues

### CR-01: Relaunch guard halts a healthy series after two quota aborts

**File:** `scripts/uat_watchdog.py:927-943, 1320, 1332-1341, 1378, 1391`
**Issue:** `launched_cases.extend(batch)` counts every case of a chunk as launched as soon as
the chunk starts. With the default `--chunk 4` and `-k 1`, the batch (and the team driver)
works through the cases one at a time. When `abort_overshoot` fires, `abort_chunk` stops the
batch. The running case gets a signal `meta.json` and becomes blocked as "aborted". The cases
the batch never reached leave nothing on disk: the headless batch dies, and the team driver
returns `skip(stopped)` without a marker. `pending_cases` therefore reports them as pending
again, and the next clear poll relaunches them. After a second abort, the not-yet-started tail
of the chunk has a count of 2, and `halt_on_relaunch` stops the series with the message "the
earlier launches left no result … missing or misnamed dataset file". The watchdog then logs
that HALT on every poll and launches nothing until a human restarts it.

A simulation with the real `main()` confirms this. It patches the gate open and lets every
chunk be aborted while its first case runs, with cases c1–c6 pending:

```
launches: [['c1','c2','c3','c4'], ['c2','c3','c4','c5']]
HALT: c3, c4 was launched 2 times by this watchdog and is pending again: the earlier launches left no result. …
```

The module's own comment at lines 177-181 says repeated aborts at the 30 % ceiling are "the
intent, not a side effect". A watchdog start that spans more than one quota window will
therefore hit this false halt in normal use. It stalls the series overnight and sends the
operator to look for a formula-file problem that does not exist. The tests miss it because
`_relaunch_setup` patches `chunk_running` to `False`, so the abort path is never exercised.

**Fix:** Keep the relaunch count separately from `launched_cases`, which the early-failure
streak needs in launch order. Do not count a launch that a quota abort cut short:

```python
from collections import Counter

relaunches: Counter[str] = Counter()
last_batch: list[str] = []
...
if over:
    log(...)
    for line in abort_chunk(args.results_dir, case_glob, data_dir).splitlines():
        ...
    # The aborted chunk never gave its cases a fair attempt.
    for c in last_batch:
        relaunches.pop(c, None)
...
halt_on_relaunch(relaunches, batch)          # takes counts: relaunches[c] >= RELAUNCH_HALT
launch(...)
launched_cases.extend(batch)
relaunches.update(batch)
last_batch = list(batch)
```

Add a test that drives `main()` through two abort cycles: `chunk_running` returns `True` once
after each launch, `abort_overshoot` returns a value, and `abort_chunk` is stubbed. The test
asserts that no HALT is logged and that the tail cases are launched a third time.

## Warnings

### WR-01: `--remote-repo` validator accepts a trailing newline before an unquoted shell interpolation

**File:** `scripts/uat_watchdog.py:1226-1231, 1135`
**Issue:** `_remote_repo` uses `re.match(r"^/[A-Za-z0-9._/-]+$", value)`. In Python, `$` also
matches just before a final `\n`, so `"/x/ok\n"` passes. The value is then interpolated
**unquoted** into the remote shell as `cd {remote_repo} && source .venv/bin/activate && …`. The
docstring says this validation is what makes that safe. Verified: `_remote_repo("/x/ok\n")`
returns the value unchanged, and the dry-run command becomes `cd /x/ok\n && source …`, which
bash rejects as a syntax error, so nothing launches. The validator is the only guard on this
interpolation, so a weakness in it deserves fixing even though this particular input is
harmless. The same `^…$` with `re.match` pattern is used in `_refuse_options` (line 1209),
`_MODEL_RE` and `_GLOB_RE`; those values are `shlex.quote`d downstream.
**Fix:**
```python
def _remote_repo(value: str) -> str:
    if not re.fullmatch(r"/[A-Za-z0-9._/-]+", value):
        raise argparse.ArgumentTypeError(...)
    return value
...
f"cd {shlex.quote(remote_repo)} && source .venv/bin/activate && {env} "
```
Switch the other three validators to `re.fullmatch` as well.

### WR-02: `--remote-repo` does not check that the installed skill belongs to that checkout

**File:** `scripts/uat_watchdog.py:1066-1067, 1070-1099, 1283-1286`
**Issue:** The runs take their code from `{remote_repo}/.venv` through `source
.venv/bin/activate`. They take the `/ailsa:case` skill from the link-mode install under
`~/.claude/commands/ailsa` and `~/.claude/ailsa/references`, which points into whichever
checkout ran `ailsa skill install --link` last. `SKILL_PROBE` only tests that the skill exists.
The parity check compares installed skill files between the two hosts, not the skill against
`remote_repo`. The documented fallback start waives `code.tree_hash`, so a run can mix the old
checkout's code with the new checkout's skill if the operator skips the skill re-link step of
the rollback, and nothing flags it. Neither `meta.json` nor the parity JSON records which
checkout the skill came from. Today the two skill trees are identical (no skill diff between
the fallback commit and HEAD), so the defect is latent, but it undermines the comparability
guarantee the option exists to provide.
**Fix:** In `preflight`, resolve the link and halt when it does not point into `remote_repo`:
```python
inner = (... f'case "$(realpath "$HOME/.claude/commands/ailsa/case.md" 2>/dev/null)" in '
         f'{shlex.quote(remote_repo.rstrip("/"))}/*) ;; *) echo SKILL_ELSEWHERE;; esac; ' ...)
...
if "SKILL_ELSEWHERE" in out:
    raise Halt(f"the installed /ailsa:case does not resolve into {remote_repo}; "
               f"re-link it: cd {remote_repo} && .venv/bin/ailsa skill install ailsa --link")
```

### WR-03: Case-insensitive formula lookup fixed only in the harness; the package lookup still matches exact names

**File:** `tests/case-benchmark/blind_case_batch.py:71-94` (fix), with the unfixed lookups at
`src/ailsa/case/scan.py:14-20, 222-232` and `src/ailsa/skills/ailsa/commands/case.md:77-79`
**Issue:** The harness now finds `MolecularFormula.txt` and similar names on the case-sensitive
compute host. The package's own `find_formula` still tests fixed lower-case names with
`(dataset / name).is_file()`. It is used by `ailsa run start` when no `--formula` is given
(`src/ailsa/record/runinit.py:391-394`) and by `ailsa case scan`. The skill's sidecar loop in
`case.md` also tests exact names, and its comment claims "(case-insensitive, several
conventions)". The repository's own public example generator writes `Molecular-Formula.txt`
(`scripts/example-terpineol/process_fid.py:427`). On Linux, neither `find_formula` nor the
skill loop finds it, so an interactive run there either stalls on a formula prompt or runs
without a formula. The benchmark does not hit this because the runner passes `--formula`, but
the root cause the phase set out to fix is still present in the shipped package.
**Fix:** Move the case-insensitive listing into `ailsa.case.scan.find_formula` (exact canonical
name first, then any capitalisation, in `FORMULA_FILES` order). Have `blind_case_batch.formula_file`
reuse the same order (or import it, if the harness may depend on the package). Make the
`case.md` loop compare lower-cased basenames the way the shell runners now do.

### WR-04: Deck claims the code passes mypy-strict and ruff

**File:** `docs/infographics/build.py:573` (mirrored in `docs/infographics/deck.html:1561`)
**Issue:** The refreshed stat card reads "3599 passing tests · pytest · mypy-strict · ruff".
`ruff check src tests` reports **267 errors** (run during this review). `STATE.md` records that
mypy aborts on numpy/rdkit stub syntax in both environments. The figure update kept a qualifier
that the gate it cites does not support, on a slide meant for colleagues.
**Fix:** Change the sub-label to what was measured, for example `pytest · full suite on the
compute host`, or restore the mypy/ruff claim only once both are clean. Rebuild `deck.html` and
the PDF.

## Info

### IN-01: Halt message grammar and stale comment

**File:** `scripts/uat_watchdog.py:939, 1320`
**Issue:** "c3, c4 was launched 2 times … and is pending again" (singular verbs for a list).
The comment on `launched_cases` still says "for the early-failure halt" only.
**Fix:** "… were launched …" when more than one case is named. Update the comment, or adopt the
separate counter from CR-01.

### IN-02: One dataset without a formula file blocks the whole series

**File:** `scripts/uat_watchdog.py:836-886, 1377-1378`
**Issue:** The pending probe treats every folder that matches the glob as to-do. A folder with no
formula file never leaves the head of the natural order, so the guard stops all remaining
cases, not just that one. This is a deliberate "fail loud" choice. Alternatively, the probe
could apply the same case-insensitive formula check and report such folders as blocked with a
"no-dataset" reason, so the rest of the series continues.
**Fix:** Optional: extend `_PENDING_PROBE` with the formula check and add a `no-dataset` entry
to `_BLOCK_REASONS`.

### IN-03: `formula_file` does not prefer the canonical spelling within one convention

**File:** `tests/case-benchmark/blind_case_batch.py:83-89`
**Issue:** `sorted(entries)` uses code-point order, so with both `Molecular-Formula.txt` and
`molecular-formula.txt` present on a case-sensitive file system, the upper-case file wins. The
shell runners iterate the glob in locale collation order, which is often lower-case first, so
the two can pick different files. Today only the boolean `has_dataset` uses the Python result,
so behaviour is unaffected, but `formula_file` is documented as returning "the" formula file.
**Fix:** Check `cdir / name` for the exact name first, then fall back to the case-insensitive
map. Mirror that in the shell (an exact-name test before the inner loop).

### IN-04: Documentation not updated for the new behaviour

**File:** `tests/case-benchmark/blind_case_run.sh:14-15`, `tests/case-benchmark/blind_case_batch.py:1-25`,
`tests/case-benchmark/README.md:19-20`, `scripts/README.md:50-75`
**Issue:** The runner header and the benchmark README still describe the two exact file names.
`scripts/README.md` documents neither `--remote-repo` nor the relaunch guard, although it
documents the sibling early-failure halt.
**Fix:** Add "any capitalisation" to the runner header and README. Add `--remote-repo` (with the
parity-waive note) and the relaunch halt to `scripts/README.md`.

### IN-05: `--remote-repo` refusal path and charset differ from the other path options

**File:** `scripts/uat_watchdog.py:1206-1210, 1226-1231`
**Issue:** The other path flags are refused in `_refuse_options` with a `REFUSED:` log line and
`return 2`, and they allow `@` and `+`. `--remote-repo` is refused by argparse, which prints
usage to stderr and raises `SystemExit(2)`, and it uses a narrower character set. Both refusals
are safe, but they differ for the operator and in the logs.
**Fix:** Validate `remote_repo` in `_refuse_options` like the other paths (with `re.fullmatch`,
see WR-01).

### IN-06: `--remote-repo` reaching `preflight` is untested

**File:** `tests/test_benchmark_scripts.py:1612-1623`
**Issue:** `test_remote_repo_option_reaches_launch_and_parity` drives `main()` with
`--dry-run`, which skips `preflight`, so the `remote_repo=` argument at line 1381 is never
asserted.
**Fix:** Add a non-dry-run case with `preflight` patched to record its `remote_repo` keyword.

### IN-07: "24 CLI command groups" counts three plain commands

**File:** `docs/infographics/build.py:575`
**Issue:** The registry has 24 top-level commands: 21 click groups plus `check`, `identify`
and `jcamp`, which are plain commands. (Separately, and already true before this phase: the
`cli` help text in `src/ailsa/cli/main.py:97-121` lists 23 commands and omits `pylsd`.)
**Fix:** Change the label to "top-level CLI commands", or show 21 groups. Add `pylsd` to the
help listing.

### IN-08: Stale shiftpred comment and no changelog note for the removed `lucy` command

**File:** `pyproject.toml:37-38, 80-81`; `CHANGELOG.md`
**Issue:** The dependency comment says shiftpred is installed from the git tag "until it is on
PyPI". shiftpred 1.2.0 is now on PyPI, yet `[tool.uv.sources]` still pins the git tag, so `uv`
users build from a different artefact than the released wheel resolves to. The 0.1.0
changelog does not say that the deprecated `lucy` command, available in earlier git installs,
is gone.
**Fix:** Drop the `[tool.uv.sources]` override, or reword the comment to explain why it stays.
Add a `### Removed` line for the `lucy` command.

---

_Reviewed: 2026-12-15T13:32:09Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
