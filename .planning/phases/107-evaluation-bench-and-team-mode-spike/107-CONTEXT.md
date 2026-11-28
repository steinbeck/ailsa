# Phase 107: Evaluation bench and team-mode spike - Context

**Gathered:** 2026-11-28
**Status:** Ready for planning

<domain>
## Phase Boundary

This phase builds the measuring instrument for every later change to the frontier skill, and decides
how the agent team runs unattended:

1. a fixed private evaluation sample of about 25 blind datasets (EVAL-01);
2. a mechanics report for every evaluation run (EVAL-02);
3. a parity check between the maintainer Mac and the compute host that fails loudly (EVAL-03);
4. a spike on small datasets that decides the route for unattended team runs and shows real
   messages between specialists in an unattended run (TEAM-01).

Not in this phase: reworking the workflow on the chosen route (Phase 109), repairing the toolchain
(Phase 108), the measurement of the new skill on the sample (Phase 110).

</domain>

<decisions>
## Implementation Decisions

### Comparison baseline (owner, 2026-11-28)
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

### Team spike (owner, 2026-11-28)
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

### Folded Todos
- **`.planning/todos/pending/2026-11-28-team-run-recording-gap.md`** (from Phase 106.2): in team
  runs the `ailsa` tools' own events (`tool.invoked`) carry no agent id — attribution exists only
  through the neighbouring `tool.shell` hook events; and the team formed without the
  team-creation tools (absent in Claude Code 2.1.332). Both belong to the team spike: the version
  test (D-06) answers the second; the first is a recording fix the mechanics report needs for
  per-agent tool counts.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase scope and requirements
- `.planning/ROADMAP.md` § Phase 107 — goal and success criteria; § Phase 110 (to be reworded later, D-04)
- `.planning/REQUIREMENTS.md` — EVAL-01, EVAL-02, EVAL-03, TEAM-01

### Background decisions
- `.planning/research/skill-rebuild/ailsa-skill-rebuild-plan.md` (local, untracked) — packages B (bench) and C (team spike); its "Alt (vorhandene Ergebnisse)" baseline row is superseded by D-01..D-03
- `.planning/phases/106.2-frontier-skill-writes-the-run-record/106.2-RESEARCH.md` § Section 5 — team runs in Claude Code; `106.2-11-SUMMARY.md` and `106.2-SLASH-CHECK.md` — how the interactive tmux runs were driven and what the record showed; `106.2-10-SUMMARY.md` — headless run fell back to hub-and-spoke
- `.planning/phases/106.2-frontier-skill-writes-the-run-record/106.2-POSTFIX-CHECK.md` — the benchmark runner chain on Sheldon (runner → launcher → skill)
- `.planning/todos/pending/2026-11-28-team-run-recording-gap.md` — folded todo

### Run record and tooling
- `docs/RUN-RECORD.md` — record layout, events, team runs, launcher options, limits
- `docs/BENCHMARK.md` — benchmark environment, pinned versions, frozen paper-skill tags
- `docs/SKILLS.md` § "Measuring both skills" — run-to-run noise (a repeat of 15 datasets agreed on 11)
- `tests/case-benchmark/README.md` — runner usage, results layout, grading

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/ailsa/record/launcher.py` (`ailsa run start`): `--skill ailsa`, `--headless`/`--interactive`, `--resume-attempts`, `--deadline`, `--harness-bin`, teams flag; the basis for both spike routes.
- `src/ailsa/record/fold.py` / `render.py` / `cli/run.py` (`ailsa run verify|status|render`): manifest, per-agent model entries, verification — the data source for the mechanics report.
- `src/ailsa/record/env.py` and the environment probe from Phase 106.1: Claude Code version, skill version and installed files, host facts — a start for the parity check.
- `src/ailsa/record/hook.py` / `toolrec.py`: where agent attribution of tool events is decided (folded todo).
- `tests/case-benchmark/blind_case_run.sh`, `blind_case_batch.py`, `grade_blind.py`, `build_benchmark_table.py`: runner (on the launcher since 106.2), batch driver, grading (RDKit, on the maintainer machine only).
- `scripts/uat_watchdog.py`: quota watchdog; aborts only launcher pids the runner recorded.
- Sheldon helpers from 106.2 under `/mnt/raid_drive/chris/ailsa-106.2/` (`record_check.py`, fingerprint scripts, tmux start scripts).

### Established Patterns
- Compute only on Sheldon; code reaches it by git bundle + fast-forward, never by push.
- Answer key only on the maintainer machine; grading on vitus; nothing answer-bearing on Sheldon or in the repository.
- Unattended agent runs: no `rm`, no permission prompts, no orphaned processes, one workspace per case outside any repository.

### Integration Points
- The mechanics report reads finished run folders under the workspace (`AILSA_WORKSPACE`).
- The spike's chosen route feeds Phase 109 (workflow on that route) and the runner used in Phase 110.
- A Claude Code version change (D-06) touches the Sheldon pin, the runner's `CLAUDE_BIN` check and `docs/BENCHMARK.md`.

</code_context>

<specifics>
## Specific Ideas

- The owner's framing: "Eigentlich wollen wir nur, dass Ailsa erfolgreich ist." The bench serves to make the new skill good, not to prove it better than the old one.
- Known from Phase 106.2: `claude -p` with the teams flag formed no team; an agent-driven interactive tmux session formed four in-process teammates with direct messages (9 and 4 specialist-to-specialist messages in two runs); team-creation tools absent in 2.1.332.

</specifics>

<deferred>
## Deferred Ideas

- Rewording Phase 110's goal and success criteria (no old-vs-new comparison; define "good") — in Phase 110's discussion (D-04).

### Reviewed Todos (not folded)
- `2026-11-27-ailsa-status-db-relative-path.md` — belongs to Phase 108 (prerequisite check, FOUND-04).
- `2026-11-24-2d-picker-indexerror-on-empty-spectrum.md` — tool defect; belongs to Phase 108 (foundation).
- `2026-06-25-…-regiochemistry-enumeration-gap.md` — matched on keywords only; unrelated to this phase (its neutral renaming is a separate open owner decision).

</deferred>

---

*Phase: 107-evaluation-bench-and-team-mode-spike*
*Context gathered: 2026-11-28*
