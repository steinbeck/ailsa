# Phase 107: Evaluation bench and team-mode spike - Research

**Researched:** 2026-11-28
**Domain:** Claude Code team mechanics (headless vs. driven interactive), run-record analytics, host-parity fingerprinting, private stratified benchmark sampling
**Confidence:** MEDIUM-HIGH (mechanics, parity and sample procedure measured here; whether named helpers message each other in `claude -p`, and whether a pre-trusted parent folder suppresses the trust dialog, are NOT yet observed and are the spike's job)

> Public-repository rule: this file is committed to a PUBLIC repository. It contains file formats, counts and procedures only. No compound identity, no dataset-to-answer mapping and no per-dataset solved/rank information appears here, and none may be added by the planner.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Comparison baseline (owner, 2026-11-28)**
- **D-01:** No re-run of the old skill, neither faithful (old package, old database state) nor with
  today's tools, and not later in Phase 110 either. The owner's goal: AILSA must succeed; if the new
  skill does well with current program versions (and the new web interface), no comparison with an
  old version is needed.
- **D-02:** The ~25 blind datasets remain the measuring instrument for the new skill: every later
  skill change is measured on this sample to see whether it helps or harms.
- **D-03:** The existing results of the closed benchmark (Opus 5, paper skill, headless
  hub-and-spoke, without statistical detection) are recorded per sample dataset only as orientation
  ("did the old benchmark solve it, at which rank"). They cost nothing and are not an acceptance
  criterion. This satisfies EVAL-01's "with the old configuration's result for each".
- **D-04:** What "good" means for the new skill is defined in Phase 110's discussion; Phase 110's
  roadmap wording ("at least as good as the measured configuration") is to be reworded there, not in
  this phase.

**Team spike (owner, 2026-11-28)**
- **D-05:** Try both routes named in TEAM-01, the headless one only briefly:
  (a) headless `claude -p` with named helpers that message each other — one or two targeted runs
  with explicit instructions for named subagents and direct messages (in Phase 106.2 a headless run
  with the teams flag fell back to hub-and-spoke, but named helpers were never tried on purpose);
  (b) an interactive Claude Code session started and driven by an agent through a terminal
  multiplexer (tmux), which formed a real team with direct specialist messages in Phase 106.2 —
  the main effort goes here, including batch operation (start, completion detection from the run
  record, clean exit, no permission prompts, no orphaned processes).
- **D-06:** Test the current Claude Code release alongside the pinned 2.1.332. Switch only if the
  newer version brings the team functions (team creation/tasks, absent in 2.1.332) or runs more
  stably. The chosen version is then pinned for all following phases (108–110) and documented
  (`docs/BENCHMARK.md`, Sheldon binary path, runner `CLAUDE_BIN`).
- **D-07:** A route counts as fit only if it passes 3 of 3 runs on three small blind datasets that
  are NOT in the evaluation sample: each run finishes without any human input, ends with a declared
  result or a cleanly closed record, does not stall, and shows direct messages between specialists
  in its record. Reason: the sample later runs ~25 datasets unattended; a route that fails one in
  three would lose about eight of them.
- **D-08:** If no route meets D-07, the phase stops with the spike data and a prepared decision for
  the owner. No silent fallback to hub-and-spoke.

### Claude's Discretion
- **Sample selection (EVAL-01):** random draw with a fixed, recorded seed; stratified by molecular
  size (heavy-atom count from the dataset's molecular formula, so no answer key is needed for the
  strata); blind datasets only (every dataset known to be non-blind is excluded); solved and
  unsolved by the old benchmark roughly half and half (paired measurement, so the base rate matters
  less than seeing changes in both directions); large molecules adequately represented (they are
  the system's known limit). The sample list, seed, strata and orientation results are stored
  privately, never in the repository and never on Sheldon together with answers.
- **Mechanics report (EVAL-02):** generated automatically from the run record (manifest, event log,
  copied transcripts), no model judging: team formed (distinct agent ids, spawns), messages between
  specialists (sender → receiver), tool outputs usable or not by fixed rules (tool errors, empty
  results, `warning.raised`, solver outcomes), runtime, tokens (from transcript usage), attempts and
  resumes, Claude Code version, model per agent. One report per run plus one table across the
  sample. There are no old-skill runs to cover (D-01).
- **Parity check (EVAL-03):** what exactly is compared (reference DB schema and contents check,
  fragment DB presence, LSD version, Claude Code version, package version/commit, key library
  versions) and how it fails loudly (non-zero exit, named difference); reuse of the environment
  probe from Phase 106.1.
- Spike datasets (D-07): which three small blind datasets; quota budget for the spike within the
  standing watchdog ceiling.

### Deferred Ideas (OUT OF SCOPE)
- Rewording Phase 110's goal and success criteria (no old-vs-new comparison; define "good") — in Phase 110's discussion (D-04).
- Reviewed, not folded: `2026-11-27-ailsa-status-db-relative-path.md` (Phase 108), `2026-11-24-2d-picker-indexerror-on-empty-spectrum.md` (Phase 108), `2026-06-25-…-regiochemistry-enumeration-gap.md` (unrelated).
- Not in this phase: reworking the workflow on the chosen route (Phase 109), repairing the toolchain (Phase 108), measuring the new skill on the sample (Phase 110).

**Folded todo (in scope):** `.planning/todos/pending/2026-11-28-team-run-recording-gap.md` — Gap A (`tool.invoked` and other tool-written events carry no agent id) and Gap B (team formed without team-creation tools).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| EVAL-01 | Fixed sample of ~25 blind datasets, stratified by heavy-atom count, solved/unsolved mix, recorded privately with the old configuration's result | Section "EVAL-01: sample mechanics" — file formats, pool size by stratum, exclusion lists, seeded draw procedure, private output location |
| EVAL-02 | Every evaluation run produces a mechanics report (team formed, messages, tool outputs usable, runtime, tokens) | Section "EVAL-02: mechanics report" — field-by-field derivability from the existing record, the one recording gap, module/CLI placement |
| EVAL-03 | Parity check Mac vs compute host (reference DB schema, fragment DB, LSD version, Claude Code version), loud failure | Section "EVAL-03: parity check" — fingerprint design with measured costs, concrete differences already present today |
| TEAM-01 | Spike decides the route for unattended team runs; mechanics report shows real specialist messages in an unattended run | Sections "Claude Code team mechanics" and "The two routes" — documented behaviour, driver design, decision rule from D-07/D-08 |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

Extracted directives the planner must keep:
- **Test/lint commands:** `pytest`, `mypy src/ailsa` (strict), `ruff check src tests`. Interpreter on this machine: `$HOME/.venvs/ailsa/bin/python -m pytest …`. Baseline recorded in 106.2: ruff 268, mypy 121 errors in 33 files (pre-existing) — new files must add none.
- **No skill/operational instructions in repo `CLAUDE.md`.** CASE workflow text lives in `src/ailsa/skills/ailsa/`; `tests/test_skill_frontier.py` and `tests/test_skill_files_unchanged.py` guard those files (regenerate `tests/skill_files.sha256` in the same commit as any text change). Phase 107 should avoid editing skill text (spike uses overrides, see Route (a)); text rework is Phase 109.
- **Public repo, no compound identities** in any tracked file; **never name the vendor** of the COCONUT predicted shifts.
- **Compute-host rule (global):** nothing longer than ~1 minute on Laptop/vitus/caffeine; all runs on Sheldon; code to Sheldon by git bundle + fast-forward, never push; answer key never on Sheldon; grading on vitus. Subagents never push. Long Sheldon processes: no orphans (`pgrep` after each run), run watcher loops on Sheldon or in a herdr pane, not a foreground wait.
- **Watchdog:** standing 7-day ceiling 30 %; the spike's quota must fit under it.
- The run-folder is evidence: do not write analysis files into a finished run folder (`ailsa run verify` flags unregistered files).

## Summary

**The "current release" is the pinned release.** `npm view @anthropic-ai/claude-code dist-tags` returns `latest = next = 2.1.332` (published 2026-11-24), `stable = 2.1.326`; the changelog's newest entry is 2.1.332. [VERIFIED: npm registry, 2026-11-28] So D-06's version A/B test has nothing to compare today; the plan should make "re-check dist-tags at execution start, test any newer release on the same spike runs, otherwise record 'no newer release' and pin 2.1.332" a first task. The release cadence is roughly one version per weekday, so a newer one is likely by execution time.

**Gap B is mostly explained by documentation, not by a missing release.** The current agent-teams, tools-reference, hooks, CLI and settings pages contain no `TeamCreate`/`TeamDelete` at all (0 hits in each, fetched this session). Teams form when the lead calls the `Agent` tool with a `name` while `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, in an interactive session. The task tools (`TaskCreate/Get/List/Update`) are provided by default only on Opus 4.7, Sonnet 4.6, Haiku 4.5 and earlier; on newer models (Sonnet 5.5, Opus 5.x) they are absent unless `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` (v2.1.233+) or `--allowedTools TaskCreate` is set. [CITED: code.claude.com/docs/en/tools-reference, /agent-teams, /env-vars] The skill's `TeamCreate` + `Task(team_name)` procedure is therefore written against an API that is not documented now; the observed behaviour (direct named spawns) is the documented one. Phase 109 must rewrite the team step; Phase 107 only has to decide the route and, if tasks are wanted, set the env var in the launcher.

**Route (a) has a concrete, checkable blocker in our own files.** None of the four specialist agent files lists `SendMessage` in its `tools:` frontmatter (verified: `src/ailsa/skills/ailsa/agents/ailsa-*.md`). Claude Code adds `SendMessage` automatically only to *in-process teammates*; for ordinary named subagents (what `claude -p` produces) the tool must be in their tool list, and the "roster" of addressable peers appears only when the subagent has `SendMessage`. [CITED: code.claude.com/docs/en/agent-teams "Use subagent definitions for teammates", /sub-agents "What loads at startup"] This probably explains the 106.2-10 observation that "specialists could not send messages". A fair headless test therefore needs agents that carry `SendMessage`, supplied for the spike without touching skill files via `claude -p --agents <json-file>` (file form needs v2.1.281+; present in 2.1.332).

**Route (b) already works; what is missing is the unattended wrapper.** The launcher in interactive mode waits for the TUI process and nothing ends the TUI after the coordinator closes the record (the 106.2 runs ended because an agent typed `/exit` in tmux). Missing pieces, all small: (1) a driver that watches `finished.json` and then types `/exit` (with SIGTERM fallback), (2) a stall nudge (the interactive route has no resume loop; `--resume-attempts` is headless-only), (3) pre-accepted first-run dialogs (workspace trust; bypass-mode acceptance already set on Sheldon), (4) watchdog support for interactive launchers (its launcher regex only matches `--headless --blind`), (5) a runner variant (`blind_case_run.sh` hard-codes `--headless` and a "never wait" fence that is wrong for a team).

**Measured facts that shape the plan:** `tool.invoked` events cannot be reliably attributed after the fact — a text join against the neighbouring `tool.shell` events matched only 15 of 26 in each of the two team runs (the rest use shell variables or multi-step scripts), so Gap A needs a recording fix, not just a report-time heuristic. The reference DB is byte-identical on vitus and Sheldon today (same DDL hash, same sampled-row checksums, same counts); the parity check would nevertheless fail today on LSD version (3.4.9 vs 3.5.3), fragment-DB presence (present vs absent) and RDKit patch level (2026.03.5 vs 2026.03.3), and it should warn that the statistical-detection table is empty on both hosts.

**Primary recommendation:** Build, in this order, (1) `ailsa.record.mechanics` + `ailsa run mechanics` (pure read of finished run folders; tokens from copied transcripts, deduplicated by message id), (2) `ailsa parity` (fast fingerprint, exit codes 0/1/2), (3) the private sample draw script + private sample files, (4) the tmux driver and runner variant, then run the spike: route (b) 3 of 3 with Sonnet first, one confirmation run with the benchmark model, route (a) as one or two `--agents`-override runs; decide per D-07/D-08.

## Architectural Responsibility Map

This is a CLI/Python-package and remote-host-orchestration phase, not a web tier system. Tiers are mapped to the actual components.

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Mechanics report (per run, per sample) | Package: pure read-only analytics (`src/ailsa/record/mechanics.py`) | CLI (`ailsa run mechanics`) | Same stdlib-only, pure-function pattern as `fold.py`; reads event log, manifest, copied transcripts; must run on vitus in seconds |
| Agent attribution of tool events (Gap A) | Hook layer (`record/hook.py`, `hooksettings.py`) | Tool recorder (`toolrec.py`), fold | Only the hook sees `agent_id`; the tool process sees only its environment |
| Parity fingerprint + comparison | Package (`src/ailsa/record/parity.py`, reuses `env.py` probes) | CLI (`ailsa parity`), ssh helper (`record/remote.py::_ssh`) | Probe runs on each host; comparison runs on the Mac and fails loudly |
| Unattended interactive run (start, detect done, exit, nudge, cleanup) | Driver script on the compute host (shell/Python under `tests/case-benchmark/`) | Launcher (`record/launcher.py`), tmux | The launcher owns the harness child but not the pty; the driver owns the pty |
| Quota/abort of interactive runs | `scripts/uat_watchdog.py` (runs on vitus, acts on Sheldon over ssh) | Runner's `launcher.pid` convention | Existing abort is regex-bound to headless launchers |
| Sample selection and old-result orientation | Maintainer machine only (private files) | — | Needs the answer-bearing scorecards; output must stay off Sheldon and out of the repo |
| Grading | vitus (RDKit), unchanged | — | Existing `grade_blind.py` |
| Claude Code version pin | Sheldon binary path + runner `CLAUDE_BIN` + `docs/BENCHMARK.md` | Parity check (reports the version) | D-06 |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python stdlib (`json`, `sqlite3`, `hashlib`, `subprocess`, `pathlib`) | 3.12 (Sheldon venv 3.12.12) | mechanics, parity, draw script | `record/` is deliberately stdlib-only at module level (see `env.py`, `fold.py` docstrings) |
| click | already a dependency | `ailsa run mechanics`, `ailsa parity` | Existing CLI framework; `--format text|json` convention (`cli/run.py::_FORMAT`) |
| pytest | already configured | tests | `$HOME/.venvs/ailsa/bin/python -m pytest` |
| Claude Code | 2.1.332 (pinned; also `latest`/`next` on npm today) | harness | D-06; `~/opt/claude-2.1.332/claude` on Sheldon |
| tmux | 3.6 on Sheldon (`tmux -V`) | pty for the interactive route | Used in 106.2-10/-11 and the slash check |
| RDKit | 2026.03.x | heavy-atom check only if needed; grading unchanged | Already installed (vitus 2026.03.5, Sheldon 2026.03.3) |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `importlib.metadata` (stdlib) | — | key library versions for parity | rdkit, numpy, pydantic, click, and the `ailsa` distribution |
| `git rev-parse HEAD:src/ailsa` | git | code identity for parity | Tree hash is equal on vitus HEAD and Sheldon main checkout today although their commits differ (docs-only commits) [VERIFIED: measured] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| tmux driver (route b) | `claude --bg` background session + `claude agents --json` / `claude stop <id>` | Documented, scriptable, no pty needed, "interactive session that runs unattended" [CITED: code.claude.com/docs/en/agent-view]. Whether it forms teammates and whether our `--settings` hook file and env reach the supervised process is undocumented. Not in D-05; worth one optional probe only if tmux proves fragile. |
| Report-time attribution join | PreToolUse hook injecting `AILSA_AGENT_ID` via `updatedInput` | See Gap A; join alone matched 58 % |
| Full-file sha256 of the 4 GB DB | Fast fingerprint (DDL + counts + sampled rows) | Full hash measured at ~340 MiB/s on vitus (≈11 s warm for 3.97 GB, cold unmeasured); keep as opt-in `--deep` using the existing cache |

**Installation:** no new packages. `[VERIFIED: pyproject unchanged]` — nothing to install; slopcheck not applicable.

**Version verification:**
```bash
npm view @anthropic-ai/claude-code dist-tags --json   # latest/next 2.1.332, stable 2.1.326 (2026-11-28)
claude --version                                      # 2.1.332 on vitus and Sheldon
```

## Package Legitimacy Audit

No external packages are recommended; the phase uses the standard library and packages already in `pyproject.toml`.

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| (none new) | — | — | — | — | n/a | — |

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
                       MAINTAINER MACHINE (vitus)                              SHELDON (compute, answers never here)
 ┌───────────────────────────────────────────────┐              ┌──────────────────────────────────────────────────────┐
 │ private grading set + case index (answers)    │              │ case-data/CASE*/ (raw datasets, molecularformula.txt)│
 │   │  columns used: case, mf, experiments,     │              │                                                      │
 │   │  scorecard verdict/rank  (NOT names/keys) │  case list   │  tmux session per run                                │
 │   ▼                                           │  only ─────► │   └─ ailsa run start --interactive --blind (launcher)│
 │ draw_eval_sample.py (seed, strata)            │              │        └─ claude (pinned) + hooks.json               │
 │   │  writes PRIVATE eval-sample dir           │              │             lead + in-process teammates              │
 │   ▼                                           │              │                    │ events.jsonl / finished.json    │
 │ sample.tsv (+ seed, strata, old orientation)  │              │  driver loop ◄─────┘ (poll finished.json, heartbeat) │
 │                                               │              │   ├─ done → type "/exit" → wait → (SIGTERM fallback) │
 │ ailsa parity check --remote sheldon ──ssh────►│ fingerprint  │   ├─ stalled → type nudge text                       │
 │   (exit 0 / 1 differences / 2 unreachable)    │ ◄──────────  │   └─ always: pgrep sweep, kill tmux session          │
 │                                               │              │  launcher.pid → watchdog abort (interactive-aware)   │
 │ ailsa run mechanics --results <dir> ◄─────────┼─ fetch run folders (events, manifest, transcript copies)            │
 │   per-run JSON + Markdown, sample table       │              └──────────────────────────────────────────────────────┘
 │ grade_blind.py (answers) — separate step      │
 └───────────────────────────────────────────────┘
```

### Recommended Project Structure
```
src/ailsa/record/mechanics.py     # pure: mechanics(run_dir) -> dict; render_markdown(); sample_table()
src/ailsa/record/parity.py        # pure: fingerprint(...) -> dict; compare(a, b) -> list[Difference]
src/ailsa/cli/run.py              # + `run mechanics` command (lazy import of mechanics)
src/ailsa/cli/parity.py           # new top-level group `ailsa parity` (register in cli/main.py lazy map, like "run")
tests/case-benchmark/draw_eval_sample.py        # generic: all private inputs by argument, never committed data
tests/case-benchmark/blind_case_team.sh         # runner variant for the interactive route (or a Python driver)
tests/case-benchmark/team_driver.py             # tmux driver: start, watch, exit, nudge, sweep
tests/record/test_mechanics.py, tests/record/test_parity.py, tests/test_eval_sample.py
scripts/uat_watchdog.py                         # + interactive-launcher pattern
docs/BENCHMARK.md                               # pin + parity + sample procedure (procedure only, no data)
# PRIVATE (not in repo): ~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/{sample.tsv,seed.txt,spike.tsv,draw.log}
```

### Pattern 1: Pure fold-style analytics
**What:** `mechanics(run_dir)` reads `events.jsonl` (via `read_events`), the manifest (via `rebuild_manifest`/`fold`) and `transcript/*.jsonl`; returns a plain dict; no writes. Same contract as `fold`: deterministic, rebuildable.
**When to use:** the report and the across-sample table. Never write into the run folder (it is evidence; `verify` flags unregistered files); write to the bench results dir.
**Example (derivation rules verified on the two real team runs):**
```python
# Source: derived from src/ailsa/record/hook.py::_post_tool_use and the 106.2 team run events
COORD = {"main", "team-lead", "coordinator"}
def resolve(key, spawn_type_by_id, name_to_id):      # fold._resolve_agent semantics
    ...
for ev in events:
    if ev["type"] == "agent.message" and ev["payload"]["kind"] in ("message", "handback"):
        src = type_of(ev["payload"]["from"])    # "main" or a hex agent id -> spawn agent_type
        dst = type_of(ev["payload"]["to"])      # a NAME string ("lsd-engineer", "team-lead") or an id
        if src in SPECIALISTS and dst in SPECIALISTS and src != dst:
            direct += 1
```
Checked: this rule reproduces the recorded counts exactly (9 specialist-to-specialist messages in the proof team run, 4 in the slash-started run).

### Pattern 2: Driver owns the pty, launcher owns the child
**What:** a small Python/shell driver starts `tmux new-session -d -s <name> '<ailsa run start … --interactive …; echo $? > rc>'`, records the launcher pid into `<results>/<CASE>/launcher.pid` (the watchdog's convention), then loops on short polls of `finished.json` / `ailsa run status --format json`.
**When to use:** only the interactive route. Never a long foreground wait (global rule); the loop itself runs on Sheldon (or the batch is driven by short ssh polls).

### Anti-Patterns to Avoid
- **Judging a run's mechanics by the model's self-report.** Use hook/launcher/transcript evidence only (D-13 of 106.1, "no model judging").
- **Boolean "team formed" without its parts.** Report spawn/id/message counts and let the gate (D-07) combine them; spawn events are per turn (22 spawn events for 4 ids), so spawn count alone is meaningless.
- **Writing the sample list or old results to Sheldon or the repo.** Only the bare CASE-name list may go to Sheldon (it contains no answer information).
- **Using `claude -p` flags to "teach" the coordinator to wait.** The existing runner fence ("never background a teammate and end your turn") is correct for hub-and-spoke and wrong for a team; the interactive variant needs its own fence text (Phase 109 owns the final wording).
- **Editing guarded skill files in this phase** (hash guard tests) — use `--agents` / env overrides for the spike.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Run-record reading, integrity | A new log parser | `ailsa.record.log.read_events`, `fold.fold/rebuild_manifest` | Hash chain, torn-line handling, after-finish events already solved |
| Environment probing | New LSD/outlsd/DB/Claude probes | `ailsa.record.env` (`probe_lsd`, `probe_outlsd`, `ailsa_version_info`, `database_info`, `harness_version`, `command_skill_files`, `skill_file_hashes`) | Existing 5 s timeouts, soft-fail, home-relative paths |
| ssh calls | `subprocess.run(["ssh", …])` strings | `ailsa.record.remote._ssh` / `validate_alias` | Alias validation, timeouts, `RemoteUnreachable` |
| Claude Code transcript model reading | New JSONL walker for models | `ailsa.record.transcript.models_from_transcript` pattern (extend for usage) | Same file layout (`transcript/<session>.jsonl`, `transcript/subagents/agent-*.jsonl`) |
| Completion detection | Parsing `CASE-PROGRESS.md` or screen scraping | `finished.json` (written by `run close`) or `run.finished` in the event log; `fold` state `result_declared` | Single source of truth; `launcher._run_is_settled` already encodes "closed or valid current declaration" |
| Stratified sampling statistics | Custom RNG tricks | `random.Random(seed)` over a sorted candidate list, stratum by stratum | Deterministic across Python 3.x for `sample`/`shuffle` on a sorted list; record Python version too |
| Orphan cleanup | `pkill -f claude` | Launcher's `_descendants`/`_terminate` + `launcher.pid` + the watchdog's exact-pattern rules | The host is shared; the owner runs other Claude sessions there |
| Schema/DDL comparison | Row-by-row diff of the 4 GB DB | DDL hash + `PRAGMA user_version` + `schema_meta` + counts + sampled rowid windows | Whole-file hash is the only thing slower; see parity section |

**Key insight:** every input the phase needs (events, transcripts, env probe, ssh helper, finished marker) already exists; the new code is read-only analytics and a thin wrapper, so the risk is in the unattended-run mechanics, not in the code volume.

## Claude Code team mechanics (question 1)

**Version facts.** Installed here and on Sheldon: 2.1.332 (`claude --version`; Sheldon `~/opt/claude-2.1.332/claude` and `~/.local/bin/claude -> ~/.local/share/claude/versions/2.1.332`). npm dist-tags 2026-11-28: latest 2.1.332, next 2.1.332, stable 2.1.326; 2.1.331 published 2026-11-23, 2.1.332 on 2026-11-24. The changelog's top entry is 2.1.332 and lists no team change (only remote-control, subagent/headless fixes, a new `PreSkillShellCommand` hook). [VERIFIED: npm registry; CITED: raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md, truncated read of the top]

**What the docs say (current pages, all fetched 2026-11-28):**
- Teams are experimental, enabled with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` (env or `settings.json` `env`); a subagent the lead names via the `Agent` tool `name` parameter launches as a teammate while the flag is on, **in an interactive session only**. "In non-interactive mode with the `-p` flag … Claude doesn't spawn teammates, and a subagent that Claude names runs as an ordinary subagent even with agent teams enabled." [CITED: /agent-teams "Enable agent teams"]
- Teammates message each other by name with `SendMessage`; mailboxes are JSON files under `~/.claude/teams/{team}/inboxes/{agent}.json`; a message counts as sent only when the mailbox write succeeds; team config is removed when the session ends, `~/.claude/tasks/{team}/` stays. [CITED: /agent-teams "Architecture"]
- `SendMessage` itself "doesn't require agent teams to be enabled"; named subagents can be messaged/resumed by name; "A subagent that has the `SendMessage` tool can send that message too." [CITED: /sub-agents "Resume subagents"]. Whether two *concurrently running* named background subagents in `-p` can message each other is not stated. [UNVERIFIED: route (a) spike question]
- `-p` stays open for background subagents until they finish or a 10-minute idle ceiling: `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` (default 600000, `0` = no ceiling; v2.1.182+). LSD rounds can exceed 10 min; also `BASH_DEFAULT_TIMEOUT_MS`. [CITED: /headless "Background tasks at exit", /env-vars]
- Teammates start in the lead's permission mode including `bypassPermissions` (what `--dangerously-skip-permissions` turns on); you cannot set per-teammate modes. [CITED: /agent-teams "Permissions"] Hooks (`PreToolUse`, `PostToolUse`, `SubagentStart/Stop`) fire inside teammates with `agent_id`; `TeammateIdle`, `TaskCreated`, `TaskCompleted` (carry `agent_id`, v2.1.290+) are available but not subscribed by our `hooksettings.py`. [CITED: /hooks]
- Task tools: only on Opus 4.7/Sonnet 4.6/Haiku 4.5 and earlier by default (v2.1.268+); on newer models need `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` (v2.1.233+) or `--allowedTools TaskCreate`; always present in `--bg` and cloud sessions. [CITED: /tools-reference "Task tool availability", /env-vars]
- `TeamCreate`/`TeamDelete`: 0 occurrences in agent-teams, tools-reference, hooks, cli-reference, settings-reference pages. They are not a current documented tool. [VERIFIED: grep of fetched pages] (negative claim; consistent with the observed absence in 2.1.331 and 2.1.332)
- Other relevant documented flags: `--teammate-mode in-process|auto|tmux|iterm2` (experimental, not in `--help`), `--agents <json|file>` (file form with `--print`, v2.1.281+), `--bg` (session under a supervisor; `claude agents --json --all` for state, `claude stop <id>`), `skipDangerousModePermissionPrompt` (user settings), workspace trust: trust of "a parent directory whose trust extends to it" counts, or set `projects["<path>"].hasTrustDialogAccepted` in `~/.claude.json`. [CITED: /cli-reference, /settings-reference, /permissions, /agent-view]
- `CLAUDE_CODE_EXIT_AFTER_STOP_DELAY` (ms of idle before auto-exit, "for SDK mode") exists but a team lead is idle while waiting for teammates, so it would end a run prematurely; do not use without a spike test. [CITED: /env-vars; the risk is inference]

**Changes between 2.1.332 and "current":** none (same version). `--permission-mode`/`--dangerously-skip-permissions` semantics are as documented above for 2.1.332; the 2.1.332 changelog entries about headless/`claude -p` concern fixes (fork Agent call reporting, Code Mode, resume), none about teams or exit codes. State plainly: the question is answered for today; it must be re-asked at execution time.

**Observed, 2.1.331/2.1.332 in our own runs:** 2.1.331 interactive frontier run (2026-11-24): flag env empty, named background subagents, 18 `SendMessage` calls, no teammates. [VERIFIED: 106.2 research, transcript read] 2.1.332 interactive with flag + `--teammate-mode in-process`: 4 in-process teammates, 46 messages (9 specialist-to-specialist) and, slash-started, 43 messages (4 specialist-to-specialist), no permission waits. [VERIFIED: 106.2-11-SUMMARY, 106.2-SLASH-CHECK, and re-derived from the events in this session] 2.1.332 headless: no team, hub-and-spoke. [VERIFIED: 106.2-10-SUMMARY]

## The two routes as built in 106.2 (question 2)

**Headless run (106.2-10).** `headless_start.sh` on Sheldon: `PATH` with the pinned binary, `AILSA_WORKSPACE`, `LUCY_DATABASE`, `nice -n 10 ailsa run start <dataset> --skill ailsa --headless --model sonnet --formula … --class public … --time-limit 3600 --resume-attempts 2 --deadline 5400 --format json`. Launcher sets `AILSA_RUN_DIR`, `AILSA_REQUIRE_RUN`, hooks via `--settings <run>/hooks.json`, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for the frontier skill (`launcher.py:168/319`), and runs `claude -p <prompt> --model … --settings … --add-dir <dataset> --dangerously-skip-permissions`. Ended by itself (exit 0, 553.6 s); the runner chain adds `--blind --no-views --append-system-prompt <fence> --harness-bin $CLAUDE_BIN` and `launcher.pid`. [VERIFIED: `launcher.py:62-101`, `blind_case_run.sh:114-122`, Sheldon scripts read]

**Interactive tmux runs (106.2-11, slash check).** `team_start.sh` on Sheldon: `ailsa run start <dataset> --skill ailsa --interactive --model sonnet … --time-limit 5400 -- --teammate-mode in-process` inside a detached tmux window (`tmux new-session -d -s ailsa-proof-team -x 200 -y 50`) with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`; the workspace-trust dialog was answered with `tmux send-keys Enter`; progress read with `tmux capture-pane` and `ailsa run status`; the session was ended by a typed `/exit`; the exit code went to `team.rc`. The slash check typed `/ailsa:case <dataset> <formula>` into a plain `claude --model sonnet --teammate-mode in-process --dangerously-skip-permissions` session (no trust dialog, no permission prompt), then `/exit`. Helper files on Sheldon under `/mnt/raid_drive/chris/ailsa-106.2/` (read only here): `team_start.sh`, `headless_start.sh`, `headless2_start.sh`, `pb.sh` (benchmark-chain run), `fp.py`/`fpsh.sh` (dataset fingerprint + per-file sha256 before/after), `record_check.py` (per-type counts, per-agent counts, model sources, ordering checks), `gate_pf.sh`, `upd.sh`. [VERIFIED: ssh read-only]

**What the launcher supports today (`launcher.py`, `cli/run.py:479-628`).**
- `--interactive` (`--headless/--interactive`), `--harness-bin`, `--time-limit` (per attempt, default 3600), `--deadline` (all attempts), `--resume-attempts` (**rejected unless headless**, `launcher.py:206`), `-- <extra harness args>`.
- Interactive child inherits the terminal (no new session); the launcher ignores SIGINT there; on time limit/SIGTERM `_terminate` signals the harness and its descendants (collected via `ps` first), SIGKILL after `KILL_GRACE_S`. Transcripts are copied, run closed (`_close_quietly`) and rendered in `finally`. [VERIFIED: code read]
- `_run_is_settled` (closed, or a valid non-stale declaration) exists but is used only to stop the headless resume loop.

**What is missing for unattended interactive batches** (all verified as absent by reading code and scripts):
1. **End of session.** Nothing ends the TUI once the coordinator has finalized and closed the record. Needed: driver polls `finished.json` (or `run.finished`), waits a short grace for the lead to stop writing, types `/exit` into the pane, waits for the launcher (which then copies transcripts and renders), falls back to SIGTERM of the launcher after a bound, then verifies no process of the run survives. Alternative inside the launcher (`--exit-when-finished`): poll the run folder during `proc.wait` and then `_terminate`; it avoids tmux key-sending but ends with SIGTERM instead of a clean `/exit` (SessionEnd hook timeout is already raised to 15 s by `CLAUDE_CODE_SESSIONEND_HOOKS_TIMEOUT_MS`). Recommend the driver + `/exit` (proven path) and the launcher flag only as fallback. [ASSUMED: SIGTERM leaves transcripts and SessionEnd consistent; test in spike]
2. **Stall handling.** A headless run is resumed with `RESUME_NUDGE`; an interactive lead that goes idle waiting for a message nobody sends stays idle forever. Needed: stall detector (no new event and no heartbeat advance for N minutes → `tmux send-keys` a nudge text like `RESUME_NUDGE`, bounded number of nudges, then give up and close with reason). `ailsa run status --format json` exposes `heartbeat_utc`, `state`, `final`; `fold.NO_HEARTBEAT_AFTER_S = 900` is the existing "inferred stopped" threshold.
3. **First-run dialogs.** Workspace trust appears once per new folder in interactive mode and hooks only run after acceptance. Documented fix: trust a parent folder (trust "extends" to children) or set `projects["<path>"].hasTrustDialogAccepted` in `~/.claude.json`. `skipDangerousModePermissionPrompt` is already set in Sheldon's `~/.claude/settings.json` (grep count 1). Whether trusting the per-case results root (outside any repo, e.g. `/mnt/raid_drive/chris/<bench-root>`) suppresses the dialog for `<root>/CASE*/ailsa-runs/<id>/agent` must be observed (route (b) run 1). [CITED: /permissions; behaviour ASSUMED]
4. **No permission prompts.** Already true in all 106.2 interactive runs (permission waits 0; teammates inherit bypass mode [CITED]). The record proves it per run: `human.waiting` count (`hook_counts.permission_waits`).
5. **Orphans.** After `/exit` the in-process teammates die with the process; LSD/outlsd children and the tmux session are the residue. Driver epilogue: `tmux kill-session -t <name>`, then check by exact pattern (run id / `--settings <run>/hooks.json`, as the watchdog does) that no `claude`, `LSD`, `outlsd`, `ailsa run start` of this run survives; log the check result into the batch summary. Never `pkill -f claude`.
6. **Watchdog.** `uat_watchdog.py` stops only launchers whose pid is in `<root>/CASE*/launcher.pid`, whose args match `LAUNCHER = "ailsa run start .* --skill ailsa --headless --blind"`, and kills harnesses only with their own process group (`os.getpgid(pid) == pid`). An interactive harness shares the pane's foreground group, so (a) the regex must also accept `--interactive`, (b) the harness kill must fall back to the descendant tree for interactive launchers, (c) the driver must write `launcher.pid` for the `ailsa run start` process inside the pane. The tests load the predicates (`tests/test_benchmark_scripts.py`); extend them. [VERIFIED: `scripts/uat_watchdog.py:405-505`]
7. **Runner variant.** `blind_case_run.sh` hard-codes `--headless`, `--resume-attempts`, and a fence that says "HEADLESS EXECUTION … never background a teammate". The interactive variant needs `--interactive`, `-- --teammate-mode in-process`, no resume attempts, and a fence without the headless paragraph (final wording is Phase 109's; the spike may use a minimal one). It must keep: `--blind`, `--no-views`, `--harness-bin $CLAUDE_BIN`, results root outside any repo, `meta.json` incl. `claude_version`. Also known: the runner only accepts `molecular-formula.txt` / `molecularformula.txt` (the public example's `Molecular-Formula.txt` fails); the benchmark datasets use `molecularformula.txt` (verified).
8. **Completion criterion for D-07** (all derivable from the record, no model judging): `finished.json` exists AND (`final.valid` with `outcome` declared OR `run.finished` with a closure reason) AND `hook_counts.permission_waits == 0` AND `human_messages == 0` AND no nudge beyond the allowed bound AND ≥1 specialist-to-specialist message (mechanics report) AND `ailsa run verify` clean AND no leftover process. "Does not stall" = no gap above the stall threshold that required a human; nudges sent by the driver are machine input and must be counted and capped (propose ≤2 per run, reported).

**Route (a) design (headless, briefly, D-05a).** One or two targeted runs on the same small datasets:
- `claude -p … --agents <spike-agents.json>` where the JSON redefines the four specialists with `tools` including `SendMessage` (spike-only file under the private/scratch area; skill files untouched) and the prompt tells the coordinator to spawn them as **named background** `Agent` calls and to have the LSD engineer and the devil's advocate message each other by name; set `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` and a raised `BASH_DEFAULT_TIMEOUT_MS`.
- Success evidence is the same record criterion (specialist-to-specialist `agent.message` events from the `SendMessage` PostToolUse hook). A negative result is informative: it settles whether named helpers can message each other in `-p` (docs are silent).
- Caveat: with `--agents` the session's subagent definitions differ from the installed `ailsa-*` agents (their long instructions live in the markdown bodies). Pass the real bodies in the JSON (`prompt` field) generated from the packaged files, or the test measures a different workflow. [ASSUMED: field names per /sub-agents "CLI-defined subagents"; confirm against that page in the first task]

## EVAL-02: mechanics report (question 3)

Derivability from the record as it is today (event types and payloads read from `hook.py`, `launcher.py`, `fold.py`, `transcript.py`, `toolrec.py`; counts re-derived on the two real team runs):

| Required field | Source | Derivable without judging? | Notes |
|---|---|---|---|
| Team formed | `agent.spawned` (agent_id, agent_type; one per turn), `agent.message` kind `task` (name, agent_id), `spans.agent` | Yes | Report parts, not one boolean: distinct specialist ids, named spawns, spawn events, concurrent agent spans. Spawn events repeat per turn (22 events for 4 ids). |
| Specialist-to-specialist messages (sender → receiver) | `agent.message` (`from` = `main` or hex agent id; `to` = a name string or id) resolved with `fold._resolve_agent` tables | Yes | Matrix sender×receiver. Coordinator aliases `main`, `team-lead`, `coordinator`. Reproduces 9 and 4 in the two team runs. Records a send (PostToolUse of `SendMessage`), not a receipt; Claude Code reports "sent" only after the mailbox write succeeded [CITED]. |
| Tool outputs usable or not | `tool.invoked` (argv, `exit_code`, `duration_s`, stdout size+sha), `tool.shell` (`response_bytes`), `warning.raised`, `solver.finished.outcome` ∈ {not_run, blocked, solutions, no_solution, limit_reached, timeout, error}, transcript `tool_result.is_error` | Yes, by a fixed rule table | Proposed rules: unusable = `exit_code != 0`, or `outcome ∈ {error, timeout, blocked, not_run}`, or `is_error: true`, or stdout size 0 for a tool that must print; `no_solution`/`limit_reached` are usable-but-negative (reported separately); count `warning.raised` by code. Keep the rule table in code and echo it in the report header. |
| Runtime | `run.created`/`run.finished` utc; `run.attempt.ended.elapsed_s` | Yes | Slash-started runs have no attempt events: fall back to first/last event utc and say which was used. Add queue/idle time = runtime minus sum of attempts when both exist. |
| Tokens | copied transcripts `transcript/<session>.jsonl` and `transcript/subagents/agent-*.jsonl`: `message.usage` {input, output, cache_creation, cache_read} | Yes, **new code** | Verified on the public example transcript: an API message appears on several assistant lines (80 lines, 36 unique `message.id`, up to 4 duplicates) with identical usage, so **deduplicate by `message.id`** before summing. Attribute by the line's `agentId` (absent = main). Flag `tokens_incomplete` when `warning.raised` code `transcript_size_cap`/`transcript_copy_failed` exists or a spawned agent has no transcript. Nothing in `record/` reads usage today (grep: no hits). |
| Attempts and resumes | `run.attempt.started/ended` (attempt, argv, exit_code, reason, harness_version), `prompt.submitted` with `auto`/non-auto | Yes | A resume is attempt ≥ 2. Slash-started: zero attempts, state so. Driver nudges (interactive) arrive as `prompt.submitted`; count them separately from the first prompt (`manifest.human_messages` excludes `auto` prompts only, so driver nudges would count as human messages: the report must expose the count and the driver should tag nudges, e.g. by a fixed text prefix, so the report can classify them as machine input). |
| Claude Code version | `run.attempt.started.harness_version` + `harness_bin`; `env.captured.harness.version`; runner `meta.json.claude_version` | Yes | |
| Model per agent | `manifest.agents[*]` {requested, actual, source, reports} | Yes | Already joined (106.2 fix `f36a2ae`); headline source precedence transcript > harness > self-report > launcher. |
| Interactive vs headless | `run.attempt.started.argv` contains `-p`; transcript line `entrypoint` key present | Yes | Confirms "how it actually executed". |
| Permission waits / human input | `manifest.harness.hook_counts` (`permission_waits`, `prompts`), `manifest.human_messages` | Yes | D-07 criterion. |
| Hook health | `hook-errors.log` in the run folder (`events.HOOK_ERRORS`), `manifest.harness.hooks_recorded` | Yes | Hooks silent = attribution and team evidence unreliable; report it. |
| Per-agent tool counts (shell + ailsa tools) | `tool.shell` has `actor.agent_id`; `tool.invoked`/`solver.*`/`ranking.*`/`identity.*`/`peaks.picked` have `agent_id = null` | **Partially** | The one recording gap (below). |

**Gap A (folded todo): minimal recording change.** Measured: a report-time join of each `tool.invoked` to the next `tool.shell` whose command contains the tool's first two argv words attributes 15 of 26 events in each team run; the other 9-10 fail because agents wrap calls in shell variables and multi-step scripts. Options, in recommended order:
1. **PreToolUse hook (matcher `Bash`) with `updatedInput`** prefixing `export AILSA_AGENT_ID=<agent_id>;` to commands that contain `ailsa`, only when the hook payload carries an `agent_id`; the tool recorders (`toolrec.py`, the tools writing `solver.*`, `ranking.*`, …) read `AILSA_AGENT_ID` into `actor.agent_id`. Hooks documentation says `PreToolUse` fires inside subagents/teammates with `agent_id` and that `updatedInput` replaces tool arguments. [CITED: /hooks] Requires subscribing `PreToolUse` in `hooksettings.py` (13 events today) and verifying under bypass mode in a teammate. Cost: one extra synchronous hook process per Bash call (~python start-up); the recorded `tool.shell` command text then contains the prefix (strip it in the report). [ASSUMED: updatedInput honoured for teammates' Bash; verify in the spike]
2. **Fold/report-time join** (no behaviour change) as a labelled fallback (`attribution: inferred`), never as the headline.
3. Subscribe `TeammateIdle`/`TaskCreated`/`TaskCompleted` (carry `agent_id`) — useful for team evidence (idle/busy transitions), not for tool attribution.
Not recommended: heuristics on timestamps only.

**Where the code lives and how it is called.** New module `src/ailsa/record/mechanics.py` (stdlib only, pure; functions `mechanics(run_dir) -> dict`, `render_markdown(report) -> str`, `sample_table(reports) -> dict`), CLI `ailsa run mechanics [RUN …] [--results DIR] [--format text|json]` added to `cli/run.py` with a lazy import (like `status`/`verify`); text format is Markdown. `--results DIR` walks the runner layout `<DIR>/CASE*/ailsa-runs/<run-id>/` and emits one report per run plus one aggregate table (columns: case, state, outcome, runtime, tokens in/out/cache, attempts, nudges, specialists spawned, direct messages, unusable tool outputs, permission waits, Claude Code version, models). Output goes to stdout or `--out DIR` (the bench results dir), never into a run folder. `run` is in `toolrec.EXCLUDED`, so the command is not recorded as a tool call. Blind runs store no identity, so the report is answer-free by construction; still keep sample-level tables private.

## EVAL-03: parity check (question 4)

**What `env.py` already captures** (`probe_environment`): `ailsa` {version, commit, dirty}, `skill` {name, version, file hashes}, `lsd`/`outlsd` {path, version, sha256}, `database` {path, doi, sha256 (cached by size+mtime in `~/.cache/ailsa/db-sha256.json`), schema_version, compound_count}, predictor, harness {name, version}, mode, host {system, machine, alias}, python. Gaps for parity: no DDL/`PRAGMA` data, no row counts of other tables, no sampled contents, **no fragment DB**, no key library versions, no code tree hash (`ailsa.__version__` is the static string "0.1.0" on both hosts and the commit differs on docs-only commits), no check of the *installed* skill at the Claude config dir beyond hashes.

**Fingerprint (per host, JSON; `ailsa parity fingerprint [--database P] [--fragments P] [--claude-bin P] --format json`).**
- **code:** `git rev-parse HEAD:src/ailsa` (tree hash; equal on vitus HEAD `8ee3e0f…` and Sheldon main `8ee3e0f…` today); fall back to the installed skill hashes when not a checkout. Python version; versions via `importlib.metadata` of rdkit, numpy, pydantic, click (list is a code constant).
- **tools:** LSD banner version + sha256 of the binary; outlsd sha256; Claude Code `--version` of the binary used (`CLAUDE_BIN`/`--claude-bin`), plus its sha256.
- **skill:** `command_skill_files()` hashes of the installed frontier skill (what actually ran).
- **reference DB (opened `mode=ro&immutable=1`):** `PRAGMA user_version`, `page_size`, `page_count`; all `schema_meta` rows; SHA-256 of the DDL (`SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name`); row counts for every table (`sqlite_sequence` for `compounds` and `shifts` is instant; `max(rowid)`/`COUNT(*)` for the rest); a **sampled-rows checksum**: for `compounds`, `shifts`, `hose_stats` hash `repr(row)` of 5 rowid windows of 2000 rows (start, ¼, ½, ¾, end); list of tables with zero rows. Optional `--deep`: full-file sha256 through the existing `_cached_sha256`.
- **fragment DB:** exists?, size, table row counts (same `immutable` read) — the finder looks for `data/reference/ailsa-fragments.db` (legacy name `lucy-ng-fragments.db`).

**Measured on vitus (old laptop, this session, nothing above 20 s):** DDL read 0.005 s; `max(rowid)` cold: compounds 0.7 s, shifts 8.0 s, hose_stats 5.9 s, coupling_path_stats 4.2 s (≈19 s total cold, well below a minute; warm much lower); sampled windows 10 000 rows per table in 0.02-0.12 s; sha256 of the first 300 MiB at 340 MiB/s → ≈11 s extrapolated for the 3.97 GB file warm (cold unmeasured, so `--deep` stays opt-in). On Sheldon the same sampled checks took 0.02-0.05 s per table. Use `sqlite_sequence` for the two autoincrement tables to cut the cold cost further.

**Result today (read-only measurements, vitus `lucy-ng-derep.db` vs Sheldon `ailsa-derep.db`):** same size 3 970 023 424 bytes and `page_count` 969 244; `user_version` 3 on both; `schema_meta` schema_version 7 on both; DDL hash `6e2c425fff27…` equal; sampled checksums equal (hose_stats `91f05d2d85f7`, shifts `cad1ec0f303b`, compounds `0413593c0679`); counts equal (compounds 928 443, shifts 24 063 169, hose_stats 7 890 374, coupling_path_stats 3 775 564). **`bond_pair_stats` has 0 rows on both hosts** (the detection table is empty, which matches STATE's "detection never worked there") — parity passes but the check must print a WARN naming empty tables; repairing is Phase 108. Differences the check would flag today: **LSD 3.4.9 (vitus) vs 3.5.3 (Sheldon); fragment DB present on vitus (`lucy-ng-fragments.db`, 605 MB legacy name) and absent on Sheldon (`ailsa fragment info` errors "Fragment database not found"); RDKit 2026.03.5 vs 2026.03.3.** Claude Code is 2.1.332 on both.

**Comparison contract.**
- *Must be equal* (difference ⇒ exit 1): code tree hash, installed skill hashes, LSD version and sha256 (outlsd sha256), Claude Code version, DB user_version/page_size/schema_meta/DDL hash/row counts/sampled checksums, fragment DB presence and row counts, versions of the listed libraries (patch-level equal, since 2026.03.5 vs .3 can change HOSE/ring perception — **policy choice for the owner: fail or warn on library patch-level**; recommend fail, with an explicit allow-list in code).
- *May differ* (info only): host alias, system/machine, paths, python patch version, file mtimes, `page_count` only if DDL/counts/samples equal (a VACUUM changes layout, not content) — print as WARN.
- Output: one line per difference, `FAIL <field>: local=<…> remote=<…>`, then a summary line; `--format json` returns the structured list; exit **0** equal, **1** at least one FAIL, **2** a probe could not run (ssh unreachable, remote `ailsa` missing) — loud, never "no difference".
- **Both hosts:** `ailsa parity check --remote sheldon` runs `fingerprint` locally and over ssh through `record.remote._ssh` (alias validated). Non-interactive ssh on Sheldon has no `~/.local/bin` on PATH (`claude: command not found` observed), so the remote command must be an absolute path (`/mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa`), configurable (`--remote-ailsa`), and the DB paths must be passed explicitly (Sheldon's DB is `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db`, selected via `LUCY_DATABASE` in the run scripts, not by default). Local side on vitus stays under a minute by the measurements above.
- **When it runs:** as a preflight of every batch/driver start (exit ≠ 0 stops the batch) and once per phase gate; record its JSON in the bench results dir with the runs.

## EVAL-01: sample mechanics (question 5)

**Files and formats (private set `~/Dropbox/develop/data/nmrdata/benchmark-grading-2026-10-01/` and the case index; read only the columns named).**
- `case-index-fuer-lehre.tsv` (next to the grading folder): 258 data rows, columns `case, nmrxiv_project, nmrxiv_study, name, mf, heavy_atoms, experiments, runs, verdicts`. Use **only** `case`, `mf`, `experiments`. The `name` column is an identity and `heavy_atoms` is empty for some rows; compute heavy atoms from `mf` (sum of non-H element counts; checked: 0 mismatches against the non-empty `heavy_atoms` values). `experiments` lists the experiment types per dataset.
- `<arm>/scorecard.tsv` for the four arms (`case-uat-results` = Opus 4.8 baseline, `…-opus5-baseline` = Opus 5 re-run, `…-opus5-paired`, `…-opus5-rest` = campaign): columns `case, verdict, matched_rank, true_name, true_ik, top_ik`. Use only `case`, `verdict` (`SOLVED_TOP1`, `CORRECT_RANK_n`, `WRONG`, `NO_RESULT`) and `matched_rank`; the other columns carry identities. 15 datasets appear in more than one Opus 5 arm; apply the precedence of `stats.py` (re-run over campaign), record every row used, and say so in `draw.log`.
- `truth.tsv` (258 rows: `case, smiles, mf, inchikey, name, verdict`), `solved.txt` (180 rows: arm + case), `ok_cases.txt` (162 lines), `table.md` (264 lines: dataset, formula, heavy atoms, experiments, Opus 5, Opus 4.8) and `stats.py` (the arithmetic of the published figures, with its own non-blind set) are not needed for the draw beyond `stats.py`'s precedence rule; do not read `truth.tsv`.
- Raw datasets on Sheldon: `/mnt/raid_drive/chris/case-data/CASE<n>/` (258 folders; numbered experiment folders plus `molecularformula.txt`). The formula for strata can be read from there or from the index `mf`; the draw script should assert both agree. Existing Sheldon results trees `/mnt/raid_drive/chris/case-uat-results-opus5-{baseline,paired,rest}` hold per-run `meta.json` (`attempts, case, final_results, mf, mode, runtime_s, top_smiles`); `top_smiles` is a model output, still treat the trees as private.
- Old-run runtime (aggregate, 45 datasets of ≤15 heavy atoms): median 3150 s, p90 4469 s (headless hub-and-spoke) — budget reference only.

**Blind / non-blind status (documented sources).** `docs/BENCHMARK.md` lists seven non-blind datasets (three with names in experiment folder names, three whose identity was public in the repository, one that is the worked example in the agent prompts) and one more leaked but not run; `.planning/STATE.md` adds two title-field leaks (nine non-blind) and retires one dataset (`stats.py` `RETIRED`). The paper repository's log check (`~/Dropbox/develop/ailsa-paper/.planning/answers-from-lucy-ng-2026-11-22-logcheck.md`) classifies **30 datasets** as "not blind" (14) or "weaker hints" (16: spin simulations, redaction hints, example paths). Memory also records that the early example datasets (CASE1-9 series) leaked names through Bruker metadata or were used as worked examples. **Recommendation:** exclusion set = union of (a) the 30 datasets in the log check, (b) the retired and the not-run leaked dataset, (c) CASE1-9 series members present in the index, (d) the seven published non-blind ones (already inside (a)); the draw script reads (a) by regex from that file at draw time and the exclusion list is written into `draw.log`. Open owner confirmation: whether the "weaker hints" 16 are excluded (cost: pool shrinks by 16, conservative; recommended).

**Pool after exclusion (aggregate counts, computed here):** 224 datasets. By heavy atoms: ≤15: 31; 16-20: 27; 21-25: 64; 26-30: 62; ≥31: 40. Old Opus 5 outcome by band (solved at rank 1 / not): ≤15: 31 / 0; 16-20: 23 / 4; 21-25: 44 / 20; 26-30: 42 / 20; ≥31: 11 / 29. Consequences: a half-and-half mix is only reachable from the 16-20 band upward (73 unsolved in total); the small molecules are all solved by the old benchmark, so the ≤15 band cannot supply "unsolved" cases; "unsolved" should be defined as `verdict != SOLVED_TOP1` and its sub-kinds (`WRONG`, `CORRECT_RANK_n`, `NO_RESULT`) recorded as an attribute — `NO_RESULT` (time limit) is a different failure from a wrong answer and the planner should decide whether to cap it (suggest ≤ 1/3 of the unsolved).

**Proposed stratified seeded draw (25).**
Strata (heavy atoms) and allocation — solved/unsolved: ≤20: 3 solved + 1 unsolved (4); 21-25: 3 + 3 (6); 26-30: 3 + 4 (7); ≥31: 3 + 5 (8). Total 25 = 12 solved + 13 unsolved, large molecules 8 of 25 (the known limit). Procedure: `rng = random.Random(<seed>)` (seed fixed and written to `seed.txt`; suggest a documented integer such as the planning date), candidate list per cell sorted by case number, `rng.sample(cell, k)`; if a cell is too small take all and record the shortfall; eligibility filter: dataset has the experiment types the workflow needs (check the `experiments` column for HSQC and HMBC; the exact predicate is a constant in the script) and a non-empty `molecularformula.txt` on Sheldon. Output files (private, outside the repo, **not** on Sheldon): `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/{sample.tsv, seed.txt, spike.tsv, draw.log}`; `sample.tsv` columns: `case, formula, heavy_atoms, stratum, old_verdict_kind, old_rank, old_arm`. Only a bare `cases.txt` (CASE names) is copied to Sheldon for the batch driver (names carry no answer). The script lives in the repo (`tests/case-benchmark/draw_eval_sample.py`) with all private paths as arguments/env (same pattern as `CASE_GROUNDTRUTH`), tested on synthetic data; the real draw is run once on vitus and its output never committed. Reproducibility: record Python version and the sha256 of each input file in `draw.log`.

**Spike datasets (D-07), disjoint from the sample by construction.** Draw the three spike datasets first, from the same pool but restricted to ≤15 heavy atoms (31 candidates, all previously solved by the old benchmark, shortest old runtimes), with the same eligibility filter plus COSY present (more room for specialist exchange), different seed, written to `spike.tsv`; then exclude them from the sample pool. Small molecules keep each spike run short and cheap; correctness is not the criterion. The public example (alpha-terpineol dataset, public) may be used as a fourth smoke run but does not count toward D-07 (not blind).

**Quota (within the standing 30 % ceiling).** Planned runs: route (b) 3 × Sonnet 5.5 (106.2 interactive team runs of the public example took ~6-10 min each with Sonnet) + 1 × benchmark model confirmation, route (a) 1-2 × Sonnet, plus smoke runs; teams cost "significantly more tokens" than one session [CITED: /agent-teams]. Recommend gating route fitness on Sonnet runs and spending Opus only on the one confirmation run, and reading actual token totals from the first mechanics report before queuing the rest. The watchdog must be running with the interactive-aware patterns before any batch.

## Runtime State Inventory

Not a rename/refactor/migration phase. Omitted. (Note for execution: the Claude Code pin touches the Sheldon binary path, the runner's `CLAUDE_BIN`, and `docs/BENCHMARK.md`; no stored data embeds the version string.)

## Common Pitfalls

### Pitfall 1: Mistaking spawn events for a team
**What goes wrong:** 22 `agent.spawned` events for 4 agents read as "22 agents". **Why:** SubagentStart fires per turn. **How to avoid:** count distinct ids; define the D-07 gate on direct specialist-to-specialist messages. **Warning signs:** spawn count ≫ 4 with zero direct messages (hub-and-spoke).

### Pitfall 2: Double-counted tokens
**What goes wrong:** summing `usage` over assistant lines overstates by up to ~2x (80 lines vs 36 unique messages in the sample). **How to avoid:** dedupe by `message.id`; unit-test with a fixture that has duplicate lines. **Warning signs:** totals far above the harness's own figures.

### Pitfall 3: The driver's nudge or `/exit` counted as a human message
**What goes wrong:** `manifest.human_messages` counts any non-`auto` prompt after the first, so a driver nudge breaks the "no human input" criterion silently, or hides a real human input. **How to avoid:** nudges carry a fixed machine prefix; the report counts them as `driver_nudges`; D-07 caps them.

### Pitfall 4: Trust/bypass dialogs block run 1 only
**What goes wrong:** the first interactive start in a new folder waits for the trust dialog; the driver sees "no events" and nudges into a dialog. **How to avoid:** pre-trust the results root (or accept via driver once), verify the first events (`run.bound`, `session.started`) within a short window and fail the case loudly if absent.

### Pitfall 5: Killing the wrong processes on the shared host
**What goes wrong:** `pkill -f claude` ends the owner's other sessions (two older tmux sessions exist on Sheldon). **How to avoid:** pid files and exact patterns (`--settings <run>/hooks.json`) as the watchdog does; never signal by name alone.

### Pitfall 6: Launcher stays alive after `/exit`
**What goes wrong:** the launcher copies transcripts and renders after the harness exits; a driver that kills the tmux session right after `/exit` truncates that. **How to avoid:** wait for the launcher pid to end (bounded), then sweep.

### Pitfall 7: Parity passes on an equally broken pair
**What goes wrong:** both hosts hold the same DB with an empty statistical-detection table and no fragment DB, so equality hides a degraded toolchain. **How to avoid:** the check also prints WARN for empty tables and absent fragment DB (names them); repairing belongs to Phase 108.

### Pitfall 8: Non-blind dataset in the sample
**What goes wrong:** a leaked dataset inflates the measure of every later change. **How to avoid:** exclusion list read from the log-check file at draw time, written to `draw.log`; owner confirms the list before the draw is frozen.

### Pitfall 9: `ssh sheldon` PATH
**What goes wrong:** remote `ailsa`/`claude` not found over non-interactive ssh. **How to avoid:** absolute paths, explicit `LUCY_DATABASE`.

### Pitfall 10: Writing into a finished run folder
**What goes wrong:** a mechanics file placed in the run trips `ailsa run verify` ("unregistered"). **How to avoid:** write reports next to, not inside, run folders.

### Pitfall 11: `--agents` spike measures a different workflow
See Route (a): pass the real agent bodies, not stubs.

### Pitfall 12: Dropbox restores deleted files (memory note, 2026-11-28)
After deleting or moving files check `git status` for untracked reappearing files in `src/`/`tests/`.

## Code Examples

### Run completion and state from the record (existing, read-only)
```bash
# Source: src/ailsa/cli/run.py status_cmd (read-only); finished.json written by `ailsa run close`
ailsa run status --run <run-id-or-dir> --format json   # state, final.valid/stale, heartbeat_utc, hooks_recorded
test -f "$AILSA_WORKSPACE/<run-id>/finished.json"       # closed
```

### Token usage with de-duplication (new code, verified on a real transcript)
```python
# Source: structure observed in a Claude Code 2.1.331 transcript; one API message spans several lines
seen: dict[str, dict] = {}
for line in open(path, encoding="utf-8", errors="replace"):
    obj = json.loads(line)
    if obj.get("type") != "assistant":
        continue
    msg = obj.get("message") or {}
    mid = msg.get("id")
    if mid and mid not in seen:
        seen[mid] = {"agent": obj.get("agentId") or "main", **(msg.get("usage") or {})}
totals = Counter()
for u in seen.values():
    for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        totals[(u["agent"], k)] += u.get(k, 0)
```

### Fast DB fingerprint (measured numbers above)
```python
# Source: this session's measurement on the real DB; opened read-only and immutable
c = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
ddl = hashlib.sha256("".join(s for (s,) in c.execute(
    "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name")).encode()).hexdigest()
def window_sum(table):
    mx = c.execute(f"SELECT max(rowid) FROM {table}").fetchone()[0]
    h = hashlib.sha256()
    for s in (1, mx // 4, mx // 2, 3 * mx // 4, mx - 1999):
        for row in c.execute(f"SELECT * FROM {table} WHERE rowid BETWEEN ? AND ? ORDER BY rowid", (s, s + 1999)):
            h.update(repr(row).encode())
    return h.hexdigest()
```
(`table` comes from a constant list, never from input; keep it that way.)

### Interactive driver skeleton (sketch of the proven manual sequence)
```bash
# Source: 106.2-11 team_start.sh and 106.2-SLASH-CHECK keystrokes, automated
tmux new-session -d -s "ailsa-bench-$CASE" -x 200 -y 50 \
  "cd $RESULTS/$CASE && ailsa run start $DATA/$CASE --skill ailsa --interactive --blind --no-views \
     --model $MODEL --formula $MF --harness-bin $CLAUDE_BIN --time-limit $LIMIT -- --teammate-mode in-process; echo \$? > launch.rc"
# pid of the `ailsa run start` process in the pane -> $RESULTS/$CASE/launcher.pid
# loop (short polls): finished.json exists -> sleep grace -> tmux send-keys -t … '/exit' Enter -> wait launcher pid
#                     no new event for STALL_S -> tmux send-keys -t … "$NUDGE" Enter   (max 2)
# epilogue: tmux kill-session; exact-pattern sweep; write driver.json (nudges, exit path, leftovers)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Skill text: `TeamCreate` + `Task(team_name)` | Teams via `Agent` tool with `name`, flag-enabled, interactive only; task tools model-gated | Docs current as of 2026-11-28 (task-tool default set since v2.1.268) | Phase 109 rewrites the team step; spike runs use the documented mechanism |
| `claude -p` hub-and-spoke only | Named subagents are messageable by name; `-p` waits for background subagents (ceiling, v2.1.182+) | v2.1.299/2.1.304 refinements, undocumented for concurrent peers in `-p` | Route (a) is plausible but unproven |
| Teammate model/permission fixed by lead | Teammate inherits lead's mode incl. bypass; model from spawn prompt/definition/`CLAUDE_CODE_SUBAGENT_MODEL` | docs, v2.1.251+ ordering | Model per agent is recorded and must be checked in the report |
| Interactive-only supervision | `claude --bg` background sessions with `claude agents --json`, `claude stop` | agent view docs (research preview) | Possible third route, untested |

**Deprecated/outdated:** `teammateDefaultModel` (removed v2.1.234); `TodoWrite` default (replaced by Task tools; `CLAUDE_CODE_ENABLE_TASKS=0` restores it).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Trusting a parent folder (the per-case results root) suppresses the workspace-trust dialog for per-run `agent/` folders under the launcher's `--settings`/`--add-dir` setup | Route (b) missing piece 3 | First run per case blocks; driver must answer the dialog with Enter once (detect by capture-pane) |
| A2 | SIGTERM-based end of an interactive session leaves transcripts and SessionEnd handling consistent (fallback path only) | Missing piece 1 | Prefer `/exit`; if SIGTERM is needed, mark the run "forced end" in the mechanics report |
| A3 | A PreToolUse hook with `updatedInput` is honoured for Bash commands of in-process teammates under bypass mode and the injected env reaches the `ailsa` process | Gap A option 1 | Fall back to inferred attribution (58 % matched) or accept per-agent counts from `tool.shell` only |
| A4 | `--agents` JSON accepts `tools` (incl. `SendMessage`) and a `prompt` body field as described for CLI-defined subagents | Route (a) | Spike needs a different way to give specialists `SendMessage` (e.g., a spike-only copy of the agent files in a project `.claude/agents/`, never in the guarded skill folder) |
| A5 | A newer Claude Code release will appear before execution and may change team behaviour | Summary, D-06 | If none appears the version test is vacuous; if one does, rerun the same spike on both |
| A6 | `CLAUDE_CODE_EXIT_AFTER_STOP_DELAY` would end a team run while the lead waits | Team mechanics | Low (not planned to use) |
| A7 | RDKit/LSD patch-level differences matter enough to fail parity | Parity contract | Policy only; owner decides fail vs warn |
| A8 | `claude --bg` hooks/env/teammates behave like a terminal session | Alternatives | Only matters if tmux proves fragile |
| A9 | Eligibility predicate (HSQC + HMBC present) matches how `experiments` strings are written | EVAL-01 | Draw script test on the real index decides; adjust predicate |
| A10 | Cold DB `max(rowid)` cost on another Mac stays below a minute | Parity | Use `sqlite_sequence` only for the two big tables; keep `--deep` opt-in |

## Open Questions (RESOLVED)

All seven questions were resolved during planning (orchestrator decisions of 2026-11-28, within the CONTEXT's discretion). Each carries its resolution inline; the plans implement it.

1. **Do named background subagents message each other in `claude -p`?**
   - Known: `SendMessage` does not need teams; named subagents are addressable; specialists currently lack `SendMessage` in their tool lists; `-p` waits for background subagents up to a ceiling.
   - Unclear: concurrent peer messaging in `-p` (docs silent).
   - Recommendation: one or two runs per D-05a with the real agent bodies plus `SendMessage`; record the outcome as spike data either way.
   - RESOLVED: answered empirically by the named-helper smoke run (Plan 07) and the targeted gating runs of route (a) (Plan 08); the observed answer is recorded in `107-SPIKE.md` § Observed mechanics.
2. **Does a pre-trusted parent folder remove the trust dialog under the launcher?** Recommendation: observe on route (b) run 1; fall back to a driver-answered dialog.
   - RESOLVED: the driver answers the dialog when it appears (Plan 05); whether it appeared is observed in the team smoke run (Plan 07) and the gating runs (Plan 08) and recorded in `107-SPIKE.md`.
3. **Exclusion list scope** (30 datasets from the log check vs the 9-10 documented in the repo): recommended 30 + CASE1-9 series, owner to confirm because it shapes the pool.
   - RESOLVED: exclude the union of the 30 log-check datasets (both "not blind" and "weaker hints"), the retired dataset, the leaked-not-run dataset and the CASE1-9 series (Plan 04).
4. **Unsolved cases that were `NO_RESULT`:** cap or not (recommended ≤ 1/3 of the unsolved).
   - RESOLVED: runs without a result are capped at one third of the unsolved cases in the sample (at most 4 of 13; Plan 04).
5. **Fail vs warn on library patch-level differences** in parity (recommended fail with allow-list).
   - RESOLVED: fail on any difference, including library patch levels and the Python version; no allow-list in code; waivers only through an explicit command-line option naming the field, printed as WAIVED and recorded in the JSON (Plan 03). This differs from the recommendation's built-in allow-list.
6. **Spike model:** Sonnet 5.5 for the three gating runs plus one confirmation run on the benchmark model (recommended) vs all-benchmark-model.
   - RESOLVED: all D-07 gating runs use Opus 5.5 (`claude-opus-5-5`, the model Phase 110 will use); Sonnet is used only for smoke runs, which never count toward D-07 (Plans 07, 08). This differs from the recommendation because team formation and messaging are model behaviour, so a verdict obtained on another model would not carry over.
7. **Is the third route (`claude --bg`) worth one probe run?** Not requested in D-05; mention to owner only if tmux fails D-07.
   - RESOLVED: no probe run in this phase; `claude --bg` appears only as an option in the prepared owner decision (D-08 checkpoint, Plan 09) if the tmux route fails.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Claude Code (vitus) | version check, local smoke | ✓ | 2.1.332 | — |
| Claude Code (Sheldon, pinned) | all runs | ✓ | 2.1.332 at `~/opt/claude-2.1.332/claude` | — |
| tmux (Sheldon) | route (b) | ✓ | 3.6 | `claude --bg` probe (untested) |
| tmux (vitus) | local driver tests | ✓ | `/usr/local/bin/tmux` | tests use a fake pane |
| LSD (vitus) | local tests | ✓ | 3.4.9 (differs from Sheldon) | parity check flags it |
| LSD (Sheldon) | runs | ✓ | 3.5.3 | — |
| Reference DB (vitus) | parity/local | ✓ | `data/reference/lucy-ng-derep.db`, 3 970 023 424 B | — |
| Reference DB (Sheldon) | runs | ✓ | `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` (hardlink of `-schema7.db`) | — |
| Fragment DB | parity | vitus ✓ (`lucy-ng-fragments.db`, legacy name) / Sheldon ✗ | — | parity reports; building it is Phase 108 |
| Python / RDKit | tests, draw, grading | vitus venv RDKit 2026.03.5; Sheldon venv Python 3.12.12, RDKit 2026.03.3 | — | — |
| Sheldon load | quota/queue | load 12-37 on 80 threads observed | — | `nice -n 10`, concurrency ≤ 2 for team runs |
| `~/.claude.json` / settings on Sheldon | trust, bypass prompt | `skipDangerousModePermissionPrompt` set; trust entries: 10 projects | — | driver answers dialog |
| Case data (Sheldon) | batch | ✓ 258 folders in `/mnt/raid_drive/chris/case-data` | — | — |
| Private grading set + index (vitus) | draw | ✓ | — | — |

**Missing dependencies with no fallback:** none.
**Missing with fallback:** fragment DB on Sheldon (parity will fail until repaired or explicitly waived by the owner for this phase: decide whether the parity gate is "fail" or "known-difference list" for 107, since 108 repairs the toolchain).

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (project venv `$HOME/.venvs/ailsa/bin/python -m pytest`) |
| Config file | `pyproject.toml`; the GSD quick set is `workflow.test_command` in `.planning/config.json` |
| Quick run command | `$HOME/.venvs/ailsa/bin/python -m pytest tests/record/test_mechanics.py tests/record/test_parity.py tests/test_eval_sample.py tests/test_benchmark_scripts.py -q` |
| Full suite command | `$HOME/.venvs/ailsa/bin/python -m pytest -q` on Sheldon (2411 passed/44 skipped at `7d24938`); on vitus only the < 1 min quick set (`tests/record/test_fold.py tests/record/test_render.py`: 37 passed in 0.4 s) |
| Static checks | `ruff check` and `mypy src/ailsa` on touched files (no new errors versus baseline 268 / 121) |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EVAL-02 | specialist-to-specialist matrix from a fixture event log (9 direct in the team fixture shape) | unit | `pytest tests/record/test_mechanics.py::test_direct_messages -x` | ❌ Wave 0 |
| EVAL-02 | tokens deduplicated by `message.id`, per agent, incomplete flag on size-cap warning | unit | `pytest tests/record/test_mechanics.py::test_tokens_dedup -x` | ❌ Wave 0 |
| EVAL-02 | usable/unusable tool output rule table (exit code, outcome, is_error, empty) | unit | `pytest tests/record/test_mechanics.py::test_tool_usability -x` | ❌ Wave 0 |
| EVAL-02 | runtime/attempts for launcher run and slash-started run (no attempt events) | unit | `pytest tests/record/test_mechanics.py::test_runtime_attempts -x` | ❌ Wave 0 |
| EVAL-02 | `ailsa run mechanics --format json` and `--results` table; writes nothing into the run folder | CLI | `pytest tests/record/test_run_commands.py -k mechanics -x` | ❌ Wave 0 (add to existing file) |
| EVAL-02 (Gap A) | tool events carry `agent_id` when `AILSA_AGENT_ID` is set; hook injects it only for agent calls containing `ailsa` | unit | `pytest tests/record/test_hook.py tests/record/test_hook_settings.py tests/record/test_events.py -k agent -x` | ✅ extend |
| EVAL-03 | fingerprint of a synthetic SQLite DB (DDL hash, counts, sampled checksum, empty-table list) | unit | `pytest tests/record/test_parity.py::test_fingerprint -x` | ❌ Wave 0 |
| EVAL-03 | compare: named difference per field, exit 1; probe failure exit 2; allowed differences ignored | unit/CLI | `pytest tests/record/test_parity.py::test_compare_exit_codes -x` | ❌ Wave 0 |
| EVAL-03 | remote leg via fake ssh (`tests/record/_fake_ssh.py` exists) | unit | `pytest tests/record/test_parity.py::test_remote -x` | ❌ Wave 0 |
| EVAL-01 | seeded draw is deterministic, honours strata/exclusions, never writes answer columns | unit (synthetic index/scorecards) | `pytest tests/test_eval_sample.py -x` | ❌ Wave 0 |
| EVAL-01 | real draw produced privately: `sample.tsv` has ~25 rows, no overlap with `spike.tsv`, no excluded case, solved/unsolved counts match allocation | manual-only (needs private data) — checked by a script printing aggregates only | `python tests/case-benchmark/draw_eval_sample.py --check <private-dir>` | ❌ Wave 0 |
| TEAM-01 | watchdog predicates accept interactive launchers and still reject foreign processes | unit | `pytest tests/test_benchmark_scripts.py -k watchdog -x` | ✅ extend |
| TEAM-01 | driver logic (done detection → `/exit`, stall → capped nudge, sweep) against a fake tmux and a fake run folder | unit | `pytest tests/test_benchmark_scripts.py -k driver -x` | ❌ Wave 0 |
| TEAM-01 | real spike: 3 of 3 runs on 3 spike datasets meet D-07 (mechanics report: ≥1 specialist→specialist message, 0 permission waits, 0 human messages, ≤ nudge cap, verify clean, no leftover process) | manual-only on Sheldon (real model runs) | `ailsa run mechanics --results <spike-results> --format json` then the D-07 gate script | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** the quick set above (each < 30 s on vitus).
- **Per wave merge:** quick set + `tests/test_skill_files_unchanged.py tests/test_skill_frontier.py` (confirms no guarded skill text changed).
- **Phase gate:** full suite on Sheldon green, parity check run once (its result is data, see environment note), mechanics report for the spike runs produced.

### Wave 0 Gaps
- [ ] `tests/record/test_mechanics.py` — EVAL-02 (use fixtures derived from public-example event logs/transcripts only; the two Sheldon event logs for the public example runs are public-data and usable as fixtures after trimming)
- [ ] `tests/record/test_parity.py` — EVAL-03
- [ ] `tests/test_eval_sample.py` — EVAL-01 (synthetic data only)
- [ ] driver and watchdog tests in `tests/test_benchmark_scripts.py` — TEAM-01
- [ ] no new framework install needed

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | — (ssh keys already configured) |
| V3 Session Management | no | — |
| V4 Access Control | yes | Answer key never on Sheldon; sample list and old results private; bare case list only on Sheldon; runs in per-case workspaces outside repos |
| V5 Input Validation | yes | `validate_alias` for the ssh alias; tmux session names and case names matched against `^[A-Za-z0-9._-]+$` before use; DB table names for fingerprint from a constant list, never from input; never interpolate paths into shell strings without `shlex.quote` |
| V6 Cryptography | no (integrity hashing only) | stdlib `hashlib`; never hand-roll |
| V7 Error handling/logging | yes | Parity/driver failures are loud (non-zero exit, named field); reports contain no secrets; environment never recorded wholesale (existing rule) |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Command injection through case name/session name into `tmux`/`ssh` strings | Tampering | Strict allow-list regex, `shlex.quote`, argv lists instead of shell strings |
| Identity or answer leakage into the public repo (docs, fixtures, RESEARCH/PLAN files) | Information disclosure | Procedures and aggregates only; fixtures from the public example only; a pre-commit grep of new tracked files for InChIKey/SMILES patterns and CASE-to-answer tables |
| Answer-bearing files copied to Sheldon with the sample | Information disclosure | Copy only `cases.txt`; scorecards, truth, index never leave the maintainer machine |
| Permission-free agents (`--dangerously-skip-permissions`) escaping their workspace | Elevation of privilege | Per-case workspace outside repos, no `rm` in prompts, run only on Sheldon under `nice`, blast radius = the owner's Sheldon account (existing accepted risk) |
| Killing foreign processes on a shared host | Denial of service | pid files + exact args patterns (watchdog design) |
| Orphaned processes consuming quota/CPU | Denial of service | Launcher descendant termination, driver sweep, `pgrep` check recorded per run |
| Hook injection (`updatedInput`) altering commands | Tampering | Inject only a fixed `export AILSA_AGENT_ID=<validated id>;` prefix, only for Bash calls with `agent_id` containing `ailsa`; id validated against `^[A-Za-z0-9_-]+$` |

## Sources

### Primary (HIGH confidence)
- https://code.claude.com/docs/en/agent-teams — enable flag, interactive-only teammates, mailbox/architecture, permissions inheritance, hooks, limitations (fetched 2026-11-28)
- https://code.claude.com/docs/en/tools-reference — SendMessage, Task tools and "Task tool availability" (fetched; `TeamCreate`/`TeamDelete` absent)
- https://code.claude.com/docs/en/sub-agents — subagent names, resume by name, `SendMessage` semantics
- https://code.claude.com/docs/en/headless — "Background tasks at exit" (`-p` waits, 10-minute ceiling)
- https://code.claude.com/docs/en/env-vars — `CLAUDE_CODE_ENABLE_TODO_TOOLS`, `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`, `CLAUDE_CODE_EXIT_AFTER_STOP_DELAY`
- https://code.claude.com/docs/en/hooks — `agent_id` in hook input, `PreToolUse` `updatedInput`, `TeammateIdle`/`TaskCreated`/`TaskCompleted`
- https://code.claude.com/docs/en/cli-reference — `--agents`, `--teammate-mode`, `--bg`, `--dangerously-skip-permissions`
- https://code.claude.com/docs/en/settings-reference and /permissions — `skipDangerousModePermissionPrompt`, workspace trust, `~/.claude.json` trust key
- https://code.claude.com/docs/en/agent-view — `claude --bg`, `claude agents --json`, `claude stop`
- npm registry: `@anthropic-ai/claude-code` dist-tags and publish times (`npm view`, 2026-11-28)
- https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md — top entry 2.1.332 (read only the first 100 000 characters)
- In-repo code read this session: `src/ailsa/record/{launcher,env,fold,hook,toolrec,transcript,log,events,remote}.py`, `src/ailsa/cli/run.py`, `scripts/uat_watchdog.py`, `tests/case-benchmark/{README.md,blind_case_run.sh,blind_case_batch.py}`
- 106.2 artefacts: RESEARCH § 5, `106.2-10-SUMMARY`, `106.2-11-SUMMARY`, `106.2-SLASH-CHECK`, `106.2-POSTFIX-CHECK`, folded todo; Sheldon read-only listing and scripts under `/mnt/raid_drive/chris/ailsa-106.2/`
- Local measurements (vitus + read-only Sheldon queries) quoted with numbers above

### Secondary (MEDIUM confidence)
- Paper-repo log check (`ailsa-paper/.planning/answers-from-lucy-ng-2026-11-22-logcheck.md`) for the extended non-blind list (read for CASE numbers and counts only)

### Tertiary (LOW confidence)
- None relied upon; unverified items are tagged in the Assumptions Log.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new dependencies; all components inspected.
- Team mechanics (documented facts): HIGH for documented behaviour; MEDIUM for the interactions that no document states (headless peer messaging, trust inheritance, `updatedInput` in teammates), all listed as spike questions.
- Architecture/driver design: MEDIUM — assembled from the proven manual sequence plus code reading; not yet run unattended.
- Mechanics report: HIGH for derivability (verified on real event logs and one real transcript); MEDIUM for the Gap A fix until the hook behaviour is observed.
- Parity: HIGH — measured costs and differences on both hosts.
- Sample procedure: HIGH for formats/counts (computed from the real files); MEDIUM for the eligibility predicate and exclusion scope pending owner confirmation.
- Pitfalls: MEDIUM-HIGH.

**Research date:** 2026-11-28
**Valid until:** 2026-12-05 for the Claude Code version/doc facts (releases come roughly daily); 30 days for the repo-internal findings.
