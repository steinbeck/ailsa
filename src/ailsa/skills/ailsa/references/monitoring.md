# Monitoring a CASE run

How the coordinator drives the run after the kick-off: it reacts to each teammate reply, pushes the
next `[BEGIN]` directive, decides when to iterate, rank or stop, and watches the iteration history
for unproductive loops. The monitor_progress, detect_loops and diagnose steps use this file; the
definitions of the loop patterns are read with it.

The team works by messages only. The devil's advocate (`devils-advocate`) validates every LSD file
before the solver runs and reviews the reported name after the ranking. It answers the LSD engineer
(`lsd-engineer`) directly and sends you a copy, so you never relay its verdict.

## Contents

- The monitoring loop
- Push iteration 1
- Stall recovery
- Time budget
- Smoke test early exit
- Completion signals and the gates before results
- Review results
- Iteration management
- Detect loops
- Diagnose

## The monitoring loop

Teammate replies arrive as SendMessage notifications, that is as conversation turns that wake you.
The workflow advances because you push the next `[BEGIN]` directive after each reply, never because
a teammate polls: an idle teammate wakes on a message only.

Before processing any structured message, run validate_message to check its required fields.

**Shift list retention:** when processing [SETUP-COMPLETE] from the NMR chemist, extract and retain
the experimental 13C shift list (comma-separated ppm values). The ranking directive needs it later.
The setup note carries it as `13C shifts:`.

**Loop:** receive structured messages from teammates (they arrive as conversation turns). For loop
detection run `ailsa run render` and read the progress log at the path it prints. On each
structured message ([SETUP-COMPLETE], [ITERATION-COMPLETE], a [COPY] of
[VALIDATION-PASSED] or [VALIDATION-BLOCKED] when one arrives, [RANKING-COMPLETE]): first record one note that
summarises it, in the note format of record_progress, with the sending agent as sender; then write
the note that starts the next step,
`ailsa run note "<one line>" --phase <phase> --sender coordinator`, push that step's `[BEGIN]`
directive to whichever agent owns it, and continue monitoring. A [BEGIN] without its preceding
`--phase` note leaves the record unable to time the phase, so every `[BEGIN]` you push is preceded
by one. You write nothing into the progress log by hand: `ailsa run render` generates it from the
notes and the tools' own events.

**Read from the generated progress log** (after `ailsa run render`): solution count per iteration,
constraints added and removed, sp2 checks, H budget status, HMBC correlations used (X/Y), last
iteration number.

**Gate refusals are normal results.** A command that refuses with exit 3 names the step to do
first, and the progress log shows the verdict as "Gate <name>: <verdict>". A refusal of the solver
input means the engineer has to send that exact file to the devil's advocate again and wait for
its approval; a refusal at the final checks means a verdict is still missing. Neither is a fault of
the run, and neither needs your intervention beyond making sure the missing step happens.

## Push iteration 1

This push is due right after [SETUP-COMPLETE]. The LSD engineer does not start on its own:
immediately after recording the setup note, open the phase and push it:

```bash
ailsa run note "LSD iteration 1" --phase lsd-iteration-01 --sender coordinator
```

```
SendMessage(
  to="lsd-engineer",
  message="[BEGIN] lsd-iteration-01 — peak assignments are ready (see the setup note in the progress log that `ailsa run render` generates). Build the initial LSD file in {work_dir}/iteration_01/ (MULT from HSQC, first 3-5 HMBC), send it to devils-advocate for review, run the solver after its approval of that exact file. Send [ITERATION-COMPLETE] with the solution count the instant the solver exits; do not block it on SMILES conversion (skip conversion if the count is large). Ending your turn after a solver run without [ITERATION-COMPLETE] hangs the whole run. A solve that runs in the background: wait for it with `ailsa lsd wait` before you end your turn.",
  summary="Kick off LSD iteration 1"
)
```

## Stall recovery

This is the self-rescue for a missing [ITERATION-COMPLETE] when you are woken. The primary defence
is the LSD engineer staying in its turn until its solver round has finished (it waits with
`ailsa lsd wait`) and then sending [ITERATION-COMPLETE]; every lsd-iteration directive repeats it.
As a backstop: whenever you are woken for any reason (another teammate's message, an outside
nudge) and an lsd-iteration directive is still outstanding with no [ITERATION-COMPLETE], do not
wait passively again. Read the record: run `ailsa lsd wait --max-wait 30` (it only reads the
record) and `ailsa run status`, then act on what the round reports:

- A round is still running: message `lsd-engineer` with "[BEGIN] continue lsd-iteration-NN:
  solver round itNN is still running; wait for it with
  `ailsa lsd wait --iteration itNN --max-wait 540` within your turn and send
  [ITERATION-COMPLETE] when it has finished". The message wakes the engineer.
- A round finished and no [ITERATION-COMPLETE] came: record the iteration note from the reported
  outcome and count with `--sender coordinator`, and resume the workflow by pushing the next
  directive.
- A round ended without a record: ask the engineer to report, and decide with it on a re-run.

Never run the solver or another specialist step yourself; the coordinator gate refuses it. A
headless run that waits for a signal that never comes exits when the turn ends, so this turns an
indefinite hang into an immediate recovery.

## Time budget

`ailsa run budget` reports the run's limit, the time elapsed and remaining, the stage, the reserve
and closing time, and the longest solver timeout that still fits. It only reads; `ailsa run status`
shows the same line. Without a limit (`budget: no limit`) nothing in this section applies; if the
command fails, note that and go on as before.

Read it on every wake, before acting on the message. Each stage means this for your next step:

- Stage `work`: carry on.
- Stage `reserve`: push no new lsd-iteration, HMBC selection, re-analysis or diagnosis. Send
  `lsd-engineer` "[BEGIN] budget-reserve: start no new iteration. A round of the iteration in
  progress may still run if its --timeout fits the longest solver timeout `ailsa run budget`
  reports; send [ITERATION-COMPLETE] when it ends or when you start none." Close out when that
  iteration reports, at once if none is open. A new iteration started inside the reserve
  leaves no time to rank, review and declare before the limit.
- Stage `closing`: send `lsd-engineer` "[BEGIN] budget-closing: start no solver round and stop the
  review loop; report what you have to main." and close out at once. Waiting for one more round
  here lets the launcher end the run before the declaration.

Close out in this order:

1. A ranking named in [RANKING-COMPLETE] with no solver round finished after it: run coverage_gate
   where a `[MULTIPLICITY-AMBIGUOUS]` record exists (a fail does not reopen now: declare
   inconclusive with a caveat naming the families not searched), identity_gate for a proposal or
   proposal_under_determined, then terminate_team with the analyst's draft outcome and
   `--termination-reason "time budget reached: <one line>"`.
2. Solutions on record (the last iteration's solutions.smi) but no current ranking: push one
   ranking directive now (it fits the closing time: ranking and review took one to five minutes in
   test runs), then step 1.
3. Nothing to rank: terminate_team with
   `ailsa run close --reason "time budget reached before a ranking: <one line>"`.

If `finalize` refuses the ranking as out of date, rank once more at stage `reserve`; at stage
`closing` close with `--reason "time budget reached: ranking out of date"`. A run that the launcher
stops leaves no declaration and no closed record, so its work never reaches the result.

Write time budget, never the words for a launcher cut-off, in a close or termination reason: the
run report reads those words as a run the launcher cut off.

## Smoke test early exit

If SMOKE_TEST is true, track these checkpoints as they arrive:
- [ ] [SETUP-COMPLETE] received from the NMR chemist (peak picking done)
- [ ] [ITERATION-COMPLETE] received from the LSD engineer (LSD file built and run)
- [ ] a recorded validation result of the devil's advocate in the progress log, or a [COPY] of
  its [VALIDATION-PASSED] or [VALIDATION-BLOCKED]

When all three checkpoints are complete, or any checkpoint fails with an error:
- Push no further iteration.
- Do not proceed to ranking.
- Proceed directly to the smoke_test_report step.

## Completion signals and the gates before results

**Completion signals (normal mode only, when SMOKE_TEST is false):**
- solution_count <= 10 → ranking → coverage_gate (when ambiguous) → identity_gate
- [RANKING-COMPLETE] received → coverage_gate (when ambiguous) → identity_gate (post-solution
  identity review) → present_results
- 10 iterations reached → ranking → coverage_gate (when ambiguous) → identity_gate →
  present_results with caveats
- the devil's advocate blocks the same input twice → detect_loops
- stage `reserve` or `closing` in `ailsa run budget` → close out (section Time budget)

Do not go straight from [RANKING-COMPLETE] to present_results or terminate_team. Once
[RANKING-COMPLETE] has arrived, the run is not done until (a), when a `[MULTIPLICITY-AMBIGUOUS]`
record exists, the pre-accept coverage_gate step has passed, and (b) the post-solution
identity_gate step has run (the devil's advocate's independent cross-check of name and structure),
and the result is declared with `ailsa run finalize` in terminate_team (or the record is closed
with `ailsa run close`); a report file is no result. The coverage_gate runs first, because it can
reopen the run to search a missing family; only once it passes does identity_gate run. Skipping
identity_gate lets a recalled name that does not match the structure go out unchallenged; skipping
coverage_gate accepts a run in which a viable multiplicity family was never searched.

## Review results

The devil's advocate answers the LSD engineer directly. You do not relay anything: the engineer
already has the verdict. You see the result in the record: after `ailsa run render`, the progress
log shows `Validation by ailsa lsd validate (devils-advocate): <verdict> (<check ids>)` and, on
approval, `Gate solver-input: approved`. The devil's advocate also sends a [COPY] of its message,
which is welcome; record a note from it (sender `devils-advocate`) when one arrives, and when the
record already shows the result no copy is needed. From the recorded result:

1. After an approval, wait for [ITERATION-COMPLETE]. The engineer runs the solver on its own;
   pushing a relay here only adds a message the engineer does not need.
2. After a critical result, wait for the engineer's next file. A single objection needs nothing
   from you: the engineer fixes the file and sends it again, and the devil's advocate reviews the
   new version.
3. If the next critical result for the same file lineage names the same check ids with no
   approval between them, or a [COPY] names the same concern again, the review loop has stalled:
   go to detect_loops (pattern Review loop stalls).

## Iteration management

After [ITERATION-COMPLETE] from the LSD engineer, and after recording its note and the notes of the
copies since the last iteration:

1. Extract solution_count from the [ITERATION-COMPLETE] message.
2. Run detect_loops.
3. If no loop, solution_count > 10 and iterations < 10 (safety cap), and the budget is at
   stage `work` or has no limit:

   Write the phase note `--phase lsd-iteration-{next_iter:02d}` and push the next iteration at
   once; the LSD engineer is idle and does not start on its own:
   ```
   SendMessage(
     to="lsd-engineer",
     message="[BEGIN] lsd-iteration-{next_iter:02d} — build iteration {next_iter} now: read {work_dir}/iteration_{current_iter:02d}/compound.lsd, carry all constraints forward, add the next HMBC batch (3-5 correlations, best remaining from the setup note in the progress log), send the file to `devils-advocate` for review, then run the solver after its approval of that exact file. Send [ITERATION-COMPLETE] with the solution count the instant the solver exits; do not block it on SMILES conversion (skip conversion if the count is large). Ending your turn after a solver run without [ITERATION-COMPLETE] hangs the whole run. A solve that runs in the background: wait for it with `ailsa lsd wait` before you end your turn.",
     summary="Kick off LSD iteration {next_iter}"
   )
   ```

   When solution_count is 10-50 and iterations >= 2, also ask the NMR chemist for the next HMBC
   batch. Write the phase note `--phase hmbc-selection-{next_iter:02d}`, then:
   ```
   SendMessage(
     to="nmr-chemist",
     message="[BEGIN] hmbc-selection-{next_iter:02d} — select the next 3-5 HMBC correlations now (avoid already-used ones in the iteration notes of the progress log that `ailsa run render` generates; prefer isolated carbons, unique protons, strong intensity) and send the batch to lsd-engineer.",
     summary="Kick off HMBC selection {next_iter}"
   )
   ```

4. If solution_count <= 10:

   Read the shift list from the setup note in the generated progress log (the `13C shifts:`
   field, the 13C peak positions from [SETUP-COMPLETE]). Write the phase note `--phase ranking`
   and push the solution analyst. Embed the shift list and the paths in the message: the analyst
   has no other source for them. Both ranking calls request the accurate shift tier, because the
   ranking otherwise silently differs from the one the skill relies on:
   ```
   SendMessage(
     to="solution-analyst",
     message="[BEGIN] ranking — rank solutions now. LSD input: {work_dir}/iteration_{current_iter:02d}/compound.lsd ; solutions: {work_dir}/iteration_{current_iter:02d}/solutions.smi ; experimental 13C: {shift_list}. Decisive ranking, atom by atom: ailsa lsd rank --assigned {work_dir}/iteration_{current_iter:02d}/compound.lsd --backend shiftpred-accurate . Cross-check: ailsa lsd rank {work_dir}/iteration_{current_iter:02d}/solutions.smi --shifts '{shift_list}' --backend shiftpred-accurate . Assess plausibility, then send [RANKING-COMPLETE] with the Ranking id of the atom-by-atom ranking, the Margin (posterior of ranks 1 and 2, error gap) and a Declaration draft; write no report file.",
     summary="Kick off ranking"
   )
   ```

   The declaration names that ranking id, never the newest ranking: the cross-check ranking comes
   after the atom-by-atom one.

5. If iterations >= 10 (safety cap) and solution_count > 10: push the ranking directive to the
   solution analyst as above and proceed to present_results with a caveat.

Every phase you open has its `[BEGIN]` directive pushed before you return to monitoring. Do not end
a turn on a phase note alone: an idle agent does not start on its own, so an un-pushed directive
stalls the run.

## Detect loops

Check the parsed iteration history and the copies of the devil's advocate's verdicts against the
loop patterns: ELIM Thrashing, Zero-Solution Loop, Solution Explosion, Constraint Churning,
Quality Convergence Failure, Multiplicity Coverage Gap and Review loop stalls. Their definitions
and detection criteria are read with this file. Two criteria apply in addition:

- **ELIM thrashing as runaway escalation.** `elim_budget > 3` in consecutive
  `[ITERATION-COMPLETE]` messages without a plausible solution is runaway ELIM escalation. At N=3
  with 0 plausible solutions, the problem is a constraint conflict, not a 4J issue.
- **Quality Convergence Failure guard.** Do not fire it when solution_count = 0, because there is
  no ranking to judge; the Zero-Solution Loop covers that case.

If no loop pattern is detected, check convergence:
- **solution_count <= 10:** success, proceed to present_results.
- **iterations >= 10 and solution_count > 10:** safety cap reached, proceed to present_results with
  caveats.
- **solution_count > 10 and iterations < 10:** the agent is still progressing; let it continue.

If a loop pattern is detected, proceed to the diagnose step.

## Diagnose

For the detected loop pattern, perform a basic diagnosis to identify the root cause.

**ELIM escalation (runaway N):**
1. Read the latest LSD file from the most recent iteration.
2. Confirm elim_budget > 3 by checking the `[ITERATION-COMPLETE]` history.
3. Count MULT commands with hybridisation = 2 (sp2 atoms); verify the count is even.
4. Sum all hydrogen counts from the MULT commands; verify the sum matches the formula.
5. Check the latest HMBC correlations against the HSQC positions for 1J artefacts: an HMBC (C, H)
   that falls within the peak widths of the run itself of an HSQC correlation, in both
   dimensions, is a 1J artefact.
6. If all checks pass at N=3 and there are still 0 solutions, this is a constraint conflict, not a
   4J issue: escalate to the diagnostic specialist.

**Zero-Solution Loop:**
1. Identify which iteration first returned 0 solutions.
2. Identify the constraints added in that iteration.
3. Check whether any HMBC correlations match HSQC positions (1J artefacts, within the peak widths
   of the run).
4. Check whether carbons in that batch are closer than one data point of the carbon spectrum
   (ambiguous assignment).

**Solution Explosion:**
1. Check whether an ELIM command is present in the latest LSD file.
2. Check whether heteroatom constraints (BOND, LIST, PROP) are present in the LSD file.
3. Review the recent HMBC correlations: do they connect new fragments, or are they redundant
   connections?

**Constraint Churning:**
1. Review the last 5 iterations for systematic versus random correlation selection.
2. Check whether correlations were selected by the criteria (isolated carbons, unique protons,
   strong intensity).
3. Check whether correlations were selected randomly without a clear strategy.

**Review loop stalls:**
1. Read the two blocked results (the validation lines of the progress log, and the copies if they
   arrived) and the engineer's files they refer to.
2. Decide whether the objection names a real constraint problem (an unsupported hard constraint, a
   lost constraint, an inconsistent hydrogen budget) or a disagreement about a deliberate change
   the engineer made and documented.
3. Note what would satisfy the devil's advocate, if it stated that, or what it has not stated.

Document the diagnostic findings for the intervention.
