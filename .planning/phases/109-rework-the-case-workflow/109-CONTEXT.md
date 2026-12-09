# Phase 109: Rework the CASE workflow - Context

**Gathered:** 2026-12-07
**Status:** Ready for planning

<domain>
## Phase Boundary

The frontier skill (`src/ailsa/skills/ailsa/`) describes and runs the designed team workflow on the
route chosen in Phase 107, using the toolchain as repaired in Phases 108, 108.1 and 108.2
(FLOW-01..03):

1. Coordinator and specialists coordinate along the Phase 107 route (driven interactive session,
   team formed by named spawns), with the direct channels described and logged; process gates that
   can be enforced technically are enforced by scripts or hooks (FLOW-01).
2. The skill's use of statistical detection, fragment search and 13C ranking matches what the tools
   deliver now (FLOW-02).
3. Every rule kept from the old skill states the failure it prevents in one sentence; rules without
   evidence are removed (FLOW-03).

Plus the folded todos (team driver robustness, atom-index base in the DB path, shiftpred ranking
regressions, three measurement notes from the DB switch).

Not in this phase: the measurement of the reworked skill on the 25-dataset evaluation sample
(Phase 110), new capabilities (e.g. new solvers, new detection methods), the lean skill
`ailsa-lite`, the repository rename (Phase 111).

</domain>

<decisions>
## Implementation Decisions

### Who talks to whom (owner, 2026-12-07) — FLOW-01
- **D-01:** Exactly **two fixed direct channels** between specialists:
  (a) **LSD engineer ↔ devil's advocate review loop**: the LSD engineer submits every solver input
  to the DA directly; objections and fixes go back and forth directly until approval;
  (b) **LSD engineer and DA may ask the NMR chemist directly** for re-analysis (re-picking,
  additional HMBC, detection results).
  Everything else goes through the coordinator (no solution-analyst ↔ NMR-chemist channel, no DA
  challenge of the ranking outside the coordinator's G-IDENT request).
- **D-02:** In the review loop **every result (approval or objection) is copied to the
  coordinator**. The coordinator does not interfere with a single objection, but treats a recurring
  identical objection as a loop pattern and steps in. The record is complete: both the direct
  message and the copy are recorded.

### Gates (owner, 2026-12-07) — FLOW-01
- **D-03:** Technically enforced gates are **hard, with no bypass**: the command refuses, names what
  is missing, and the refusal is recorded; the agent completes the missing step and retries. A
  refusal is a normal tool result, not a stop. Gates cover **process order only**; chemical
  judgements stay with the agents (owner rule of 2026-11-23: tools report honestly, agents judge).
  Because a defective gate could stall an unattended run, every gate gets tests (including the
  path "approval present → passes") and is exercised in the phase's test round (D-12..D-14).
- **D-04:** Three gates are enforced:
  1. **Solver only after approval**: starting the solver on an LSD file is refused unless the DA has
     approved exactly this version of the file (content-bound, so an edit after approval
     invalidates it).
  2. **Result only after the final checks**: finalizing a run with a declared result is refused
     unless the identity check (G-IDENT) is recorded, and, when a multiplicity-ambiguous record
     exists, the coverage gate verdict PASS is recorded.
  3. **Coordinator does not compute**: peak picking, solver runs and ranking are refused when the
     coordinator itself calls them; the work stays with the team.
  Gate 1 applies to every solver start in a frontier run, control and diagnostic solves included.
- **D-12 (owner, 2026-12-07, after research):** **Silent DA at the identity check.** Gate 2 accepts
  a coordinator-written "identity review unavailable" verdict **only with evidence**: the record
  must show the coordinator's G-IDENT request to the DA and no DA message after it. The gate
  checks this mechanically; otherwise the substitute verdict is refused. A run finalized this way
  carries a caveat on the result, and the mechanics report counts such cases (warning, not a gate
  failure). So a run never stalls on a silent DA, and the review can only fail to happen, never be
  skipped. (The identity review itself stays advisory: a flagged verdict never blocks, it adds a
  caveat.) Clarification after plan checking (same purpose, closes a stall path): if the DA replies
  but does not record its verdict, the coordinator asks once more naming the exact command; two
  DA replies without a recorded verdict also count as evidence for "unavailable".

### Old rules (owner, 2026-12-07) — FLOW-03
- **D-05:** Evidence standard for keeping a rule: **observed or compelling**. Either the failure it
  prevents occurred in our runs (run record, UAT log, benchmark run, phase report or measurement),
  or it follows necessarily from chemistry or from how LSD works (e.g. an H count that does not
  match the formula makes the solver find nothing). Each kept rule carries one sentence naming the
  failure, in place of capital-letter emphasis. The source of an observation is kept privately
  (not in the public skill: no dataset numbers, no compound identities, no defect numbers).
- **D-06:** Rules without evidence are **removed**. Every removed rule is listed with one sentence
  in a phase document (removal list), the first place to look if Phase 110 shows a regression.
  No "to be measured" markers in the skill (single rules cannot be measured separately in
  Phase 110).
- **D-07:** **Fixed ppm thresholds are removed**: "MAE < 2.0 ppm = good" (analyst and NMR-chemist
  quality tiers) and the OR trigger "best MAE > 4.0 ppm and ≤ 20 solutions" of the quality
  convergence loop pattern. Measured basis: `108.1-MAE-DISTRIBUTION.md` (a quarter of correct
  answers lie above 2.0 ppm with the accurate tier; the 4-ppm trigger fires in 16 of 202 runs and
  in 6 of them the answer was already in the set). The solution analyst judges quality from the
  shiftpred posterior, the margin to rank 2 and per-carbon support status; reopening remains
  triggered by the existing primary criterion (all top candidates chemically implausible or
  questionable). The MAE stays a reported field.
- **D-08:** The skill ranks with the **shiftpred accurate tier**. PyTorch is installed in the AILSA
  environments on vitus (`~/.venvs/ailsa-pinned`, torch absent today) and on Sheldon; the
  prerequisite check (`ailsa check` / coordinator's first step) and the host parity check verify
  that the accurate tier is usable and stop loudly otherwise (no silent fallback to fast). The
  CLI default for ordinary users stays the fast tier (108.1 D-02 unchanged for the CLI); only the
  skill's calls request the accurate tier. Solvent-aware ranking is not used (rank 1 unchanged,
  solvent unknown in a quarter of datasets).

### Test runs during the phase (owner, 2026-12-07)
- **D-09:** Test runs use **only datasets outside the 25-dataset evaluation sample**: the three
  Phase 107 spike datasets plus further blind benchmark datasets not in the sample, including
  larger molecules (the known limit). The evaluation sample stays untouched until Phase 110. The
  test-set list is kept privately (never in the repository, never on Sheldon together with
  answers).
- **D-10:** Budget: individual runs during the work plus **one test round of 6–10 runs at the end**,
  about half small and half large molecules, on Sheldon via the Phase 107 team route
  (`uat_watchdog.py --route team`); quota watchdog ceiling **50 %** for these series (standing
  default 30 % elsewhere). All runs on Opus (owner rule 2026-11-29).
- **D-11:** Acceptance of the phase is **mechanics, not hits**: every test-round run finishes
  unattended (strict gate of Phase 107: no nudge, no resume, no permission wait, clean exit, no
  leftovers), the two direct channels and the gate decisions appear in the run record, and no
  gate stalled a run. Correctness of structures is not an acceptance criterion here (Phase 110
  measures it; 6–10 runs are too few).

### After the first test round (owner, 2026-12-08)
The first round passed 4 of 8 (109-TEST-ROUND.md). Root cause of the three nudged large runs, read
from the run records: the LSD engineer started a long solver run in the background and ended its
turn; the solver's completion woke nobody, so the whole team sat idle until the driver nudged
(about 15 minutes). Small molecules never hit it because their solves are short.
- **D-13:** Fix the stall (the engineer stays in its turn until the solver it started has finished,
  helped by a small blocking wait command or equivalent; the driver nudge text no longer tells the
  coordinator to "do the step yourself", which gate 3 forbids), then run a **second test round
  with the same 8 datasets** under the same acceptance (D-11), same budget rules (ceiling 50 %,
  all Opus). Expected cost about 9 % of the weekly quota and 8.5 hours.
- **D-14:** The **recorded review result counts as the copy** to the coordinator. Every review
  already leaves a `validation.result` (and on approval a `gate.result`) in the run record, which
  the coordinator reads; the coordinator detects recurring objections from the record. The
  `[COPY]` message stays welcome but is no longer an acceptance condition; the flow criterion
  `da_results_copied` is redefined on the recorded results. Purpose of D-02 kept, form changed.

- **D-15 (owner, 2026-12-08):** The per-run time limit for the second round is raised from the
  runner default of 2.5 hours (9000 s) to **4 hours** (14400 s, watchdog `--deadline 14400`). The
  round tests whether the workflow reaches an end unattended, not how fast; a run without a result
  after 4 hours still fails. This is the one deliberate difference in conditions between the rounds
  and is stated in the round-2 report.

### After the second test round (owner, 2026-12-09)
Round 2 passed 6 of 8 (109-TEST-ROUND-2.md): no nudge anywhere, the stall is fixed. t5 and t6
(large molecules) worked without pause for the full 4 hours and were stopped by the time limit
without declaring anything; the coordinator does not know its time budget.
- **D-16:** Build a **time budget**: the coordinator knows the run's time limit (the runner already
  exports it, e.g. `CASE_RUN_TIME_LIMIT_S`) and how much is used; near the end it starts no new
  iteration and declares the best result reached so far (a proposal, an under-determined proposal,
  or inconclusive), with the usual final checks (identity review, coverage where needed), then
  closes the run itself. The reserve before the limit must be long enough for the final checks to
  complete. Proof: unit/contract tests plus **one run with an artificially short limit (about
  30 minutes) on one of the two large datasets (t5 or t6)**, which must end with a declared result
  or a cleanly closed record before the limit under the strict gate with `--flow`. The two 4-hour
  runs are **not** repeated. Acceptance of the phase then rests on round 2 (6 of 8, mechanics clean)
  plus this proof run. Expected cost about half a day and 1–2 % of the weekly quota.
  Implementation note (orchestrator, 2026-12-09): the measured reserve is 1260 s (closing time
  720 s plus one bounded solver wait); with a 30-minute limit the reserve would start at minute 9,
  before the first approval on these datasets (minutes 14–15), so the run could only show the
  empty-close branch. The proof run therefore uses **45 minutes** (`--deadline 2700`), still a short
  proof, so that the "declare the best result so far" branch can be exercised too.

### Claude's Discretion
- **Team step rewrite:** spawn four named teammates and address them by name; drop
  `TeamCreate`/`TeamDelete` and task-tool dependence (not offered in Claude Code 2.1.332, see
  `107-SPIKE.md` § Team creation). The push-never-pull message protocol stays (it is evidenced).
- **Headless fallback:** keep the skill text valid for the headless named-helper route (Phase 107
  route a, kept as fallback) with as little separate text as possible; the interactive route is
  the primary one.
- **How gates are implemented:** refusal inside the `ailsa` commands (e.g. `ailsa lsd run`,
  `ailsa run finalize`, pick/rank commands) and/or Claude Code hooks; the approval record (where
  the DA's approval of a file version is stored, e.g. a run-record note carrying the file hash) and
  how the caller's agent id is determined (existing agent-id attribution of tool events).
- **Message formats** for the direct channels and the coordinator copy; how the mechanics report
  shows them (it already counts specialist-to-specialist messages).
- **FLOW-02 alignment:** which detection commands the NMR chemist runs and when, as the tools now
  deliver data (v6 statistics, `bond_pair_stats` rebuilt); fragment search stays in the workflow
  per Phase 108 D-01/D-02 (never the whole molecule); how its result is presented.
- **Ranking presentation:** report the margin between rank 1 and rank 2 (posterior and MAE) so the
  analyst can flag near-ties (folded todos).
- **Atom-index fix:** one convention per source (store 0-based everywhere, or convert at read time
  by source), plus a test that every COCONUT shift row points at a carbon of the stored SMILES with
  the stored H count.
- **Rule inventory method:** how the old rules are enumerated, matched to evidence and rewritten;
  structure of the removal list.
- Which further blind datasets outside the sample form the test set (D-09), within the
  private-data rules.

### Folded Todos
- **Team driver robustness** (`.planning/todos/pending/2026-11-29-team-driver-robustness.md`): six
  review findings (107-REVIEW.md WR-01..WR-06) in `tests/case-benchmark/team_driver.py` (dialog
  handling switched off by `run.bound`, failed `ps` read as "launcher gone", re-run adopting the
  previous attempt's folder, `.` in case names lost in tmux, leftover snapshot capped at 2000 pids,
  environment in tmux argv/stale server variables) plus the stop-flag polling. Fits because
  Phase 110 runs ~25 datasets unattended with this driver; fixes are re-validated by the test
  round (D-10, D-11).
- **Atom-index base in the DB path** (`2026-12-06-db-path-atom-index-off-by-one.md`):
  `stats_generator.generate_all` and the fragment extractor read COCONUT `shifts.atom_index`
  (1-based molblock numbers) as 0-based. Shipped `hose_stats` are unaffected; fragment building
  and DB-path rebuilds are. Fits FLOW-02 (fragment search is part of the workflow).
- **shiftpred ranking regressions** (`2026-12-05-shiftpred-accurate-rank2-regressions.md`,
  `2026-12-05-shiftpred-fast-tier-regressions.md`, `2026-12-05-shiftpred-near-tie-regressions.md`):
  resolved by D-08 (accurate tier in the skill) and the rank-1/rank-2 margin in the ranking report
  (discretion item). The question to the shiftpred lane (calibration of tetrahedral-stereo
  differences) stays a note, not a phase task.
- **Three DB-switch notes** (`2026-12-06-coconut-v6-detection-logloss.md`,
  `2026-12-06-coconut-v6-rank-losses-while-present.md`, `2026-12-06-coconut-v6-revoked-answer.md`):
  no action required; carried as context (if detection thresholds are touched, use the v6
  statistics; the analyst step already looks past rank 1; the revoked COCONUT entry is handled
  outside AILSA) and closed at the end of the phase.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase scope and requirements
- `.planning/ROADMAP.md` § Phase 109 — goal and success criteria
- `.planning/REQUIREMENTS.md` — FLOW-01, FLOW-02, FLOW-03 (and SKILL-05/06: the skill-lint rules
  every rewritten file must still pass)

### Route and team mechanics (Phase 107)
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-SPIKE.md` — chosen route (b), named
  spawns instead of TeamCreate, observed direct messages, the strict gate criteria
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-CONTEXT.md` — D-05..D-08 (route
  rules), evaluation sample and private-data rules
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-REVIEW.md` — WR-01..WR-06 (team
  driver findings, folded)
- `.planning/research/skill-rebuild/ailsa-skill-rebuild-plan.md` (local, untracked) — package E
  (skill rebuild: channels, rules only with evidence, gates into hooks/scripts)
- `.planning/research/skill-rebuild/ailsa-skills-best-practices-review.md` (local, untracked) —
  best-practices review of the old skill

### Toolchain as delivered (Phases 108, 108.1, 108.2)
- `.planning/phases/108-foundation/108-CONTEXT.md` — fragment search kept (D-01), never the whole
  molecule (D-02); prerequisite check; DA checks as CLI (`ailsa lsd validate`)
- `.planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-CONTEXT.md` — D-02 (fast
  tier default for the CLI), D-05..D-07 (posterior order, fields, thresholds handed to 109)
- `.planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MAE-DISTRIBUTION.md` —
  measured basis for D-07
- `.planning/phases/108.1-licence-clean-13c-shifts-with-shiftpred/108.1-MEASUREMENT.md` — tier
  comparison (rank 1 148/148, top 10 153/155), regressions
- `.planning/phases/108.2-fresh-coconut-export-as-structure-source/108.2-MEASUREMENT.md` — v6
  measurements behind the three DB-switch notes

### Skill and run record
- `src/ailsa/skills/ailsa/commands/case.md` — coordinator (team step, push protocol, headless
  caveat)
- `src/ailsa/skills/ailsa/agents/*.md` — the five agents
- `src/ailsa/skills/ailsa/references/coordinator-gates.md`, `loop-patterns.md`, `run-record.md` —
  gates, loop patterns (4-ppm trigger), note formats
- `docs/RUN-RECORD.md` — record layout, events, team runs
- `docs/SKILLS.md` — skill structure and measuring both skills
- `CLAUDE.md` (repo) § CASE skill location — hash guard: regenerate `tests/skill_files.sha256` in
  the same commit as any skill text change; a fresh Claude Code session reloads edited agents

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/ailsa/cli/lsd.py`: `ailsa lsd run` (gate 1 attaches here), `ailsa lsd validate` (the DA's
  structural checks as CLI, Phase 108), `ailsa lsd rank` (tier selection via
  `--backend shiftpred-accurate`).
- `src/ailsa/cli/run.py`: `ailsa run finalize` (gate 2 attaches here), `ailsa run note`,
  `ailsa run mechanics --gate` (strict gate of Phase 107, counts direct specialist messages).
- `src/ailsa/record/hook.py`, `hooksettings.py`: hooks today only record (PreToolUse on Bash
  prepends the agent id; PostToolUse/SubagentStop/Stop record). Agent-id attribution of tool events
  is the basis for gate 3.
- `src/ailsa/record/parity.py` (`ailsa parity check`) and `ailsa check`: extend for the accurate
  tier (D-08).
- `tests/case-benchmark/team_driver.py`, `blind_case_team.sh`, `scripts/uat_watchdog.py`
  (`--route team` / `--route named-helpers`): runner chain for the test round.
- `src/ailsa/prediction/stats_generator.py`, `src/ailsa/fragments/extractor.py`,
  `src/ailsa/database/shiftpred_import.py`: atom-index fix.

### Established Patterns
- Compute only on Sheldon; code reaches Sheldon by git bundle + fast-forward, never by push.
- Answer key only on vitus; grading on vitus; nothing answer-bearing in the repo or on Sheldon.
- The repo is public: no compound identities, dataset numbers or vendor names in tracked files;
  skill-lint (SKILL-05/06) runs on every commit.
- Tools report honestly, agents judge (no plausibility gate code); gates here are process order
  only (D-03).

### Integration Points
- Gates touch the CLI commands the agents call and the run record (approval notes, refusal events),
  which the mechanics report reads.
- The accurate tier touches both hosts' environments, `ailsa check`, the parity check and
  `docs/BENCHMARK.md` (pinned environment for Phase 110).
- The team driver fixes touch the Phase 110 runner.

</code_context>

<specifics>
## Specific Ideas

- The owner's framing from Phase 107 holds: "Eigentlich wollen wir nur, dass Ailsa erfolgreich
  ist." The rework serves to make the skill work as designed, not to prove it better than the old
  one.
- Direct channels observed in Phase 107: 3–6 direct specialist messages per interactive run,
  LSD engineer ↔ DA in every run; the rework makes these described, intended and logged.

</specifics>

<deferred>
## Deferred Ideas

- Aligning the lean skill `ailsa-lite` with the reworked frontier workflow — not in this phase.
- Question to the shiftpred lane whether tetrahedral-stereo shift differences exceed the model
  error on deciding carbons (from the accurate-tier rank-2 todo) — a note for that lane.

### Reviewed Todos (not folded)
- `2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md` — matched on keywords only; it is a
  structure-generation gap (the solver does not produce the right regioisomer), not workflow.

</deferred>

---

*Phase: 109-rework-the-case-workflow*
*Context gathered: 2026-12-07*
