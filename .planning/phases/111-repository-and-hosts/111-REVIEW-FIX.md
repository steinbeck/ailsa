# Phase 111 review fixes

Fixed a subset of the findings in `111-REVIEW.md`, test-first.

## Fixed

- **CR-01** `scripts/uat_watchdog.py`: the relaunch guard now counts attempts separately from
  `launched_cases`. When the quota gate aborts a running chunk, that chunk's launch is taken
  back, so the tail it never reached does not accumulate toward the halt. A case that is
  launched, runs and comes back with no result twice in a row still halts. The HALT text now
  reads "no result after N launches ... see summary.tsv" and no longer blames the formula file.
  Tests: two abort cycles over six cases with chunk 4 do not halt; the existing repeated-skip
  scenario still halts; the message wording.
- **WR-01** `--remote-repo`: `re.fullmatch` (trailing newline rejected, exit 2) and
  `shlex.quote` where the value enters the remote command. The other three validators
  (`_refuse_options`, `_MODEL_RE`, `_GLOB_RE`) were not changed (their values are quoted downstream).
- **WR-03 (package part)** `src/ailsa/case/scan.py` `find_formula`: lists the directory and
  compares lower-cased names, in `FORMULA_FILES` order (so `molecular-formula.txt` wins), regular
  files only; returns the real file name. Tests in `tests/test_find_formula.py`. CHANGELOG
  `[Unreleased]` / Fixed entry added.
- **WR-04** deck: the tools line now reads "pytest"; "24 CLI command groups" became
  "24 top-level CLI commands" (21 groups plus 3 plain commands, so "commands" is the accurate
  count). `deck.html` rebuilt, PDF regenerated with Chrome headless (a few seconds).

## Commits

- `6cec7b8f` test(111-review): failing tests (CR-01, message, WR-01)
- `896eb984` fix(111-review): relaunch guard, remote-repo
- `e223432d` fix(111-review): find_formula
- `1e632627` fix(111-review): deck

## Verification

`test_benchmark_scripts.py`, `test_find_formula.py`, `test_cli_entry_points.py`,
`test_blind_case_batch.py`, `test_skill_answer_scan.py`: 129 passed, 1 skipped. `ruff check` on
the touched Python files is clean.

## Deliberately left

- WR-03 skill part: the formula loop in `src/ailsa/skills/ailsa/commands/case.md` (needs
  regenerating `tests/skill_files.sha256`) and `scripts/example-terpineol/` (writes
  `Molecular-Formula.txt`).
- WR-02 (skill link vs `--remote-repo` check in `preflight`).
- IN-01 grammar of the plural halt message (only the wording of the cause was changed), and all
  other Info findings.
- `halt_on_relaunch` still takes a list, not a Counter; the abort path removes one occurrence per
  case of the last chunk.
