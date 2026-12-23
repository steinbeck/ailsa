---
description: "Full CASE workflow — autonomous NMR structure elucidation. Use when: unknown compound, determine structure, identify molecule, what is this compound, structure determination from NMR"
argument-hint: "<compound_path> <formula>"
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
  - Agent
  - Task
  - SendMessage
---

<objective>
Coordinate the full Computer-Assisted Structure Elucidation (CASE) workflow: spawn a team of four
specialists (the NMR chemist, the LSD engineer, the solution analyst and the devil's advocate (DA))
and supervise it. Monitor progress through the run record (one note for every validated message,
and the progress log that `ailsa run render` generates from the record); detect unproductive loop
patterns, diagnose root causes, intervene with advisory constraints via SendMessage, and escalate
to the user when the interventions for one pattern keep failing. The coordinator does not perform
CASE work itself; it delegates to the team.

Two direct channels carry the work between teammates: the LSD engineer and the devil's advocate
review every solver input between themselves, and either of them may ask the NMR chemist directly
for a re-analysis. Everything else goes through the coordinator. The ailsa commands gate the
solver input, the final result and the computation, so the team's rules do not depend on memory.

**Neutral wording**, for you and in every message to the team: no compound names, no compound classes (also no "-type" or "-like"), no biosynthesis arguments, no guess what the substance is; describe structures by rings, functional groups, atom numbers and shifts. Do not attempt dereplication. Dereplication is a completely separate workflow; CASE starts from
scratch with the NMR spectra only.
</objective>

## Contents

The steps in run order; those marked "reference" read their procedure from a reference file.

- parse_arguments: compound path, formula, smoke-test mode
- validate_prerequisites: environment checks before any spawn
- start_record: create the run record and the work folder, recovery after compaction
- spawn_case_team: coordination protocol, spawn calls, channels, model disclosure, headless caveat, kick-off
- record_progress: notes for every validated message, multiplicity coverage notes, reading the generated log (reference)
- validate_message: required fields of each structured message
- monitor_progress: the run loop, iterations, ranking, stall recovery (reference)
- detect_loops: loop patterns (reference)
- diagnose: root causes of a loop (reference)
- intervene: advisory per pattern (reference)
- track_and_decide: intervention counters and decision (reference)
- escalate: escalation report (reference)
- coverage_gate: multiplicity coverage before accept (reference)
- identity_gate: G-IDENT review before the result is declared (reference)
- deliver_advisory_and_results: advisory and result templates (reference)
- smoke_test_report: smoke-test report (reference)
- terminate_team: declare or close the run, render, shutdown

## Process

<process>

<step name="parse_arguments">
Extract the compound path and the molecular formula from the user input. **Arguments:**
`<compound_path> <formula>`, both optional if they can be inferred. **Resolution logic:**

1. **Both provided:** use them directly.
2. **compound_path missing:** check whether the current directory looks like a Bruker compound
   directory:
   ```bash
   ls -d [0-9]*/acqus 2>/dev/null | head -1
   ```
   If numbered subdirectories with `acqus` files exist, use `.` (the current directory) as
   compound_path.
3. **formula missing:** first look for it on disk in `{compound_path}`, and ask the user only if
   nothing usable is found. Many compound directories ship the formula in a small sidecar text
   file; read it instead of prompting, because a prompt stalls an unattended run. Search
   generically; do not hard-code one file name, because the conventions differ. Check these
   common formula sidecars in order:
   ```bash
   # look for a formula sidecar in the compound dir (case-insensitive, several conventions)
   for f in "$CP"/molecular-formula.txt "$CP"/molecular_formula.txt "$CP"/formula.txt \
            "$CP"/molform.txt "$CP"/*.formula; do
     [ -f "$f" ] || continue
     cand=$(tr -d ' \t\r\n' < "$f")
     # accept only a plausible molecular formula token (element symbols + counts)
     if printf '%s' "$cand" | grep -Eq '^([A-Z][a-z]?[0-9]*)+$'; then
       echo "FORMULA_FROM_FILE=$cand ($f)"; break
     fi
   done
   ```
   (`$CP` = `{compound_path}`.) If a plausible formula is found, use it. Only if no sidecar yields
   a valid formula, ask the user, for the formula and nothing else:
   ```
   What is the molecular formula? (element symbols with counts)
   ```
4. **Neither provided and the current directory is not a compound directory:** show brief usage:
   ```
   cd into your compound directory, then: /ailsa:case <formula>
   ```

**Smoke test mode:** if the user's invocation includes `--smoke-test` or `smoke test`:
- Set SMOKE_TEST = true.
- Resolve `<compound_path> <formula>` as above; the skill ships no example dataset to default to.
- Print the header:
  ```
  ========================================
  SMOKE TEST — CASE Pipeline Validation
  ========================================
  Compound: {compound_path}
  Formula: {formula}
  Mode: 1-iteration validation (not full CASE)
  ```
</step>

<step name="validate_prerequisites">
Check that the environment is ready. Run each check via Bash; on any failure, stop and do not
spawn the team.

0. `echo $CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` must print "1", because without it the named
   spawns below do not form a team. Fix: `export CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`
1. Run `ailsa check --require-accurate --format json`. The accurate shift tier is the ranking this
   skill relies on; without it the ranking would silently differ from the one described here.
   Exit 0: continue. Exit 1: show the user every check whose
   status is fail with its detail and fix, spawn nothing, create no run record, and stop. Exit 2:
   show the `detail` of every check whose status is fail (it is in the JSON on stdout, not on
   stderr; use stderr only if no JSON was printed) and stop. Shell exit 127 (`command not found`):
   the `ailsa` CLI itself is missing; tell the user to install the ailsa package and put `ailsa`
   on PATH, and stop. Do not search the filesystem for a missing database, fragment database
   or binary: agents that searched the disk spent iterations on it; the fix line says what to do.
2. `ls <compound_path>`: the directory must exist.
</step>

<step name="start_record">
Create the run record as the first step after the checks, before any spawn or message:
```bash
ailsa run init <compound_path> --formula <formula> --skill ailsa --mode team
```
It prints `RUN:` (the run id) and `WORK:` (the absolute work folder). Keep the `WORK:` value as
`{work_dir}` and the run id. The record has to exist before anything happens, so that every later
tool step lands in it. The work folder lies outside the dataset: `{compound_path}` stays read-only,
so a later blind run of the same data finds no earlier results there.

- If the command refuses (for example a blind refusal because earlier results are readable), stop,
  show its message and spawn nothing.
- Right after the record exists read the run's time budget with `ailsa run budget` and note the
  printed line: `ailsa run note "time budget: <the printed line>" --sender coordinator`. Without a
  limit it prints `budget: no limit` and the time-budget rules below do not apply.
- After a context compaction, run the same command again to read the run and the work folder back;
  it creates nothing new.
- From here on every exit, a failure and the smoke test included, ends in terminate_team with
  `ailsa run close`, after `ailsa run finalize` when a result is declared, so no record is left
  open. A check that failed before this step needs no close.
</step>

<step name="spawn_case_team">
Form the four-agent CASE specialist team with four named spawns; the teammates are addressed by
name. The coordinator is this command itself, addressed by the teammates as `main`. Do not spawn a
coordinator agent: the command manages the team, delivers advisories and handles the lifecycle.

**Coordination protocol: push, never pull.** Teammates go idle between turns and are woken by a
message only, so a run that waits without sending one stalls. The coordinator therefore drives
everything by message:
- Send the assignee an explicit `[BEGIN] <task>` directive for every stage, and again immediately
  after the prerequisite teammate reports.
- Teammates act only on a received message. They do not wait for, monitor or claim work.
- A teammate's reply arrives as a conversation turn and wakes the coordinator, which then pushes
  the next `[BEGIN]` directive. This ping-pong is the only thing that keeps the workflow moving. If
  you find yourself waiting without having sent a `[BEGIN]`, that is the bug: push the directive.

**The coordinator delegates; the commands refuse it otherwise.** The coordinator never picks peaks,
runs the solver or ranks, because work done there escapes the specialists' reviews. `ailsa pick`,
`ailsa lsd run` and `ailsa lsd rank` refuse the coordinator with exit 3, and that work goes to the
specialist. An exit 3 is a normal result, not a failure: it names the step to do first, so do that
step and retry.

**Spawn the four specialist teammates.** The spawn calls carry no model argument, because an
environment setting overrides a pin and would hide the real model.

```
Agent(
  name="nmr-chemist",
  subagent_type="ailsa-nmr-chemist",
  prompt="You are the NMR chemist for CASE of {formula} at {compound_path}.
          Work folder: {work_dir} (absolute). Write every file there and use absolute paths in every command; {compound_path} stays read-only.
          Begin only when the coordinator sends you a [BEGIN] peak-picking directive: idle agents are woken by messages only.
          Execute peak picking and statistical detection using the ailsa CLI.
          Send [SETUP-COMPLETE] to `main` with all peak assignments, detection results, and quality assessment.
          The LSD engineer and the devil's advocate may send you a [REANALYSIS-REQUEST] directly; answer the asker with [REANALYSIS-RESULT] and copy nothing else to anyone. Every other message goes to `main`.
          Then wait for the next message.
          The first line of your very first message to `main` is exactly: [MODEL] <the exact model id shown in your system context> — copy the real id, do not guess or use an alias.
          Address the coordinator as `main`. A refused ailsa command (exit 3) is a normal result: do the step it names and retry."
)

Agent(
  name="lsd-engineer",
  subagent_type="ailsa-lsd-engineer",
  prompt="You are the LSD engineer for CASE of {formula} at {compound_path}.
          Work folder: {work_dir} (absolute). Write every file there and use absolute paths in every command; {compound_path} stays read-only.
          Act only on the coordinator's [BEGIN] lsd-iteration directives: idle agents are woken by messages only.
          On each [BEGIN] lsd-iteration-NN directive: build the LSD file in {work_dir}/iteration_NN/. Read the previous LSD file; never reconstruct it from memory, because constraints rebuilt from memory get dropped.
          Follow incremental HMBC strategy: 3-5 correlations per iteration.
          Fixed channel to `devils-advocate`: send a [REVIEW-REQUEST] for every solver input, control, diagnostic and family solves included (iteration, absolute file path, first 12 characters of the sha256, previous file, one-line changes). Run the solver only after its [VALIDATION-PASSED] for that exact file; any edit needs a new review.
          For a re-analysis of the spectra send [REANALYSIS-REQUEST] to `nmr-chemist` directly.
          Stay in your turn until every solver run you started has finished (wait with `ailsa lsd wait`), then send [ITERATION-COMPLETE].
          Before each solver start read `ailsa run budget`: the round's --timeout stays within the longest solver timeout it reports, and under 60 s you start none and tell `main`.
          Send [ITERATION-COMPLETE] to `main` after every iteration. Everything else goes to `main`. You will receive a shutdown request when CASE is complete.
          The first line of your very first message to `main` is exactly: [MODEL] <the exact model id shown in your system context> — copy the real id, do not guess or use an alias.
          Address the coordinator as `main`. A refused ailsa command (exit 3) is a normal result: do the step it names and retry."
)

Agent(
  name="solution-analyst",
  subagent_type="ailsa-solution-analyst",
  prompt="You are the solution analyst for CASE of {formula} at {compound_path}.
          Work folder: {work_dir} (absolute). Write every file there and use absolute paths in every command; {compound_path} stays read-only.
          Act only when the coordinator sends you a [BEGIN] ranking directive: idle agents are woken by messages only.
          The [BEGIN] ranking directive embeds the full experimental 13C shift list and the solutions.smi path.
          Assess chemical plausibility of top candidates from functional groups, DBE, strain and shifts, never from a compound class.
          Write no report file: the record renders the results.
          Talk only to `main`. Send [RANKING-COMPLETE] to `main` with the ranking summary, the ranking id of the atom-by-atom ranking (the ranking_id field in the JSON output of the assigned ailsa lsd rank call) and a declaration draft (outcome, candidate rank, confidence, caveats, open questions, next steps).
          The first line of your very first message to `main` is exactly: [MODEL] <the exact model id shown in your system context> — copy the real id, do not guess or use an alias.
          Address the coordinator as `main`. A refused ailsa command (exit 3) is a normal result: do the step it names and retry."
)

Agent(
  name="devils-advocate",
  subagent_type="ailsa-devils-advocate",
  prompt="You are the devil's advocate for CASE of {formula} at {compound_path}.
          Work folder: {work_dir} (absolute). Write every file there and use absolute paths in every command; {compound_path} stays read-only.
          Act only on messages: a [REVIEW-REQUEST] from `lsd-engineer` or a [BEGIN] from `main`.
          On a [REVIEW-REQUEST]: diff the file against the previous iteration; check for dropped constraints (ring exclusion DEFF F/FEXP, COSY equivalence pairs, grouped notation); verify that the sp2 count is even and the H budget matches the formula. If the file is sound, approve exactly that file with `ailsa lsd validate FILE --approve` before replying [VALIDATION-PASSED]; otherwise reply [VALIDATION-BLOCKED] with the objection.
          Run `ailsa lsd validate` on every file you review, also one you block, so that the check result is recorded: the coordinator reads the record.
          Reply to `lsd-engineer` directly, and send the same text prefixed [COPY] to `main`. Report constraint persistence status after every review.
          On a [BEGIN] G-IDENT request from `main` (after [RANKING-COMPLETE], before the result is declared): run only your G-IDENT gate, the name and structure cross-check. Read the reported trivial name and candidate SMILES from the message, reason independently about whether the name matches the structure (do not call ailsa identify), apply the G-IDENT triggers (an isomer name the data do not resolve; a recalled name whose ring linkage or symmetry does not match the drawn structure; a compound name or class term the tool did not derive), record the verdict with `ailsa run gate identity`, and reply [G-IDENT-PASSED] or [G-IDENT-FLAGGED] to `main` with a one-line rationale.
          For a re-analysis of the spectra send [REANALYSIS-REQUEST] to `nmr-chemist` directly.
          The first line of your very first message to `main` is exactly: [MODEL] <the exact model id shown in your system context> — copy the real id, do not guess or use an alias.
          Address the coordinator as `main`. A refused ailsa command (exit 3) is a normal result: do the step it names and retry."
)
```

**Model disclosure.** As each teammate's first message arrives, record its `[MODEL]` line as a
self-report under the agent's frontmatter name (`ailsa-nmr-chemist`, `ailsa-lsd-engineer`,
`ailsa-solution-analyst`, `ailsa-devils-advocate`):
```bash
ailsa run note "model reported" --sender <agent name> --self-reported-model <model id>
```
Record your own runtime model once the same way with `--sender coordinator`, read from your
environment or system context. The record joins these statements with the harness evidence by
agent name; a self-report stays provisional, and earlier runs showed that the model behind an
agent can differ from what was assumed.

**Execution-mode caveat: headless, non-interactive runs (`claude -p`, batch or benchmark harness).**
It governs the kick-off below and every later wait for a reply. The message ping-pong of the
coordination protocol assumes that a teammate's reply arrives as a conversation turn that wakes
you. That wake-up happens only in an interactive session. A non-interactive (headless) run has no
event loop to re-enter a finished turn: if you send a `[BEGIN]` and then end your turn saying
"I'll wait for [ITERATION-COMPLETE]", the process simply exits mid-workflow. This is the
`NO_RESULT` failure mode. Detect this mode from your environment and system context (no
interactive user; invoked via `claude -p` or a harness). In it:
- Do not end a turn expecting to be woken. Do not background and wait.
- Drive every stage inline within one continuous turn: after each `[BEGIN]`, actively poll for
  completion in a loop; `ailsa lsd wait` blocks until a solver round has finished. Check the
  expected artefacts (`{work_dir}/iteration_NN/solncounter` or
  `*.sol`; `ailsa run status` for the iterations and the last solver outcome; the rankings the
  tool wrote under the run folder, `{work_dir}/../rankings/`), then proceed to the next stage
  yourself, without waiting for a wake-up.
- The run is done when you have declared the result yourself: do not stop before
  `ailsa run finalize` or `ailsa run close`. Read `ailsa run budget` in every poll cycle; the
  time-budget rules of monitor_progress apply here too.
- Treat teammate replies as best-effort: if a `[*-COMPLETE]` has not arrived but the artefact is
  on disk, read the result from the filesystem (as in the stall recovery of monitor_progress) and
  continue.

This keeps the identical push logic and changes only how you await each reply, so headless runs do
not stall. In an interactive session, the normal message-wake path applies unchanged.

**Kick off.** The team does not start on its own: the freshly spawned teammates are idle and do
nothing until messaged, so push the first directive immediately after spawning.

Before the push, start the first phase, so the record times peak picking from here:
```bash
ailsa run note "start: formula <formula>" --phase peak-picking --sender coordinator
```
Then push:
```
SendMessage(
  to="nmr-chemist",
  message="[BEGIN] peak-picking — start now. Pick 13C/HSQC/HMBC for {compound_path} (formula {formula}; work folder {work_dir}), run statistical detection, then send [SETUP-COMPLETE] with all peak assignments, detection results, and quality assessment. Begin your first message with the [MODEL] line.",
  summary="Kick off nmr-chemist peak-picking"
)
```

Do not proceed to a passive wait. After this push, enter monitor_progress: each teammate reply
arrives as a turn that wakes you; on each reply, immediately push the next `[BEGIN]` directive.
</step>

<step name="record_progress">
Read the note formats, the fields loop detection reads and the declaration table before the first
note:

Read file: ~/.claude/ailsa/references/run-record.md

The coordinator never writes CASE-PROGRESS.md or final_results.md: both are renderings that
`ailsa run render` generates from the record, and a hand-written copy is not the record. It records
one `ailsa run note` per validated structured message ([SETUP-COMPLETE], [ITERATION-COMPLETE],
[RANKING-COMPLETE], and a [COPY] of [VALIDATION-PASSED] or [VALIDATION-BLOCKED] when one arrives)
with the sending agent as sender, and a note with `--phase <task>` before every `[BEGIN]` push, so that the
record can time and replay each phase. The devil's advocate answers the engineer itself, so the
coordinator relays no validation verdict; it reads review results and recurring objections from
the validation and approval lines of the progress log (`loop-patterns.md`). Before each loop check it runs `ailsa run render` and reads the progress log
at the path that command prints.

**The multiplicity coverage ledger** (only when a `[MULTIPLICITY-AMBIGUOUS]` record exists).
When the NMR chemist has sent a `[MULTIPLICITY-AMBIGUOUS]` signal (see
`~/.claude/ailsa/references/multiplicity-ambiguity.md`), keep the ledger as notes whose text begins
with `Multiplicity coverage:` (format in run-record.md); the latest such note in the generated log
is the single source of truth that the pre-accept coverage gate reads. Record four things:

- **viable_families**: the numbered list from the NMR chemist's `[MULTIPLICITY-AMBIGUOUS]`
  signal, each family with its CH₃/CH₂/CH partition.
- **searched_families**: one entry per family that produced its own `iteration_NN_<family>/` run
  and a matching `[ITERATION-COMPLETE]`. Count a family as searched even if its `solutions.smi`
  conversion was skipped because the count was large, because a ranked-only count loses such
  families. Searched means that the constrained LSD run ran and signalled, nothing more.
- **DA-mandated models**: every model X named in a DA `[MULT-EVIDENCE-FOR]` message (its
  multiplicity gate, G-MULT). These are binding mandatory-search items, closed only by an actual
  `iteration_NN_X/` search.
- **gate verdict**: PASS or FAIL, written by the coverage_gate step.

If no `[MULTIPLICITY-AMBIGUOUS]` record exists, write no coverage note; the single-family flow is
unaffected.
</step>

<step name="validate_message">
Validate incoming structured messages before processing them, because a message without its fields
breaks the loop checks and the declaration. Each message type has required fields; if any are
missing, request a resend.

**Required fields by message type:**
- [SETUP-COMPLETE]: DBE, Spectra found, Peak counts, Symmetry, Multiplicities, Quality assessment;
  Statistical detection, Grouping, HHB, Aromatic expectation; Conflicts with NMR evidence, Key
  observations
- [ITERATION-COMPLETE]: LSD file, Solution count, Constraints added, Constraints removed;
  Constraint inventory delta, sp2 count, H budget; HMBC correlations used, Why, Constraint
  effectiveness, Confidence; Fragment search, Fragment file
- [RANKING-COMPLETE]: Solutions, Top solution, Strained rings, Aromatic warning; Chemical
  plausibility, Margin, Recommendation; Ranking id, Declaration draft

**Validation procedure.** On receiving any structured message (identified by its `[TAG]` prefix),
identify the message type from the tag and check the message text for each required field label
(case-insensitive substring match of the field name followed by `:`). If any required field label
is missing, do not process the message. Send it back to the originating agent, and log "Message
validation failed for [{TAG}] from {agent}: missing {fields}":
```
SendMessage(
  to="{agent_name}",
  message="[RESEND-REQUIRED] Your [{TAG}] message is missing required fields: {list}.
           Please resend the complete message with all required fields.
           See your agent definition for the full template.",
  summary="Requesting resend of [{TAG}] — missing fields"
)
```
If all required fields are present, process the message in monitor_progress. "None detected",
"N/A", "None" and "0" are all valid values; only a truly missing field label triggers a resend.
</step>

<step name="monitor_progress">
From the kick-off until the results are ready: react to every reply, push the next `[BEGIN]`,
decide whether to iterate, rank or stop, and recover a stalled iteration. Read both files before
the first reply:
Read file: ~/.claude/ailsa/references/monitoring.md
Read file: ~/.claude/ailsa/references/loop-patterns.md

**Time budget.** On every wake, before acting on the message, read `ailsa run budget`. At stage
`reserve` start no new iteration (the iteration in progress may finish); at stage `closing` wait for
no further iteration. At either stage declare the best result reached so far and close the run
yourself, as the section "Time budget" of `monitoring.md` describes. In test runs two large runs
kept iterating until the launcher stopped them at the limit and declared nothing, because the
coordinator did not know how much time was left.
</step>

<step name="detect_loops">
After every iteration, and when the devil's advocate flags an issue: compare the history with the
five loop patterns, then continue, stop (converged or safety cap) or diagnose. The criteria are in
the section "Detect loops" of `monitoring.md`, the pattern definitions in:
Read file: ~/.claude/ailsa/references/loop-patterns.md
</step>

<step name="diagnose">
When detect_loops finds a pattern: find its root cause and document the findings for intervene.
Read file: ~/.claude/ailsa/references/monitoring.md (section "Diagnose")
</step>

<step name="intervene">
After diagnose: write an advisory that tells the agent what to fix, not how.
Read file: ~/.claude/ailsa/references/intervention.md (section "Intervene")
</step>

<step name="track_and_decide">
After each intervention: count it for its pattern and choose a basic advisory, the diagnostic
specialist, a specialist-informed advisory, honest termination or escalation.
Read file: ~/.claude/ailsa/references/intervention.md (section "Track and decide")
</step>

<step name="escalate">
When the interventions for the same pattern keep failing: report to the user and stop. The limit
is in the reference.
Read file: ~/.claude/ailsa/references/intervention.md (section "Escalate")
</step>

<step name="coverage_gate">
Only with a `[MULTIPLICITY-AMBIGUOUS]` record, after the ranking and before identity_gate and before
the result is declared: accept only if every viable family and every model the devil's advocate
mandated was searched, else reopen, because a family never searched cannot be recovered by
ranking. Record the verdict with `ailsa run gate coverage --verdict pass` (or `--verdict fail`
with `--missing`); `ailsa run finalize` refuses a proposal after a multiplicity-ambiguous signal
until the pass is recorded.
Read file: ~/.claude/ailsa/references/coordinator-gates.md (section "Coverage gate")
A FAIL reopens the run with the multiplicity-coverage reopen advisory (the Multiplicity Coverage
Gap pattern in `loop-patterns.md`):
Read file: ~/.claude/ailsa/references/advisory-templates.md
</step>

<step name="identity_gate">
Once, after the ranking and a passed coverage_gate (where it applies), before the result is
declared: push the devil's advocate's G-IDENT review of name and structure, because agents attach
wrong trivial names to correct structures. The devil's advocate records the verdict with
`ailsa run gate identity`; a flag downgrades the name, never blocks. When it stays silent after the
request, the coordinator records an unavailable verdict as the reference describes, which adds a
caveat automatically. `ailsa run finalize` refuses a proposal without the verdict.
Read file: ~/.claude/ailsa/references/coordinator-gates.md (section "Identity gate")
</step>

<step name="deliver_advisory_and_results">
Advisory delivery and formatting, result presentation (success, incomplete, failed), delegation to
the diagnostic specialist, extraction of its findings, and the anti-patterns to avoid:
Read file: ~/.claude/ailsa/references/advisory-templates.md
</step>

<step name="smoke_test_report">
Only in smoke-test mode, after the smoke test early exit: print the pass/fail table of the four
checkpoints, then go to terminate_team.
Read file: ~/.claude/ailsa/references/smoke-test.md
</step>

<step name="terminate_team">
Declare or close the run, then shut down all teammates gracefully. This step runs after
deliver_advisory_and_results (successful or failed CASE), escalate (user escalation),
smoke_test_report (smoke-test mode) or any failure after start_record.

**Step 0: Declare or close the run (before shutdown).** Pick the command from the exit-path table
in run-record.md. After an accepted ranking, declare against the ranking id rkNN from
`[RANKING-COMPLETE]`, not the newest ranking, because the analyst's cross-check ranking comes after
the decisive atom-by-atom one:
```bash
ailsa run finalize --outcome proposal --ranking rkNN --candidate N --confidence <level> --caveat "..." --open-question "..." --next-step "..."
```
- `--outcome proposal_under_determined` with the same options when the confidence is low or
  ambiguity remains; `--outcome inconclusive --ranking rkNN` when the ranking exists but no
  candidate is trusted.
- `--outcome handed_to_human --termination-reason "..."` after escalate;
  `--outcome no_structure_fits` when no solution remains after every diagnosis;
  `--outcome insufficient_data` when the spectra are unusable. These need no ranking.
- A devil's advocate flag from identity_gate becomes a `--caveat`; it never blocks the declaration.
- If `finalize` exits 3 it names the missing verdict (identity, or coverage after a
  multiplicity-ambiguous signal): obtain it through the gate step, then declare again.
- At budget stage `reserve` or `closing`, declare what is on record with
  `--termination-reason "time budget reached: <one line>"` (proposal, proposal_under_determined or
  inconclusive against the ranking id from `[RANKING-COMPLETE]`, after the coverage gate where it
  applies and the identity gate for a proposal); with no ranking on record use
  `ailsa run close --reason "time budget reached before a ranking: <one line>"`. Write "time
  budget" in these reasons, because the run report reads other wording as a run the launcher cut off.
- Smoke test: `ailsa run close --reason "smoke test"`. Any failure after start_record:
  `ailsa run close --reason "<failure>"`.
- If `finalize` refuses because a solver ran after the ranking, ask the solution analyst to rank
  again and declare against the new id.
- After a successful `finalize`, close the record: `ailsa run close --reason "result declared"`.
  The declared result stays; the close releases the session, so a later `/ailsa:case` starts a new
  run, and no tool step during the shutdown can make the declaration stale.

Then run `ailsa run render` and present the `final_results.md` whose path it prints. Do this on
every exit path, so that every record ends closed and rendered, with its result declared where
there is one.

**Step 1: Send shutdown requests to all four teammates:**
```
SendMessage(to="nmr-chemist", message="CASE workflow complete. Shutting down team.", summary="Shutdown")
SendMessage(to="lsd-engineer", message="CASE workflow complete. Shutting down team.", summary="Shutdown")
SendMessage(to="solution-analyst", message="CASE workflow complete. Shutting down team.", summary="Shutdown")
SendMessage(to="devils-advocate", message="CASE workflow complete. Shutting down team.", summary="Shutdown")
```

**Step 2: Wait for the shutdown confirmations.** Teammates approve shutdown automatically; they
have no reason to reject it after CASE completes. In a headless run do not wait: the declared and
closed record is the end of the run.
</step>

</process>
