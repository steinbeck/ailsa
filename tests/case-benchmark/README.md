# CASE blind-UAT harness

Runs `/ailsa:case` **blind** on sanitised NMR datasets at scale, in isolated
**headless** `claude` processes, and grades each run's structure against a
ground-truth table with RDKit — so a run's correctness is verified automatically,
not by eye.

It replaces the previous semi-manual harness (`prepare-run.sh` → *"open a Claude
Code session and run…"* → `archive-run.sh`), which could not be driven
unattended and graded only by a crude SMILES grep with no ground-truth check.

## Why "blind"

The whole point of CASE UAT is that the solver must derive the structure from
NMR + molecular formula alone. Any leak of the answer invalidates the result, so:

- Each dataset is solved in a **fresh `claude` process** (empty conversation
  context) whose prompt contains **only** the dataset path + the molecular
  formula (read from the dataset's own `molecular-formula.txt` /
  `molecularformula.txt`).
- The process works in its run's own folder under the results root, which lies
  **outside any repository** (the runner refuses a results folder inside a git
  work tree, because Claude Code would load that repository's `CLAUDE.md` as
  project memory; auto-memory is off under the launcher), and a system-prompt
  fence forbids reading any ground-truth / answer-key location.
- Optional **hard lockout**: the batch driver can physically move the
  ground-truth files out of reach for the whole run (`CASE_ANSWERKEY_PATHS`),
  restoring them afterward — belt-and-suspenders on top of the fence.
- **Grading is a separate step** (`grade_blind.py`), run *after* the batch with
  the ground truth restored. Solving and grading never share a process.

## Scripts

| Script | Role |
|--------|------|
| `blind_case_run.sh <CASE_DIR> <RESULTS_DIR> [full\|smoke]` | One blind run through the launcher: `ailsa run start <CASE_DIR> --skill ailsa --headless --blind --harness-bin <CLAUDE_BIN> …` with the run record in `<RESULTS_DIR>/ailsa-runs/` (outside the dataset). The launcher resumes the same session until the run declares a result or closes it, within `CASE_RUN_MAX_ATTEMPTS` and `CASE_RUN_DEADLINE_S`, and always closes the record. The runner records the launcher's pid in `launcher.pid` (the watchdog's abort stops only that process), copies the rendered `final_results.md` and `CASE-PROGRESS.md` to `<RESULTS_DIR>/analysis/` when a candidate was proposed, and writes `meta.json`. `smoke` = the coordinator's smoke test, one attempt. |
| `blind_case_batch.py [--all \| CASE… ] -k N --mode full` | Drives many datasets with concurrency `N`, resumable (skips done), optional answer-key lockout, writes `summary.tsv`. |
| `blind_case_team.sh <CASE_DIR> <RESULTS_DIR> [full\|smoke]` | The interactive twin of the runner: one blind run through `ailsa run start --interactive`, to be started inside a terminal (the driver below does that). The agent team forms as in a session a person started. |
| `team_driver.py CASE… [-k N] [--mode full\|smoke] [--results DIR]` | Unattended driver for interactive team runs (see "Interactive team runs"). |
| `make_spike_agents.py --out-agents FILE --out-fence FILE` | Builds the `--agents` JSON and the fence text for the named-helper variant from the packaged skill files (read only; outputs outside any repository). |
| `draw_eval_sample.py` | Seeded, stratified draw of the private evaluation sample (see "Drawing the evaluation sample"). |
| `gitguard.py` | Shared check whether a folder lies inside a git work tree, for the team driver, the sample draw and the agents generator (the two runners carry the same rules in shell). A `.git` entry in a parent counts as inside; a git failure other than "not a git repository" (dubious ownership, a broken config) counts as unknown and is refused like inside. |
| `grade_blind.py [--results DIR]` | Extracts each run's top structure, computes InChIKey (RDKit), compares to ground truth → `SOLVED_TOP1` / `CORRECT_RANK_n` / `WRONG` / `NO_RESULT`. Writes `scorecard.tsv`. |

## Requirements

- `claude` CLI (headless `-p`, agent-teams) and the frontier skill installed for it
  (`ailsa skill install ailsa --target claude`). The launcher sets
  `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for the frontier skill.
- `ailsa` on `PATH` (or a `.venv/bin` in the repo root — auto-added).
- `grade_blind.py` needs **RDKit**: `pip install rdkit`.

## Configuration (env vars)

| Var | Used by | Meaning |
|-----|---------|---------|
| `CASE_DATA_DIR` | batch | **required** — dir holding the `CASE<name>/` dataset folders |
| `CASE_RESULTS_DIR` | all | results root (default: `$XDG_STATE_HOME/ailsa-bench`, else `~/.local/state/ailsa-bench`). Never inside a repository: the runner refuses a git work tree. |
| `CLAUDE_BIN` | run | claude binary (default: `claude` on PATH); an installed Claude Code >= 2.1.280 (Opus 5.5). Pin it for comparability within a series. |
| `CASE_PROJECT_DIR` | run | ailsa repo root for `.venv/bin` (default: this repo) |
| `CLAUDE_MODEL` | batch, run | **required** — model id, e.g. `claude-opus-5-5` (verified on the compute host). No default: an unattributable benchmark is worthless, and the old `claude-opus-4-8` default silently outlived its session default. Every `meta.json` records it with `claude_bin` and `claude_version`; the batch refuses a results root that already holds runs of another model, or of none (every folder from before model recording). |
| `CASE_GROUNDTRUTH` | grade | **required for grading** — TSV path (see below); never committed |
| `CASE_ANSWERKEY_PATHS` | batch | optional `:`-separated files/dirs to hard-lock during the batch |
| `CASE_STASH_DIR` | batch | where locked-out paths are stashed (default `~/.case-uat-stash`) |
| `CASE_RUN_TIME_LIMIT_S` | team | time limit of the one interactive attempt in seconds (default 9000) |
| `CASE_AGENTS_FILE` | run | optional `--agents` JSON; turns the headless run into the named-helper variant, where the specialists can message each other by name. A path that is not a readable file is refused; its sha256 is recorded in `meta.json` (`agents_sha256`) |
| `CASE_HEADLESS_FENCE_FILE` | run | optional text file that replaces the headless-execution paragraph of the system-prompt fence (named-helper variant). A path that is not a readable file is refused; its sha256 is recorded in `meta.json` (`fence_sha256`) |
| `CASE_RUN_MAX_ATTEMPTS` / `CASE_RUN_CALL_TIMEOUT` / `CASE_RUN_DEADLINE_S` | run | resume-loop bounds (defaults 8 / 3600 / 9000) |

The answer key is not on the compute host, so `CASE_ANSWERKEY_PATHS` stashes nothing there today; blindness rests on the key being absent.

## Interactive team runs

The decided route for unattended team runs (Phase 107 spike) is an interactive Claude Code
session driven by `team_driver.py`, because teammates exist only in interactive sessions. For
each case the driver:

- starts `blind_case_team.sh` in its own detached tmux session (one per case);
- answers the workspace-trust dialog if one appears (none appeared with the bypass-permissions
  launch plus `--add-dir`);
- decides that the run is complete from the run record, not from the screen, then types `/exit`;
- types a nudge when a run stalls, starting with the prefix `[ailsa-driver]`. Nudges have an
  operational cap (`--max-nudges`), but a nudged run still fails the evaluation gate;
- detects a stall by the executable of the running process, not by command-line text, so a tool
  that merely mentions the harness does not count as activity;
- falls back to a forced exit when `/exit` is not honoured, and afterwards sweeps leftover
  processes by the run's own path, never by process name alone;
- writes `driver.json`, `mechanics.json` and `mechanics.md` next to the run.

Every `driver.json` carries the terminal marker (`terminal`, `end_reason`), also for cases that
ended without a run. A case with `meta.json` or a terminal `driver.json` is skipped on a re-run.

```bash
export CASE_DATA_DIR=<datasets> CLAUDE_MODEL=claude-opus-5-5 CLAUDE_BIN=<absolute path of the pinned binary>
python tests/case-benchmark/team_driver.py caseA caseB -k 1 --mode full --results <results folder outside any repository>
```

Headless runs (the runner above, including the named-helper variant) write `postcheck.json` after
the run, also with the terminal marker, also when the runner refused to start, and
`mechanics.json`. Under the quota watchdog the route is chosen with `--route headless|team|named-helpers`
([scripts/README.md](../../scripts/README.md)). The mechanics report and its gate are described in
[docs/RUN-RECORD.md](../../docs/RUN-RECORD.md#mechanics-report).

## Drawing the evaluation sample

```bash
python tests/case-benchmark/draw_eval_sample.py --index <index.tsv> \
    --scorecard <label>=<scorecard.tsv> --exclude-logcheck <logcheck.md> \
    --sample-seed <seed> --spike-seed <seed> --out <private folder>
python tests/case-benchmark/draw_eval_sample.py --check <private folder>   # aggregates only
```

The outputs (sample, spike list, seed, draw log) go to a private folder outside any repository
and outside the compute host's shared areas; `--out` must be empty and outside any git work tree.
The procedure is described in [docs/BENCHMARK.md](../../docs/BENCHMARK.md#evaluation-sample-from-phase-107).

### Ground-truth TSV (`CASE_GROUNDTRUTH`)

Tab-separated, header row; needs at least a case column (`case` or
`case_folder`) and an `inchikey` column; optional `name`:

```
case	inchikey	name
CASE1	AAAAAAAAAAAAAA-BBBBBBBBBB-C	<trivial name>
```

(The row above is a format placeholder, not a real mapping.) Keep this file
**outside the repo** — it is the answer key.

## Typical run

```bash
export CASE_DATA_DIR=/path/to/datasets
export CLAUDE_MODEL=claude-opus-5                   # required, no default
export CASE_GROUNDTRUTH=/path/to/truth.tsv          # for grading, kept private
export CASE_ANSWERKEY_PATHS=$CASE_GROUNDTRUTH       # optional hard lockout

python tests/case-benchmark/blind_case_batch.py --all -k 3 --mode full
python tests/case-benchmark/grade_blind.py         # after the batch restores truth
```

Each case's run record lives in `<results>/<CASE>/ailsa-runs/<run>/` (manifest, event log,
renderings, transcripts). `<results>/<CASE>/analysis/final_results.md` is a copy of the rendered
result, made only when the run declared a result; a run that stopped without one leaves no copy.

`meta.json` also records why the launcher stopped (`launcher_reason`, `signal`, `exit_code`,
`launcher_rc`). A case stopped by a signal (a watchdog quota abort, for example) is neither done
nor exhausted: the watchdog skips it and names it as aborted. It cannot simply be run again in the
same results folder: its record in `<results>/<CASE>/ailsa-runs/` makes the launcher's blind check
refuse a second run of the same data there. Re-run aborted cases in a fresh results folder.

Results stay outside the repository — run outputs, the record folders, `CASE-PROGRESS.md`,
`scorecard.tsv` (blind-sensitive) are never committed. The old in-repo default
`tests/case-benchmark/results/` stays gitignored for folders from earlier series.
