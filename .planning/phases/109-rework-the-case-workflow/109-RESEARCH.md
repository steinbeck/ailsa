# Phase 109: Rework the CASE workflow - Research

**Researched:** 2026-12-07
**Domain:** Claude Code agent-team skill text, ailsa CLI gates, run record (events, hooks, mechanics), shiftpred accurate tier, benchmark runner chain
**Confidence:** HIGH for what the code does today (read at file:line); MEDIUM for the Claude Code hook-deny behaviour under bypass mode on 2.1.332 (documented only indirectly, needs a one-minute probe); LOW for the Sheldon torch state (not probed)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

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

### Deferred Ideas (OUT OF SCOPE)
- Aligning the lean skill `ailsa-lite` with the reworked frontier workflow — not in this phase.
- Question to the shiftpred lane whether tetrahedral-stereo shift differences exceed the model
  error on deciding carbons (from the accurate-tier rank-2 todo) — a note for that lane.

(Reviewed, not folded: `2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md` — a structure-generation gap, not workflow.)
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| FLOW-01 | Coordinator and specialists coordinate along the route chosen in TEAM-01, direct channels described and logged; gates that can be enforced technically are enforced by hooks or scripts | Sections "Gates", "Direct channels", "Team step"; gate home = `LazyGroup.invoke`/`invoke_recorded` (role gate), `lsd_run` (approval), `finalize_run` (final checks); typed events `gate.result` / `validation.result` already declared in `events.py:171,188` with no writer yet |
| FLOW-02 | Skill's use of statistical detection and fragment search matches what Phase 108 delivered | Section "FLOW-02 mismatches"; accurate-tier prerequisite; atom-index fix and fragment DB rebuild |
| FLOW-03 | Every kept rule states the failure it prevents; rules without evidence removed (owner: removed, not marked) | Section "Rule inventory"; reuse `scripts/skill_rule_inventory.py`; private evidence table + public removal list |
</phase_requirements>

## Summary

The phase is mostly text work on `src/ailsa/skills/ailsa/` plus three small, well-bounded code additions. The code side already has the right seams: every `ailsa` call in a bound run passes through `LazyGroup.invoke` -> `invoke_recorded` (`src/ailsa/cli/main.py:82`, `src/ailsa/record/toolrec.py:214`) and carries the caller's agent id in `AILSA_AGENT_ID` (set by the PreToolUse hook, `hook.py:65-108`); `finalize_run` already has a `FinalizeRefused` refusal path with human-readable messages (`finalize.py:57,289-436`); `events.py` already declares `gate.result` and `validation.result` event types with no writer (`events.py:171,188`); the mechanics report already builds the full sender -> receiver message matrix (`mechanics.py:253-286`). No new packages are needed except torch on the two hosts for the accurate tier.

Recommended gate design: **refuse inside the ailsa CLI, not in a Claude Code deny hook.** The CLI knows the run (`current_run_for_tool`), the file bytes (sha256 identical to `lsd.input.registered.lsd_sha256`), and works the same on both routes and outside Claude Code in tests; a deny hook would have to parse free-form Bash text, and today's hook is deliberately fail-safe (always exit 0, never a decision, `hook.py:6-8,470-473`). The hook is still the only *authentic* source of caller identity (`agent_id` and `agent_type` in the payload), so keep the existing id injection and use it. Activate the gates only for runs whose `run.created.request.skill == "ailsa"` so the lean skill, plain CLI use and every non-run call stay untouched. Refusals are written as a typed event so mechanics can show them (and not count them as "unusable tool output").

The rest: rewrite the team step to named `Agent` spawns (no `TeamCreate`/`TaskCreate`; the runner sets no `CLAUDE_CODE_ENABLE_TODO_TOOLS`), add `SendMessage` to the four specialists' `tools:` frontmatter so route (a) works from the same files, replace the three fixed MAE thresholds by posterior/margin/support (add a margin field to the ranking output; none exists), add a "usable accurate tier" check to `ailsa check` and the parity fingerprint, fix the atom-index base by converting at read time for COCONUT rows and rebuild the fragment DB on Sheldon (the host copy predates 108.2 and was built through the affected path), and run the rule inventory with the existing Phase 106 script plus a private evidence table.

**Primary recommendation:** Implement the three gates in the CLI behind a "frontier run" switch, record every decision as `gate.result` events, extend `ailsa run mechanics` with channel and gate-decision fields behind a new flag (keep the Phase 107 `--gate` criteria unchanged), and treat the Claude Code deny hook as an optional second layer only after a Sheldon probe on 2.1.332.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Gate 1 (solver only after DA approval) | ailsa CLI (`lsd run`) + run record (approval event) | Skill text (DA/engineer procedure) | CLI sees file bytes and the record; text only tells agents the order |
| Gate 2 (finalize only after identity/coverage) | ailsa CLI (`run finalize`) reading run record | Skill text (who records which verdict) | `finalize_run` already validates against events |
| Gate 3 (coordinator does not compute) | ailsa CLI dispatcher (`invoke_recorded`) using `AILSA_AGENT_ID` | Claude Code PreToolUse hook (identity source; optional deny layer) | One choke point for every subcommand; hook supplies authentic id |
| Caller identity | Claude Code hook (`agent_id`, `agent_type` in payload) | Run record (`agent.spawned` id -> type table) | Env var is agent-writable; payload is not |
| Direct channels / coordinator copy | Skill text + `SendMessage` | Hook PostToolUse (records `agent.message`) | Behaviour is by instruction; recording is by hook |
| Recording and reporting of channels and gate decisions | Run record (`events.jsonl`) | `ailsa run mechanics` | Mechanics is a pure reader of the record |
| Accurate-tier readiness | `ailsa check` / `ailsa parity check` | Host environment (torch install) | Fail loudly before spawn; no silent fallback |
| Rule evidence | Planning record (`.planning/phases/109-*` + private data folder) | Skill text carries only the one-sentence reason | Public repo: no identities, dataset numbers |
| Test round | Runner chain (watchdog on vitus -> team driver on Sheldon) | Private test-set list on vitus | Compute only on Sheldon; keys only on vitus |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| (none new) | — | The phase changes skill texts and existing Python modules | — |
| torch | 2.15.0 for Python >= 3.11 (uv.lock: 2.14.1 for < 3.11) | Required by shiftpred accurate tier on both hosts | Already pinned by the project: `pyproject.toml:58-62` extra `accurate = ["shiftpred[accurate]==1.2.0"]`, `uv.lock:2438-2439` [VERIFIED: uv.lock] |

Local env: Python 3.12.12, `import torch` fails in `~/.venvs/ailsa-pinned` [VERIFIED: ran `python -c "import torch"`]. Sheldon torch state was not determined (ssh probe returned nothing) [ASSUMED absent, as D-08 says].

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `scripts/skill_rule_inventory.py` | in repo (Phase 106) | Segments skill files into rule units, matches old to new, lists lost rules; refuses to write inside the repo | FLOW-03 loss audit |
| `tests/case-benchmark/draw_eval_sample.py` | in repo (Phase 107) | Stratified draw by heavy atoms from private `index.tsv`; never reads answer columns | Extend or mirror for the complement test set |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| CLI-side refusal | PreToolUse deny hook | Authentic id, but must parse Bash text; a bug blocks every Bash call of every agent; hook is built to never fail (`hook.py:470-473`) |
| Typed `gate.result` events | Free-text `ailsa run note` with a hash | Notes need string parsing and carry no schema; typed type is already declared and renders as a table row |

**Installation (per host, owner/executor on Sheldon and vitus; NOT done in research):**
```bash
# vitus (macOS arm64, uv env):  uv pip install --python ~/.venvs/ailsa-pinned/bin/python "torch==2.15.0"
# Sheldon (Linux, CPU wheels):  uv pip install --python <venv>/bin/python "torch==2.15.0" --index-url https://download.pytorch.org/whl/cpu
```
Confirm the Linux CPU index offers exactly 2.15.0 before pinning; parity compares `libraries.torch` as MUST-EQUAL (`parity.py:48-58,79`), so both hosts must carry the same string.

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| torch | PyPI | years (PyTorch Foundation) | very high | github.com/pytorch/pytorch | not run (installing slopcheck is an install; research is read-only) | Approved by provenance: already hash-pinned in the project's own `uv.lock`; `[ASSUMED]` for the Linux CPU-index wheel until the executor verifies it |

**Packages removed due to slopcheck [SLOP] verdict:** none (slopcheck not run)
**Packages flagged as suspicious [SUS]:** none. The executor installs torch only at the version already in `uv.lock`; no other package is added.

## Architecture Patterns

### System Architecture Diagram

```
 vitus: uat_watchdog.py --route team  (quota gate 50 %, parity preflight, private cases list expanded on the command line)
        │ ssh
        ▼
 Sheldon: team_driver.py CASES  ── tmux session per case ──► blind_case_team.sh
        │                                                        │ ailsa run start --skill ailsa --interactive --blind ... -- --teammate-mode in-process
        │                                                        ▼
        │                              Claude Code 2.1.332 interactive (lead = coordinator, bypassPermissions)
        │                                  │ Agent(name=...) x4  ──►  in-process teammates (SendMessage added automatically)
        │                                  │
        │        ┌──────────────── coordinator (main) ─────────────────────────────────────────┐
        │        │ [BEGIN] pushes (SendMessage)           ▲ [*-COMPLETE] + COPY of every DA result
        │        ▼                                        │
        │   nmr-chemist ◄──(ask: re-pick/HMBC/detect)── lsd-engineer ◄══ review loop ══► devils-advocate
        │        │                                        │   (direct, both directions; DA copies result to coordinator)
        │        ▼                                        ▼
        │   ailsa pick/detect                  ailsa lsd validate --approve  ──► gate.result(approved, sha256)  (DA only)
        │                                      ailsa lsd run FILE ── GATE 1: sha256(FILE) must have approval ──► solver
        │                                                                     │
        │                         solution-analyst ◄── [BEGIN] ranking ───────┘   ailsa lsd rank --backend shiftpred-accurate
        │                               │ [RANKING-COMPLETE] (ranking id, margin rank1/rank2)
        │                               ▼
        │        coordinator: coverage gate verdict ─► gate.result(coverage)   DA G-IDENT ─► gate.result(ident)
        │                               ▼
        │                    ailsa run finalize ── GATE 2: ident recorded (+ coverage PASS if ambiguous) ──► final.declared
        │
        ▼  every ailsa call: LazyGroup.invoke ─► invoke_recorded ─► GATE 3 (role main may not pick / lsd run / lsd rank / pylsd run)
   post: ailsa run mechanics --results DIR --gate [--flow] ──► channels, copies, gate decisions, refusals
```

### Recommended Project Structure (touch list)
```
src/ailsa/skills/ailsa/{commands/case.md, agents/*.md (5), references/*.md}   # text rework
src/ailsa/record/gates.py            # NEW: pure functions: frontier-run test, role of caller, approval lookup, final-check lookup, refusal record
src/ailsa/record/toolrec.py          # gate 3 hook point in invoke_recorded
src/ailsa/cli/lsd.py                 # gate 1 in lsd_run; --approve in lsd_validate; margin in rank JSON
src/ailsa/record/finalize.py         # gate 2 in finalize_run
src/ailsa/cli/run.py                 # `ailsa run gate ...` (record a verdict) ; mechanics flag
src/ailsa/record/mechanics.py        # channel + gate fields, refusal not "unusable"
src/ailsa/readiness.py, record/parity.py   # accurate tier required for skill runs
src/ailsa/database/manager.py (+ fragments/extractor.py, prediction/stats_generator.py)  # atom-index base
tests/record/test_gates.py, tests/test_lsd_run_gate.py ...   # NEW
.planning/phases/109-*/109-RULES.md  # public inventory + removal list; private evidence TSV outside the repo
```

### Pattern 1: Frontier-run switch (gates must not touch normal CLI use)
**What:** Gates fire only when `current_run_for_tool(...)` returns a run AND that run's `run.created.request.skill == "ailsa"`. Plain `ailsa lsd run` outside a run, in a run of the lean skill (`skill=ailsa-lite`) or a manual run (`skill=None`, mode `manual`) behaves exactly as today.
**Evidence:** `runinit.py:427-435` writes `request.skill` and `request.mode`; the launcher passes `skill=SKILL_NAME` and mode `headless|interactive` (`launcher.py:255-264`); `case.md:129` calls `ailsa run init ... --skill ailsa --mode team`, which reuses the launcher's run (so the launcher's mode stays). Key on `skill`, not `mode`. [VERIFIED: code read]
```python
# gates.py (sketch)
def frontier_run(run_dir) -> bool:
    for ev in read_events(run_dir)["events"]:
        if ev.get("type") == "run.created":
            return ((ev.get("payload") or {}).get("request") or {}).get("skill") == "ailsa"
    return False
```

### Pattern 2: Caller role from the spawn table
**What:** `AILSA_AGENT_ID` is `main` (or absent) for the coordinator, a harness id for a teammate; map id -> `agent_type` through `agent.spawned` events (same rule as `mechanics._tables`, `mechanics.py:73-91`, `_agent_label` 99-105). Unknown id or no id = **unattributed: gates 1-3 do not refuse** (fail open, one `warning.raised`), because a wrong refusal of a specialist stalls the run.
**Limits (must be in the plan):** the hook injects the id only when `permission_mode == "bypassPermissions"` (`hook.py:73`); an agent can override it with its own `export AILSA_AGENT_ID=` (detected after the fact: `mechanics.py:422,533-553`, attribution `self_asserted`). Gate 3 is therefore a process guard, not a security boundary (consistent with D-03).

### Pattern 3: Approval = typed event, content-bound
`ailsa lsd validate FILE [--previous P] [--formula F] --approve` (DA only): always writes `validation.result {validator, verdict, checks}` (declared at `events.py:171`, no writer today); when no CRITICAL check (exit code 0, `lsd.py:1506-1558`) and the caller is the DA (or unattributed), also writes `gate.result {gate:"solver-input", verdict:"approved", lsd_sha256, path}`. `lsd run` (before `_begin_record`, `lsd.py:271`) reads the file bytes once, computes sha256 (same function as `copy_into_run`, `artefacts.py:72-85`, so it equals `lsd.input.registered.lsd_sha256`), and requires an approved event with that hash in the run. Any edit changes the hash and invalidates the approval. `validate` today prints an md5 only (`validate.py:1061`) and writes nothing to the record, so FOUND-05's command is the natural home but needs the record write. [VERIFIED: code read]

### Anti-Patterns to Avoid
- **Gate on the path or on the iteration number:** the engineer works in `cd iteration_NN && ailsa lsd run compound.lsd`; paths repeat across families. Bind to the content hash only.
- **Parsing Bash text in a hook to find `ailsa lsd run`:** wrapped calls (`bash x.sh`, `cd .. && ...`, `$(...)`, `xargs`) escape it.
- **Refusal exit code 1 with no event:** mechanics counts any non-zero `tool.invoked` as unusable (`mechanics.py:511`) and `run` is excluded from tool recording (`toolrec.py:21`), so a `finalize` refusal leaves no trace today.
- **Gate that raises on a record read error:** a corrupt log must fail open with a loud warning, not stall (D-03 stall risk).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Rule enumeration and old-vs-new matching | A new grep script | `scripts/skill_rule_inventory.py build/todo/check --old-dir <snapshot>` | Already segments units, flags polarity changes, guards the output folder (refuses inside the repo, `skill_rule_inventory.py` header) |
| Hash of an LSD file | A new hasher | `ailsa.record.fsutil.sha256_file` / `sha256_bytes` | Same value the record already stores |
| Agent id -> role | Parse transcripts | `agent.spawned` table (`mechanics._tables`) | Already used and tested for the message matrix |
| Refusal plumbing for finalize | New exception type | `FinalizeRefused` (`finalize.py:57`) | CLI already prints it and exits 1 (`run.py:466-468`) |
| Sample draw for the test set | Hand-picked list | `draw_eval_sample.py` strata (heavy atoms from `mf`) | Never reads answer columns; stratification already encoded |
| Posterior / margin arithmetic | New scoring | `ranking/posterior.py` `log_evidence` values (ordering uses raw log evidence, `posterior.py:79-84`) | Margin = difference of the two top log evidences; do not recompute from rounded posteriors |

**Key insight:** every piece of state a gate needs (run, role, file hash, ranking, identity verdict) is already in `events.jsonl`. A gate is a read of the log plus one refusal event; do not add a second store.

## Runtime State Inventory

Not a rename phase, but two items carry state that outlives a code edit:

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | Fragment DB on both hosts (`ailsa-fragments.db`, md5 `c23c87cc…`, rsynced 2026-11-29, `108-08-SUMMARY.md:35`) was built by `ailsa fragment build` from the pre-108.2 compound DB through `iter_compounds_with_shifts_from` (`extractor.py:396`), which feeds COCONUT 1-based `atom_index` as 0-based | **Data migration**: rebuild on Sheldon (multi-hour, checkpointed, never locally) after the code fix; then copy to vitus and re-run parity. Verify the claim first on a small sample (see Pitfall 6) |
| Stored data | Shipped `hose_stats` v5/v6 | None: built from the derived SDF path that converts correctly (`stats_generator.py:954-1212`); todo confirms |
| Stored data | `bond_pair_stats` | None: `bond_pair_generator.py:95-135` ignores the shifts |
| Live service config | Quota watchdog state/ceiling on vitus | Series flag `--seven-day-max 50` per series (default `DEFAULT_SEVEN_DAY_MAX = 30.0`, `uat_watchdog.py:186`) |
| OS-registered state | tmux sessions/server on Sheldon | None new; WR-06 asks for a private tmux socket |
| Secrets/env vars | `CLAUDE_*`/`ANTHROPIC_*` forwarded in tmux argv (`team_driver.py:830-838`) | Fix with WR-06 (env file or `env -i`) |
| Build artifacts | Installed skill (`~/.claude/ailsa/...`) vs packaged skill; parity compares `skill.files` | Re-install with `ailsa skill install ailsa --target claude --link`; fresh Claude Code session reloads agents |

## Common Pitfalls

### Pitfall 1: A gate stalls an unattended run
**What goes wrong:** the engineer edits the file after approval (DUPL/MAXS tweak, zero-solution fallback that removes a fragment DEFF), `lsd run` refuses, and the text does not say "resubmit". Or the DA is gone and nobody approves.
**How to avoid:** texts say "any edit = resubmit to the DA"; the refusal message names the hash, the missing step and the exact retry command; the test round counts consecutive refusals of one gate and fails the run on more than N (propose 3) without progress. `unavailable`-style bypass is a D-03 conflict: see Open Question 1.
**Warning signs:** two refusals of the same gate within a few events; run idle after a refusal.

### Pitfall 2: Unattributed caller
`AILSA_AGENT_ID` exists only under `bypassPermissions` (`hook.py:73`) and only when hooks are installed (launcher always; plain sessions after `ailsa run hooks install`). Without it the role is unknown. Fail open and report `unattributed` in mechanics; do not refuse.

### Pitfall 3: Refusal counted as a broken tool
Mechanics marks every non-zero `tool.invoked` as `unusable exit_code` (`mechanics.py:511`). Use a dedicated refusal exit code (propose 3) and count it as `gate_refusals`, not unusable.

### Pitfall 4: Hash race
`lsd run` hashes the file, then LSD reads it again. Read the bytes once for the check and register that same content (or re-hash after copy and compare); the window is small but real if the engineer edits during a long run.

### Pitfall 5: The skill lint and hash guard
`case.md` is 497 of the 500 lines the lint allows (`tests/test_skill_frontier.py:291-294`); removing the `TeamCreate`/task blocks frees ~60 lines but the new gate text must fit. No capital-letter emphasis (lint `test_emphasis`, line 386), no dataset numbers, no history. `tests/test_skill_frontier_record.py:133-146` pins the string `TeamCreate(` in `case.md` and orders it after `ailsa run init`: it must be rewritten in the same commit (assert the first named `Agent(` spawn instead). Regenerate `tests/skill_files.sha256` with the command in `tests/test_skill_files_unchanged.py:9` in the same commit. `INDEX.md` must link every file.

### Pitfall 6: Atom-index fix on the wrong base
`shifts.atom_index` is 1-based for COCONUT rows since DB v6 (`schema.py:10-14`, `coconut_replace.py:15,158`, `shiftpred_import.py:4,271`). NMRShiftDB rows come through `importer.py:379-383` (`colon_parts[1]`) with the source's own base (not verified here; check one NMRShiftDB row and its H count before choosing). Chosen convention: **convert at read time by `compounds.source`** in `iter_compounds_with_shifts*` (`manager.py:380-430, 1105-1152`) and test with the invariant "every COCONUT shift row, minus 1, is a carbon of the stored SMILES whose implicit H count equals `shifts.hydrogen_count`". Do not renumber stored data: v6 is published on figshare (md5-verified) and a base change would need version 7.

### Pitfall 7: Task tools do not exist on Opus 5.5
Agent files still say "claim from TaskList / TaskUpdate" (`ailsa-lsd-engineer.md:75,267,353`, `ailsa-nmr-chemist.md:27,383,397`, `ailsa-solution-analyst.md:27,335,346`, `ailsa-devils-advocate.md:55-56`). Without `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` the calls do not exist. Neither `team_driver._env_for_runner` (`team_driver.py:830-838`) nor `uat_watchdog.REMOTE_ENV` sets it (grep over src/tests/scripts: no hit). Decision: drop the task ledger from case.md and the agents (progress lives in `ailsa run note`); this keeps skill and runner consistent without a runner change.

### Pitfall 8: Address of the lead
Texts say "SendMessage to coordinator"; the docs name the lead entry `team-lead` in the team config. Mechanics treats `main`, `team-lead`, `coordinator` as coordinator aliases (`mechanics.py:24`). Whether `to="coordinator"` is accepted by the harness was not verified here (the spike runs passed with these texts, so it likely resolves). Check the matrix of one spike run (`ailsa run mechanics`) for a `specialist -> coordinator` row before rewriting; if it is empty, change the texts to `team-lead` [ASSUMED].

## Findings by question (file:line evidence)

### Q1a. Gate 1: where it lives, what it knows, where approval lives
- `lsd_run` is `src/ailsa/cli/lsd.py:206-345`. It calls `_begin_record` (`:46-82`) which uses `current_run_for_tool("lsd run")` (`resolve.py:151-180`): run found via `AILSA_RUN_DIR` (launcher sets it, `launcher.py:164`), the session pointer, or a `.ailsa-run` marker in a parent folder; returns None outside a run or after `run.finished`. So the CLI knows the run folder and (via `read_events`) every event.
- Content hash: `begin_solver_run` copies the file bytes into `iterations/itNN/` and stores `lsd_sha256 = sha256(bytes)` (`lsdrec.py:127-222`, `artefacts.py:72-85`). Compute the same hash before this call.
- How approval is reported today: DA sends `[VALIDATION-PASSED]` to the coordinator by `SendMessage` (`ailsa-devils-advocate.md:343-389`, "coordinator relays the decision to the LSD engineer" at `:389`), the coordinator writes a free-text `ailsa run note "Validation: PASSED; ..."` (`run-record.md`, "Validation" format). No machine-readable binding to a file version exists; the engineer is told "do not run the solver until it says APPROVED" (`ailsa-lsd-engineer.md:314-316`) — text only.
- `ailsa lsd validate` (`lsd.py:1484-1558`): exit 0 no CRITICAL, 1 CRITICAL, 2 unreadable; prints md5; **writes nothing to the record**. It is the natural place for the approval write (`--approve`), with `validation.result` for the checks. `gate.result` and `validation.result` are declared in `REQUIRED_PAYLOAD` (`events.py:171,188`), so no schema work; `render.py:42`/`fold.py:343` show how an event type gets a progress-log line and a fold handler (add one for `gate.result`).
- Not gated (by design): non-run use, runs with other skills, `--host` runs are gated the same way as local ones (the check precedes `_solve_on_host`). Diagnostic and control purposes need approval too; the diagnostic agent does not run the solver today (grep: no `lsd run` in `ailsa-diagnostic.md`).

### Q1b. Gate 2: finalize today and how verdicts are recorded
- `finalize_run` (`finalize.py:289-436`) checks: not finished; outcome valid; candidate present for proposal outcomes; a ranking written by `ailsa lsd rank` whose sha256 still matches, whose inputs are registered, solutions are the recorded output, and no later solve (`check_ranking`, `:156-204`, `_check_solution_file` `:121-153`). Refusals raise `FinalizeRefused`; the CLI prints `ailsa: <msg>` and exits 1 (`run.py:466-468`). **No identity or coverage check.** Outcomes needing a candidate: `proposal`, `proposal_under_determined` (`events.py:OUTCOMES_NEEDING_CANDIDATE`); gate 2 should apply to these two only (the others declare no structure).
- G-IDENT today: coordinator pushes `[BEGIN] G-IDENT` to the DA; DA answers `[G-IDENT-PASSED|FLAGGED]` to the coordinator; the coordinator writes `ailsa run note "Identity gate: <PASSED|FLAGGED>; <rationale>" --sender ailsa-devils-advocate` (`coordinator-gates.md:78-115`). Separately the analyst's deterministic `ailsa identify` writes an `identity.derived` event (`tooldata.py:185-228`, `{smiles, inchikey, verdict}`).
- Coverage verdict today: only free text in the coordinator's ledger note beginning `Multiplicity coverage:` with `gate verdict: PASS|FAIL` (`run-record.md`, "Multiplicity coverage"); the trigger is the NMR chemist's `[MULTIPLICITY-AMBIGUOUS]` message (an `agent.message` event whose text, capped 4000 chars, begins with the tag; `hook.py:199-211`) or any ledger note.
- Recommended record form: `ailsa run gate ident --verdict passed|flagged --candidate N --rationale TEXT` (DA) and `ailsa run gate coverage --verdict pass|fail --missing LIST` (coordinator), each writing `gate.result {gate, verdict, ranking_id, candidate, ...}`. Gate 2 passes when (i) a `gate.result ident` exists whose candidate/SMILES equals the declared candidate, and (ii) if any `[MULTIPLICITY-AMBIGUOUS]` message or `Multiplicity coverage:` note exists, the latest `gate.result coverage` is `pass`. Keep the ledger notes (human-readable; loop detection reads them) and have the typed event be the machine truth. Wording on stale: a verdict recorded for an earlier ranking id than the declared one does not count.
- Also record `gate.result` for the refusal itself: `finalize_run` writes nothing on refusal; add `append_event("gate.result", {gate, verdict:"refused", missing, command})` before raising (the `run` group is excluded from tool recording, `toolrec.py:21`).

### Q1c. Gate 3: identity of the caller; hook deny vs CLI refusal
- Hook facts [VERIFIED: code read]: PreToolUse is registered for `Bash` only, synchronous (`hooksettings.py:33-35`); it prepends `export AILSA_AGENT_ID=<id>` only when `tool_name == "Bash"` and `permission_mode == "bypassPermissions"` (`hook.py:65-78`), id `main` when the payload has no `agent_id`; it never emits a permission decision; `main()` always exits 0 and swallows all errors (`hook.py:448-473`, docstring `:5-8`). The CLI reads the id in `log.py:49-54` (`agent_id_from_env`) and stamps it on tool events (`log.py:308-309`). Mechanics maps ids to roles through `agent.spawned` (`mechanics.py:73-105`).
- Claude Code semantics [CITED: code.claude.com/docs/en/hooks, fetched 2026-12-07]: a PreToolUse hook can deny with `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"..."}}` or by exiting 2 with the reason on stderr; "a PreToolUse call stays blocked even if you return allow"; `deny` wins over `defer`/`ask`/`allow`; the payload for a tool call inside a subagent or in-process teammate carries `agent_id` and `agent_type` ("Agent name ... Present ... when the hook fires inside a subagent"). **The docs do not state whether deny applies under `bypassPermissions`** (the fetch said so explicitly: "Test it in your setup"), and they describe current Claude Code, not necessarily 2.1.332 [ASSUMED for 2.1.332].
- Comparison:

| Criterion | CLI refusal (recommended) | PreToolUse deny hook |
|-----------|---------------------------|----------------------|
| Caller identity | env `AILSA_AGENT_ID` (agent-overridable, only under bypass mode) | payload `agent_id` + `agent_type`, authentic |
| What it can see | argv, file bytes, full record | only Bash command text |
| Wrapped calls (`bash x.sh`, `cd && ailsa`) | caught: the CLI runs regardless of wrapper | missed unless text parsed |
| Content-bound approval (file hash) | natural | would have to re-implement path resolution and hashing |
| Tested without Claude Code | yes (unit tests with env var) | needs a hook harness |
| Headless named helpers (route a) | works (hook still injects id in bypass mode) | works if hooks run there (they do under the launcher) |
| Plain interactive use, no run | no effect (no run -> no gate) | hook is a no-op outside a bound run (`hook.py:354-371`), same |
| Failure of the gate code | exception in the CLI can fail open by design | bug blocks every Bash call of every agent; hook is built never to fail |
| Authentic against self-assertion | no (detected after the fact) | yes |

  Recommendation: CLI refusal for all three gates; keep the hook as the identity source. Optional second layer, only after a Sheldon probe proves `deny` works under bypass on 2.1.332: a hook rule that denies a Bash command containing the literal string `AILSA_AGENT_ID` (closes the self-assertion hole without parsing ailsa commands). Gate-3 deny list (first two non-option words of argv, as `toolrec._actor_name`): `pick 1d`, `pick 2d`, `pick hsqc`, `pick hmbc`, `lsd run`, `lsd rank`, `pylsd run` for role `main`. Note `lsd rank --spectrum` picks peaks inside the ranking (`lsd.py:1252-1272`): covered by `lsd rank`. `peaks decide` and `model import` record decisions, not computation; leave them open.
- Probe to run once on Sheldon (60 s): a throwaway hook with `permissionDecision: deny` for a marker command, run in an interactive session started the way the driver starts it (bypass mode, `--teammate-mode in-process`), check that the Bash call is blocked and the reason reaches the model. Only needed if the optional layer is wanted.

### Q1d. How a refusal shows up
- Today: `lsd run` refusal would be a click error (exit 1) recorded as `tool.invoked {argv, exit_code:1}` by `invoke_recorded` (it records on exit, `toolrec.py:214-242`); mechanics counts it as `unusable exit_code` (`mechanics.py:511`). `run finalize` refusal leaves **no event** (`run` is in `EXCLUDED`, `toolrec.py:21`).
- Required: a typed `gate.result {gate, verdict:"refused"|"approved"|"passed"|"flagged"|..., missing, hash/ranking id, caller_role}` for every decision, written by the gate code itself (actor kind `tool`, so the writer stamps the agent id, `log.py:308-309`); `render.py` gets a line "Gate <gate>: <verdict>"; refusal exit code 3; mechanics adds `gates: {decisions_by_gate, refusals_by_gate, max_consecutive_refusals, refusal_then_success}` and excludes exit code 3 from `unusable`. `ailsa run mechanics` entry point is `cli/run.py:809-847`; report assembly in `mechanics.py` (criteria at `:690-770`).

### Q2. Direct channels and the coordinator copy
- Recording today: PostToolUse hook, matcher `Bash|Agent|SendMessage|SubagentHandback` (`hooksettings.py:17,36`), async. `SendMessage` -> `agent.message {from: agent_id|"main", to: tool_input.to, kind:"message", text<=4000}` (`hook.py:199-211`); `Agent` -> `agent.message kind task {to: subagent_type, name, agent_id}` plus a model report (`:162-198`); SubagentStart -> `agent.spawned` (per turn, so distinct ids matter, `mechanics.py:73-91`). Mechanics `_messages` builds the sender -> receiver matrix and `specialist_to_specialist` (`mechanics.py:253-286`); the strict gate only requires `>= 1` specialist-to-specialist message (`:747-749`). The matrix key for the review loop is `lsd-engineer -> devils-advocate` and the reverse; the copy is `devils-advocate -> coordinator`.
- Text today (mismatches to fix):
  - `ailsa-lsd-engineer.md:243-251`: sends "ready for validation" to `devils-advocate` directly (good) and may "ask nmr-chemist" (good).
  - `ailsa-devils-advocate.md:343-389`: receives from the engineer, but the verdict goes **to the coordinator**, "the coordinator relays the decision" (`:389`); and `case.md:238-246` spawn prompt says the same. This is hub-and-spoke for the verdict: must change to "reply to the lsd-engineer directly and copy the coordinator".
  - `case.md:236-247` prompt for the DA: "act only on requests from lsd-engineer or the coordinator"; add the NMR-chemist channel for DA and engineer; add that nobody else messages the NMR chemist (D-01).
  - No agent file has `SendMessage` in its `tools:` list (frontmatter of all five). In-process teammates get it automatically [CITED: docs agent-teams "Use subagent definitions for teammates"]; route (a) named helpers do not (`107-RESEARCH.md:106`), which is why `make_spike_agents.py` injects it. **Add `SendMessage` to the four specialists' `tools:`** so both routes run from the same files; harmless in-process.
- Message formats (discretion; propose): engineer -> DA: `[REVIEW-REQUEST] iteration <NN>; file <abs path>; sha256 <first 12>; previous <abs path>; changes <one line>`. DA -> engineer: `[VALIDATION-PASSED]` / `[VALIDATION-BLOCKED]` (existing tags and bodies, `ailsa-devils-advocate.md:272-310`), and the same text to the coordinator with the prefix `[COPY]`. Approval is not the message: it is `ailsa lsd validate --approve` before the PASSED message, so the record holds the machine truth.
- Recurring identical objection: `loop-patterns.md` has five patterns (ELIM thrash, zero-solution, explosion, churning, quality convergence) + multiplicity coverage; none watches the DA loop. Add one pattern "Review loop stalls": the same BLOCKED concern text (same CRITICAL check id from `lsd validate`) in two consecutive `[COPY]` messages for the same iteration. Machine-readable hook: the `validation.result` event's `checks` list (ids) lets the coordinator (and mechanics) compare without parsing prose. The coordinator reads `ailsa run render` for it (`monitoring.md`), which already shows messages without text; therefore `validation.result` must render check ids.

### Q3. Team step for Claude Code 2.1.332
Facts: [VERIFIED: 107-SPIKE.md § Team creation, 107-RESEARCH.md:104,262-274] teams form when the lead calls the `Agent` tool with a `name` while `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, in an interactive session; `TeamCreate`/`TeamDelete` are absent; task tools need `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` on current models. [CITED: code.claude.com/docs/en/agent-teams, fetched 2026-12-07]: "Claude launches a teammate when it calls the Agent tool with a name while agent teams are enabled"; "Agents without the Task tools coordinate through messages instead"; in non-interactive `-p` mode named subagents run as ordinary subagents; any teammate/named subagent can message another by name.
How the step should read (rewrite of `case.md:145-309`):
1. Delete Steps 1-2 (`TeamCreate`, `TaskCreate`) and Step 3's `team_name`; keep the push protocol (evidenced) minus every `TaskList`/`TaskUpdate` mention (`case.md:154-164`, `monitoring.md:24-35,157-247`, `references/monitoring.md` task blocks).
2. Spawn four named teammates with `Agent(name="nmr-chemist" | "lsd-engineer" | "solution-analyst" | "devils-advocate", subagent_type="ailsa-<role>", prompt=...)`; no `model` argument (existing rule, `case.md:191`; models follow the lead / `CLAUDE_CODE_SUBAGENT_MODEL`, which the driver forwards if set — keep the model-disclosure gate).
3. Frontmatter `allowed-tools` (`case.md:4-17`): drop `TeamCreate`, `TeamDelete`, `TaskCreate`, `TaskList`, `TaskUpdate`; list `Agent` (the tool name in 2.1.332: the hook matches `Agent`, `hooksettings.py:17`; whether the old `Task` alias is still accepted in `allowed-tools` was not checked [ASSUMED], so list both or test) and `SendMessage`.
4. Prerequisite step keeps `echo $CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` = 1 (`case.md:115`); the launcher sets it for interactive runs (`launcher.py:166-168`).
5. Termination: drop `TeamDelete` and the `~/.claude/teams` cleanup (`case.md:490-494`); keep shutdown requests (`SendMessage type="shutdown_request"`, in-process teammates die with the process, `107-RESEARCH.md:292`).
6. Headless fallback (route a): same texts; the only differences are the existing "headless caveat" (`case.md:266-287`, drive stages inline, no waiting for wake-ups) and `SendMessage` in agent `tools:`. The route-(a) fence (`make_spike_agents.py` NAMED_HELPERS_FENCE) states what the skill should now say itself: LSD engineer sends each round to the DA, who answers the engineer directly; anyone may ask the NMR chemist. Move that sentence into the skill and shrink the fence.
7. Runner agreement: `blind_case_team.sh:116-118` FENCE says "Work as a team of named teammates that message each other directly ... finalize ... close"; add one sentence "a refused command is a normal result: do the named missing step and retry". The driver forwards `CLAUDE_*`/`ANTHROPIC_*` and `*_DATABASE` only (`team_driver.py:830-838`); no change needed because the skill no longer needs the task env var. If the owner later wants task tools, set `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` in `REMOTE_ENV` (`uat_watchdog.py:100-`), not in the skill.

### Q4. Rule inventory: where rules live, counts, method
Measured with the repo's own segmenter (`scripts/skill_rule_inventory.py` `segment`, `EMPH_RE`, `NORM_RE`), CHANGELOG excluded:
- 28 markdown files, **1,702 units**, **726 normative** (must/never/always/only/before/after/if…), **339 emphasis-bearing** (must/never/always/mandatory/critical/only/exactly…). CASE-flow files without the other commands (dereplicate, help, predict, sanitise, status, INDEX): about 1,500 units, 673 normative.
- By file (units / emphasis / normative): `case.md` 120/32/85; `ailsa-devils-advocate.md` 108/40/60; `ailsa-nmr-chemist.md` 145/36/68; `ailsa-solution-analyst.md` 105/22/36; `ailsa-lsd-engineer.md` 95/12/40; `ailsa-diagnostic.md` 103/8/23; `lsd-reference.md` 119/22/44; `inventory-validation.md` 73/34/50; `validation-checks.md` 72/25/43; `monitoring.md` 80/8/37; `advisory-templates.md` 77/8/36; `run-record.md` 65/15/23; `constraint-inventory.md` 61/11/20; `lsd-search.md` 35/10/19; `coordinator-gates.md` 25/9/18; `loop-patterns.md` 46/5/10; the two `diagnose-*` files 70+70 units / 3+3 / 15+17.
- Categorisation (by file; rough shares of the 673): process and coordination (case.md, monitoring, intervention, advisory-templates, coordinator-gates, loop-patterns, run-record, multiplicity-ambiguity) about 210; LSD-semantics (lsd-reference, lsd-search, constraint-inventory, inventory-validation, validation-checks, diagnose-*, DA/engineer LSD parts) about 300; chemistry/NMR (nmr-chemist, nmr-basics, analyst plausibility checks) about 160. History-driven rules are not separable by count: public texts carry no history (lint `test_history`), so the history lives only in git log (51 commits touch the skill tree), the skill CHANGELOG (202 lines), phase SUMMARY/VERIFICATION files, `.planning/CASE-UAT-LOG.md` (28 KB, local, gitignored; not read in this research) and `docs/BENCHMARK.md`.
- Practical method: (1) tag the starting commit `skill-pre-109` and snapshot the tree outside the repo; (2) run `skill_rule_inventory.py build --old-dir <snapshot>` against the reworked tree at the end as the **loss audit** (every old unit is found, reworded or listed lost; output goes outside the repo, the script refuses inside); (3) author the inventory at **rule level** (a rule = one prohibition/obligation with its reason, merging the unit-level duplicates), starting with the 339 emphasis units and every `never/must/always` unit in process and LSD files; (4) record per rule: id, file, rule (short), failure prevented (one sentence, public-safe), evidence class (`run-record` | `measurement` | `phase-report` | `lsd-necessity` | `chemistry-necessity` | `none`), decision keep/remove. Public file `.planning/phases/109-rework-the-case-workflow/109-RULES.md` holds those columns and the **removal list** (rule + one sentence); the **private evidence TSV** (outside the repo, e.g. `~/Dropbox/develop/data/skill-rule-inventory-109/evidence.tsv`) holds the exact pointers (UAT-log entry, run id, phase report path, dataset number). (5) The skill text carries only the one-sentence reason in prose, no pointer. (6) Christoph's standing rule (STATE.md): do not propose to keep a rule without showing him the affected entries with metadata; the executor presents the evidence table for the borderline set, not the whole list.
- Evidence sources the executor can use: UAT log (local), `docs/BENCHMARK.md`, `108.1-MEASUREMENT.md`, `108.2-MEASUREMENT.md`, phase SUMMARY/VERIFICATION files (e.g. 106.2-*, 88 multiplicity, 87 identity, 86 ranking), the 106 reasons TSVs (`~/Dropbox/develop/data/skill-rule-inventory-106/reasons-*.tsv`: the earlier pass already recorded reasons per emphasis unit; reuse them), `git log -S` on the rule text, run records of the Phase 107 spike and the benchmark (private).

### Q5. Fixed thresholds in the skill and their replacement
| Where | Threshold | Replacement |
|-------|-----------|-------------|
| `ailsa-solution-analyst.md:75-85` "Quality Tiers" table (MAE <2.0 / 2.0-3.5 / 3.5-5.0, matched %) | MAE tiers -> Quality/Confidence | Remove table; confidence from posterior, margin, per-carbon status/sigma, matched count as plain facts |
| `ailsa-solution-analyst.md:132` "quality: from MAE alone"; message template fields `Quality:` (`:300-318`) | label from MAE | Drop the label; keep MAE as field |
| `ailsa-solution-analyst.md:194,200` per-atom "Prediction quality High <2.0 / Medium 2.0-3.5 / Low >3.5"; downgrade rule "MAE > 3.5 for any atom -> Low" | per-atom MAE tiers | Use the per-carbon `sigma` and `status` (`ok`/`low support`/`unknown environment`) from the ranking JSON (`lsd.py:726-736`) |
| `ailsa-nmr-chemist.md:303,309` "HOSE prediction quality" tiers and downgrade | same | Remove; the NMR chemist no longer judges prediction quality (it also says "HOSE", stale since shiftpred) |
| `loop-patterns.md:80` OR trigger "best MAE > 4.0 ppm AND solution_count <= 20" | 4.0 ppm | Remove; primary criterion (all top-3 implausible/questionable, `:67-69`) stays |
| Tool output: `RankedSolution.quality_label` cuts 2.0/3.5/5.0 (`ranking/models.py:112-125`), emitted as `"quality"` in nearest-line JSON (`lsd.py:709`) and in the text line (`:769`) | tool-side label | Decide: keep (tools report; the skill just stops citing it) or drop the key. Recommendation: keep the field, remove every skill mention; deleting a JSON key is a compatibility break for other consumers |
Other fixed numbers that are not ppm/MAE but belong in the rule inventory: sp2 >80 % / mixed 40-60 % (`ailsa-nmr-chemist.md` hybridisation rules), 1.5x intensity-symmetry ratio, "<=10 solutions -> rank", ">50 solutions -> deferred conversion", intervention cap 10, `--tolerance 3.0` default. Not touched by D-07.
- Margin: **no rank-1/rank-2 margin exists in the output** [VERIFIED: grep `margin` in src/ailsa: only visualization code]. Both ranking paths carry `posterior` and `log_evidence` per candidate (`ranking/assigned.py:53-70`, `lsd.py:719-723`), `mae`, `within_tolerance`, `max_error`. Add a top-level `margin` block to the `--assigned` JSON (`lsd.py:1103-1112` `data`), to the nearest-line JSON (`:696-747`), and to the recorded ranking artefact (`rankrec.py:239-309` `build_ranking_artefact`, `:443-508` nearest-line): `{ "log_evidence_gap": e1-e2, "posterior_1": p1, "posterior_2": p2, "mae_gap": mae2-mae1, "n_candidates": n }` (compute from raw `log_evidence`, `posterior.py:79-84`; `null` when fewer than 2 candidates or HOSE backend). Add it to the text output as one line. Cheap, one shared helper, tests with two- and one-candidate sets. This resolves the near-tie todo ("report the MAE margin between rank 1 and 2") and the rank-2 todo ("report the margin instead of a single winner").

### Q6. Accurate tier (D-08)
- Skill calls: both ranking calls take `--backend shiftpred-accurate` (`lsd.py:1161-1167`; resolver in `ailsa.prediction.resolver`, `DEFAULT_BACKEND` fast). Places to change: `ailsa-solution-analyst.md` CLI blocks (`:98-126` assigned, cross-check `:119-135`), `monitoring.md:219-220`, `lsd-search.md` (union ranking), `coordinator-gates.md` reopen template, `commands/predict.md:8` (stays default fast for `/ailsa:predict`: D-08 says only the skill's ranking calls). No `--solvent` (D-08).
- `ailsa check` today: `shiftpred` required (fast tier + all model checksums), `shiftpred-accurate` **optional**, a `warn` when torch is missing (`readiness.py:219-255`, `_PROBES` `:425`). The coordinator's first step reads the JSON and stops only on `fail` (`case.md:116-122`). Needed: a way to make the accurate tier required for skill runs without breaking ordinary users: recommended `ailsa check --require-accurate` (or `--for-skill`), which turns the item into `required=True/fail` with the fix text, and the coordinator calls it; the CLI default and plain `ailsa check` stay as they are. Test: with torch absent, exit 1 and the fix line; with a fake predictor that loads, exit 0.
- Parity: `KEY_LIBRARIES` includes `torch` (`parity.py:48-58`) and `libraries` is MUST-EQUAL (`:79`), so a torch mismatch or absence on one host already FAILs; but `_prediction_section` loads only the **default (fast)** predictor and verifies model checksums for both tiers (`:257-273`), i.e. it never proves the accurate tier loads. Add `accurate_loads: bool` (and `torch_version`) by constructing `ShiftpredPredictor("accurate")` and predicting `CCO` (as `readiness._probe_shiftpred_accurate`, `:239-255`); a failure is a probe error (exit 2), consistent with the parity contract. Note the review CR-01 fix (probe errors never read as equal) must hold for the new field.
- Getting torch in: `uv.lock:2438-2439` pins torch 2.15.0 for Python >= 3.11; local env is Python 3.12.12 [VERIFIED]. Both hosts need the same torch version string; Linux should take the CPU index (`pyproject.toml:59-60`, `docs/INSTALLATION.md:149-152`). Predictions of the accurate tier on macOS arm64 versus Linux x86 CPU may differ at floating-point level; the ordering decision is robust but the executor should compare the top-5 `log_evidence` of one fixed candidate set across hosts once, as part of the parity step [ASSUMED nothing larger than 1e-4; unmeasured]. Document the pinned torch in `docs/BENCHMARK.md` "Environment from Phase 107 on" (`:103-112`).

### Q7. FLOW-02 mismatches (skill text vs tools now)
Commands exist as the NMR chemist's table says (`ailsa detect hybridisation|neighbours SHIFT_PPM`, `hhb FORMULA`, `aromatic-cosy SHIFTS`; checked with `--help` on the pinned env). Concrete mismatches and gaps:
1. Skill never says which database the statistics come from. Since v6 the detection data are the shiftpred-based v6 `hose_stats` (7,971,325 entries) and the rebuilt `bond_pair_stats` (38,145 rows, CLAUDE.md). The texts quote probabilities as thresholds (`sp2 > 80 %`, `'mandatory' >= 0.95`, `'forbidden' < 0.01`) calibrated on the old statistics; `108.2-MEASUREMENT.md` found the detection log-loss within +0.0023, so the thresholds need no change, but the rule inventory must give each a failure sentence or drop it. The v6 todo `2026-12-06-coconut-v6-detection-logloss.md` is context only.
2. `detect hhb` now reports "no data" when the table is missing (FOUND-02), not `has_data: true` with empty lists. The NMR chemist text ("Always run hhb for formulas with 2+ heteroatoms", `:92`, interpretation `:210ff`) has no branch for "no data"; add: no data = no exclusion, report it.
3. Fragment search: the engineer's step 5 (`ailsa-lsd-engineer.md:291-305`) and `lsd-search.md` already pass `--formula` and describe the size guard and `heavy_atom_fraction` (matches `cli/fragment.py:139-370`: guard excludes fragments with as many heavy atoms as the molecule, `:299`). Gaps: (a) no text says what to do when `fragment search` errors because `LUCY_FRAGMENTS_DATABASE` is missing or wrong (the prerequisite check covers presence, `readiness.py:347`); (b) the decision rule "take the best fragment unconditionally, `--top 1`" has no stated failure it prevents and the fragment DB content is suspect until rebuilt (see atom-index); (c) the `[ITERATION-COMPLETE]` fields `Fragment search:`/`Fragment file:` are required by the coordinator (`case.md:354-356`): keep.
4. Detection is "run once per compound, before the first LSD iteration" (`ailsa-nmr-chemist.md` after the intensity-symmetry block) but D-01(b) adds re-analysis requests from the engineer/DA: add that re-running detection on request is allowed and goes back as an answer to the asker (copy to the coordinator is not required: only the review loop copies).
5. NMR chemist text still says "HOSE prediction quality" and "HOSE" in several places while ranking is shiftpred (`:303`); `ailsa-solution-analyst.md:226-227` carries the credit text correctly.
6. `lsd-reference.md:280` "HOSE-based ranking discriminate": stale wording; rewrite as shiftpred posterior ranking.
7. `commands/predict.md` is consistent (fast default); keep.

### Q8. Folded todos
- **Team driver robustness** (`2026-11-29-team-driver-robustness.md`, fixes sketched in `107-REVIEW.md`, bodies read above): WR-01 launcher's `run.bound` counts as harness started (`team_driver.py:85,287,455-478`) -> use the first event whose actor is not the launcher (or the first `session.started`) for `first_seen`; WR-02 failed `ps` = launcher gone (`:151-168,418-428,506-517,580-584`) -> `ps_table()` returns `None` on failure, skip the round, no liveness decision (also in `_wait_gone`, `_end_sequence`, `sweep_run.candidates()`); WR-03 re-run adopts old folder/pid (`:256-265,296-301,369-376,413-436`) -> refuse to start when `case_results/ailsa-runs` holds runs or `launcher.pid` exists, delete a stale pid file, compare argv tokens exactly; WR-04 `.` in case names (`:65,345-347,429-431,586-588`) -> `NAME_RE` to `^[A-Za-z0-9_-]+$` or map `.`->`_` for the session only; WR-05 snapshot cap 2000 (`:86,438-442,612-618`) -> prune dead/changed pids every poll; WR-06 env in tmux argv + stale server variables (`:125-130,846-855`) -> private socket `tmux -L ailsa-bench-<pid>` (also for `kill-server`), env via a 0600 file sourced by the runner or `env -i` allow-list, never values in argv. Plus: `stop.wait(poll_s)` instead of `time.sleep` in `_drive`. Re-validation = the test round (D-10/D-11). All have unit tests in `tests/test_team_driver.py` (extend test-first).
- **Atom-index base**: see Pitfall 6 and the Runtime State Inventory. Sites: `manager.py:380-430` (`iter_compounds_with_shifts`), `:1105-1152` (`iter_compounds_with_shifts_from`) feed `stats_generator.py:374-411` (`generate_all`, uses `GetAtomWithIdx(atom_idx)` at `:399,411`) and `extractor.py:396-413,483-490`; `extractor.extract_fragments_for_compound` takes `(atom_index, shift)` as RDKit indices (`:226-229`). Fix in the two iterators (single choke point: add `source` to the SELECT and subtract 1 for `source = 'coconut'`), leaving `shiftpred_import.py` (writes 1-based by design, `:271`) and the derived-SDF path untouched. Test file: `tests/test_database_shiftpred_import.py` / `tests/test_database.py` style with a tiny temp DB (one COCONUT row, one NMRShiftDB row) asserting element = C and `hydrogen_count` = implicit Hs of `GetAtomWithIdx(idx)`; a second test that `fragment build --sample` on that DB attaches the shift to the intended carbon. `bond_pair_generator` is not affected.
- **shiftpred regressions (three todos)**: resolved by D-08 plus the margin field. Add to the analyst's text: when `margin.log_evidence_gap` is small or `mae_gap` is below the typical shiftpred error, present rank 1 and rank 2 as a near tie in the declaration draft (`--alternative 2:not_excluded` exists in `finalize`, `finalize.py:231-243`). No numeric cutoff in the skill (D-07 spirit): the analyst reads the gap and the per-carbon sigma.
- **Three DB-switch notes**: context only; close the todos at phase end.

### Q9. Test round: strict gate, runner chain, private list
- Chain [VERIFIED: code]: `scripts/uat_watchdog.py` (on vitus; quota gate, parity preflight `parity_preflight` `:1118-1150`, `--route team` picks `REMOTE_HARNESS_TEAM`, `launch()` `:1066-1100`) -> ssh Sheldon -> `tests/case-benchmark/team_driver.py CASES -k N --mode full --results DIR` (reads `CASE_DATA_DIR`, `CLAUDE_MODEL`, `CLAUDE_BIN`; refuses results folders inside a git tree, mixed models) -> per case a tmux session running `blind_case_team.sh` -> `ailsa run start <dataset> --skill ailsa --interactive --blind --model ... -- --teammate-mode in-process --append-system-prompt FENCE` (`blind_case_team.sh:132-138`). Post: the driver writes `driver.json`/`postcheck.json`; `ailsa run mechanics --results DIR --gate --expect-model claude-opus-5-5` reports the eleven criteria (`mechanics.py:690-770`). Defaults: `max_nudges 0`, `max_resumes 0`.
- What must change for D-11: (1) mechanics: new `channels` block from the existing matrix: counts `lsd-engineer -> devils-advocate`, `devils-advocate -> lsd-engineer`, `devils-advocate -> coordinator` (copies), `lsd-engineer|devils-advocate -> nmr-chemist`, and **forbidden** directions (analyst <-> nmr-chemist, DA -> analyst) as a warning count; (2) `gates` block from `gate.result` events; (3) flag `--flow` adding criteria `review_loop_both_directions` (>= 1 each way), `da_results_copied` (every `[VALIDATION-*]` message to the engineer has a copy to the coordinator within the same iteration, matched by tag in `agent.message.text`), `gate_decisions_recorded` (>= 1 approved gate-1 decision per solver iteration; gate-2 decision present for a proposal), `no_gate_stall` (no run ends within 3 events after a refusal; max consecutive refusals of one gate <= 3). Keep `--gate` untouched so Phase 110 stays comparable; `--gate --flow` for the test round. Note review CR-02 (cases without a run folder must fail the gate) is already fixed by the 107 review pass.
- Private test set: names go on the command line (`--cases ...`, `uat_watchdog.py:1196`) or into the driver's positional args; they are expanded on vitus from a local file, e.g. `uat_watchdog.py --route team --results-dir <new folder> --seven-day-max 50 --cases $(cat ~/Dropbox/develop/data/nmrdata/phase109-testset/cases.txt)`; the list never enters the repo nor Sheldon (Sheldon sees only case folder names that already exist under `case-data`; no answers are there). Draw the list with `draw_eval_sample.py` logic (reads `case, mf, experiments` and scorecard verdict only, outputs outside any git tree): complement of {sample ∪ spike}, three spike datasets + 3-4 small (<= 20 heavy atoms) + 3-4 large (>= 26 heavy atoms, from `mf`), one new small script or a `--test-set` mode with a synthetic-data unit test; the heavy-atom stratum comes from the formula in the dataset (`molecularformula.txt`), never from an answer key. Do not read `*/grading/`. Code reaches Sheldon by `git bundle` + fast-forward (never push); parity preflight must pass with the new torch (no waivers).
- Results folder naming and quota: one fresh folder per series (watchdog refuses mixed models/paper folders, `check_results_dir`), `--seven-day-max 50` for this series only, all runs Opus (`REMOTE_ENV["CLAUDE_MODEL"]="claude-opus-5-5"`, `uat_watchdog.py:105`).

## Code Examples

### Content-bound approval check (sketch, `src/ailsa/record/gates.py`)
```python
# Source: derived from lsdrec.py:127-222 (hash), finalize.py:61-64 (payload helper), log.py:49-54 (agent id)
def approved(run_dir, sha256: str) -> bool:
    last = None
    for ev in read_events(run_dir)["events"]:
        p = ev.get("payload") or {}
        if ev.get("type") == "gate.result" and p.get("gate") == "solver-input" and p.get("lsd_sha256") == sha256:
            last = p.get("verdict")          # latest decision for this exact content wins
    return last == "approved"

def refuse(run_dir, gate: str, missing: str, **extra) -> NoReturn:
    append_event(run_dir, "gate.result", {"gate": gate, "verdict": "refused", "missing": missing, **extra},
                 actor={"kind": "tool", "name": "ailsa gate"})
    click.echo(f"ailsa: {gate} refused: {missing}", err=True)
    raise SystemExit(3)
```

### Where Gate 3 attaches
```python
# src/ailsa/record/toolrec.py:214  invoke_recorded(invoke, ctx): after `ref` is resolved and before `invoke(ctx)`
if ref is not None and frontier_run(ref.run_dir) and caller_role(ref.run_dir) == "main":
    words = [a for a in argv if not a.startswith("-")][:2]
    if words in COORDINATOR_DENIED:          # [["pick","1d"], ["pick","2d"], ["pick","hsqc"], ["pick","hmbc"],
        refuse(ref.run_dir, "coordinator", ...)   #  ["lsd","run"], ["lsd","rank"], ["pylsd","run"]]
```

### Mechanics: refusal is not an unusable tool result
```python
# mechanics._tools: before `bad(label, "exit_code")` (mechanics.py:511)
if code_ == GATE_REFUSED_EXIT:     # 3
    row(label)["refused"] += 1; refusals += 1; continue
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `TeamCreate` + `Task(team_name)` | named `Agent` spawns, flag `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, interactive | observed 2.1.331/2.1.332, documented in agent-teams page | rewrite team step; no team-creation call |
| Shared task list as ledger | Task tools absent on Opus 5.x unless `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` | v2.1.233+ [CITED: tools-reference via 107-RESEARCH] | drop `TaskCreate/List/Update` from skill |
| MAE-ordered ranking and MAE quality tiers | posterior order; MAE a reported field | 108.1 (skill text 0.2.2) | tiers must go (D-07) |
| Free-text gate verdicts in notes | typed `gate.result` events (type already declared) | this phase | machine-checkable, mechanics-visible |

**Deprecated/outdated:** `lucy`-era wording ("HOSE prediction quality"), `Task(team_name)` mentions in all five agent files (`Spawned by ... via Task(team_name)`, line 18/19), the `make_spike_agents.py` `--agents` workaround once `SendMessage` is in the agent files.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | PreToolUse `deny` blocks a Bash call under `bypassPermissions` on 2.1.332 | Q1c | Optional second layer would not work; CLI gates unaffected |
| A2 | `to="coordinator"` resolves as a recipient in the in-process team (else it must be `team-lead`) | Pitfall 8 | Specialist messages to the coordinator fail; spike evidence suggests they worked |
| A3 | `allowed-tools: Task` is still an alias for the `Agent` tool in 2.1.332 | Q3 | Spawn blocked by permissions; list both or test |
| A4 | Sheldon has no torch today | Standard Stack | Executor finds it present: skip install, still pin version |
| A5 | The Linux CPU index offers torch 2.15.0 | Standard Stack | Pin a different identical version on both hosts and update parity/doc |
| A6 | Accurate-tier outputs agree across macOS arm64 and Linux CPU to ~1e-4 | Q6 | Cross-host rankings could differ in near ties; measure once |
| A7 | Host fragment DB (md5 c23c87cc...) was built from COCONUT rows through the 1-based-as-0-based path | Runtime State | Rebuild unnecessary; verify with the sample test before spending Sheldon hours |
| A8 | NMRShiftDB rows store 0-based indices | Pitfall 6 | The by-source conversion would also be wrong for them; check one row |
| A9 | torch 2.15.0 wheel is hash-pinned and legitimate (slopcheck not run) | Package Legitimacy | Low: package is in the project's own lock |

## Open Questions

1. **What does "identity check recorded" mean when the DA cannot answer?**
   - Known: today the coordinator may proceed with "G-IDENT review unavailable" (`coordinator-gates.md:112-113`); D-03 says hard, no bypass.
   - Unclear: whether a coordinator-recorded `unavailable` verdict after a failed attempt counts as "recorded". Without it, a silent DA stalls an unattended run forever; with it, the gate can be passed without a review.
   - Recommendation: accept a coordinator-written `gate.result ident unavailable` only if the record shows a `[BEGIN] G-IDENT` message to the DA and no DA message afterwards; surface it as a warning in mechanics. Owner decision; the phrasing to Christoph must be self-contained (global rule).
2. **Keep or drop the tool-side `quality` label (`models.py:112-125`)?** Recommendation: keep field, stop citing it.
3. **Does the gate require the DA approval for `--purpose control/diagnostic` solves?** Recommendation: yes (simplest rule, no exception list).
4. **Does Gate 3 also deny `ailsa analyze`/`detect`?** Recommendation: no (D-04.3 names picking, solver, ranking only).
5. **Where is the lead addressed?** (Pitfall 8) Check one spike run's matrix on Sheldon before editing the texts.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `~/.venvs/ailsa-pinned` (uv, py3.12.12) | tests, CLI | yes | 3.12.12 | — |
| torch (vitus env) | accurate tier (D-08) | **no** | — | none: D-08 says install; uv.lock pin 2.15.0 |
| torch (Sheldon) | accurate tier | unknown (probe empty) | — | install CPU wheel, same version |
| LSD/outlsd, hosegen, DB, fragment DB (vitus) | full tests | present per 108 verification | LSD 3.5.3 | — |
| Claude Code 2.1.332 on Sheldon | test round | present per BENCHMARK.md | 2.1.332 | — |
| ssh to Sheldon | test round, rebuild | reachable from vitus per memory; one probe here returned nothing | — | `sshsheldon` alias |
| `pip` in the pinned env | none | no (`No module named pip`) | — | `uv pip` |
| `uv` | installs | yes (`/opt/miniconda3/bin/uv`) | — | — |

**Missing dependencies with no fallback:** torch on both hosts (install is part of the phase; not done in research).
**Missing dependencies with fallback:** none.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (pinned env `~/.venvs/ailsa-pinned`) |
| Config file | `pyproject.toml` / `.planning/config.json` `workflow.test_command` |
| Quick run command | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_lite.py tests/test_skill_frontier.py tests/test_skill_files_unchanged.py tests/test_cli_skill.py tests/test_skill_frontier_record.py tests/test_freeze.py tests/test_benchmark_scripts.py tests/test_cli_database_help.py -q` (from config) |
| Full suite command | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest -q` (over one minute: run on Sheldon, not locally) |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FLOW-01 | Gate 1: refuses unapproved/edited file, passes approved file; unaffected outside a run and for non-frontier runs | unit (CliRunner + temp run) | `pytest tests/test_lsd_run_gate.py -q` | Wave 0 |
| FLOW-01 | Gate 2: refuses proposal without ident/coverage verdict; passes with them; stale-ranking verdict ignored | unit | `pytest tests/record/test_finalize_gates.py -q` | Wave 0 |
| FLOW-01 | Gate 3: `main` refused for pick/lsd run/lsd rank/pylsd run; specialists and unattributed pass | unit | `pytest tests/record/test_gate_coordinator.py -q` | Wave 0 |
| FLOW-01 | gate fails open on unreadable log (warning, no stall) | unit | `pytest tests/record/test_gates.py -k open -q` | Wave 0 |
| FLOW-01 | `gate.result`/`validation.result` render and fold; mechanics `channels`/`gates`/`--flow` criteria; refusal not unusable | unit | `pytest tests/record/test_mechanics.py -k "flow or gate or channel" -q` | extend existing |
| FLOW-01 | `ailsa lsd validate --approve` writes validation.result and approval; DA-only | unit | `pytest tests/test_lsd_validate.py -k approve -q` | extend existing |
| FLOW-01 | skill texts: no `TeamCreate/TaskCreate`, named `Agent` spawns, `SendMessage` in agent tools, DA replies to engineer + copies coordinator | grep-contract | `pytest tests/test_skill_frontier_record.py tests/test_skill_frontier.py -q` | rewrite `test_init_before_first_spawn` |
| FLOW-01 | hash manifest regenerated | guard | `pytest tests/test_skill_files_unchanged.py -q` | exists |
| FLOW-02 | margin block in both ranking JSONs and the recorded artefact; null for HOSE/one candidate | unit | `pytest tests/test_ranking_posterior.py tests/record/test_rankrec.py -k margin -q` | extend |
| FLOW-02 | `ailsa check --require-accurate`: exit 1 without torch, 0 with loadable tier | unit | `pytest tests/test_cli_check.py -k accurate -q` | extend |
| FLOW-02 | parity fingerprint has `accurate_loads`; probe failure -> exit 2 | unit | `pytest tests/record/test_parity.py -k accurate -q` | extend |
| FLOW-02 | atom-index invariant (COCONUT row -1 is a carbon with the stored H count); fragment build attaches shift to intended carbon | unit | `pytest tests/test_database.py tests/test_fragment_extractor.py -k atom_index -q` | Wave 0 |
| FLOW-02 | detection `hhb` no-data branch present in skill text | grep-contract | `pytest tests/test_skill_frontier_record.py -q` | add assertion |
| FLOW-03 | every kept rule has a reason, inventory complete; loss audit clean; removal list present | script check | `python scripts/skill_rule_inventory.py check --lost-only --out <private dir>` (outputs outside repo) | exists (106) + new `109-RULES.md` |
| FLOW-03 | lint: size < 500, TOC, no history/datasets/capital emphasis, answer scan | existing lint | `pytest tests/test_skill_frontier.py tests/test_skill_answer_scan.py -q` | exists |
| Folded | team driver WR-01..06 | unit | `pytest tests/test_team_driver.py -q` | extend test-first |
| Phase gate | test round: 6-10 runs, `ailsa run mechanics --results DIR --gate --flow --expect-model claude-opus-5-5` all true | integration on Sheldon | via watchdog `--route team` | runs at end |

### Sampling Rate
- **Per task commit:** the project quick command above plus the single new test file of the task (each under a minute locally).
- **Per wave merge:** `pytest tests/record tests/test_team_driver.py -q` locally if under a minute, else on Sheldon.
- **Phase gate:** full suite on Sheldon green, then the test round, then `/gsd-verify-work`.

### Wave 0 Gaps
- [ ] `tests/record/test_gates.py` (+ `test_finalize_gates.py`, `test_gate_coordinator.py`, `tests/test_lsd_run_gate.py`): fixtures that build a temp run with `run.created.request.skill == "ailsa"`, `agent.spawned` events and `AILSA_AGENT_ID` env
- [ ] fixture for a COCONUT-style and an NMRShiftDB-style row for the atom-index test
- [ ] torch install on vitus and Sheldon (executor, with owner's go-ahead for Sheldon work)
- [ ] a spike-run `mechanics` matrix check for the lead address (Open Question 5)

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | — |
| V3 Session Management | partly | run binding by session pointer / `AILSA_RUN_DIR` (existing); gates read only the bound run |
| V4 Access Control | yes | role gate keyed on spawn-table role; fail open when unattributed; document it is not a boundary against a hostile agent |
| V5 Input Validation | yes | file hash from raw bytes; `AGENT_ID_RE` (`log.py:46`); event text capped (`TEXT_CAP`); `shlex.quote` in the hook line (existing) |
| V6 Cryptography | no | sha256 via hashlib only; never hand-roll |
| V7 Logging | yes | refusals and approvals as typed hash-chained events (`prev` chain, `events.py` envelope) |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Agent sets its own `AILSA_AGENT_ID` to pass gate 3 / forge DA approval | Spoofing | detect (`agent_id_overrides`, attribution `self_asserted`, `mechanics.py:422,533-553`); optional literal-string deny in the hook after probe A1; record shows the override |
| Edit-after-approval (TOCTOU) | Tampering | content hash read once; approval keyed to hash; re-hash at register time |
| Stalled run by defective gate | Denial of service | fail open on gate infrastructure errors; tests incl. approved path; test-round criterion `no_gate_stall` |
| Secrets in tmux argv on a shared host | Information disclosure | WR-06: env file 0600 / `env -i`; private tmux socket |
| Compound identities or dataset numbers leaking into the public repo or onto Sheldon | Information disclosure | private evidence TSV and test-set list outside the repo on vitus; skill lint + answer scan (`tests/test_skill_answer_scan.py`); results folders outside git trees (`gitguard.py`) |
| Orphaned pool/solver processes after aborted runs | DoS (shared host) | existing leftover sweep; WR-05 pruning; `pgrep -fl` after the round |

## Sources

### Primary (HIGH confidence)
- Repo code read in this session: `src/ailsa/cli/lsd.py`, `cli/run.py`, `cli/main.py`, `record/{hook,hooksettings,toolrec,resolve,log,events,finalize,lsdrec,mechanics,parity,runinit,launcher,rankrec}.py`, `readiness.py`, `ranking/{models,assigned,posterior}.py`, `database/{manager,schema,importer,shiftpred_import}.py`, `fragments/extractor.py`, `prediction/{stats_generator,bond_pair_generator}.py`, `tests/case-benchmark/{team_driver.py,blind_case_team.sh,draw_eval_sample.py,make_spike_agents.py}`, `scripts/{uat_watchdog,skill_rule_inventory}.py`, `pyproject.toml`, `uv.lock`
- Skill files under `src/ailsa/skills/ailsa/` (case.md, five agents, references)
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/{107-SPIKE,107-RESEARCH,107-REVIEW,107-REVIEW-FIX}.md`, `.planning/phases/108-foundation/108-VERIFICATION.md`, folded todos
- https://code.claude.com/docs/en/agent-teams (fetched 2026-12-07): named `Agent` spawn forms teammates; SendMessage added to in-process teammates; Task tools optional; `-p` spawns no teammates
- https://code.claude.com/docs/en/hooks (fetched 2026-12-07, first 200k of 300k chars): PreToolUse deny JSON and exit-2 semantics; `agent_id`/`agent_type` in subagent hook payloads

### Secondary (MEDIUM confidence)
- Hook deny under `bypassPermissions`: inferred from "PreToolUse hooks run before every tool call, whether or not it needs permission"; not stated

### Tertiary (LOW confidence)
- Sheldon torch state (no output from probe); cross-host numerical agreement of the accurate tier (unmeasured)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — nothing new except a lock-pinned torch; Sheldon state unknown
- Architecture (gate homes, event types, mechanics): HIGH — every seam read at file:line
- Pitfalls: MEDIUM-HIGH — stall and attribution risks are from code reading, not from a test round
- Hook deny semantics on 2.1.332: MEDIUM-LOW — one probe needed, only for the optional layer

**Research date:** 2026-12-07
**Valid until:** 2026-12-21 (Claude Code is pinned at 2.1.332; repo state moves with this phase)
