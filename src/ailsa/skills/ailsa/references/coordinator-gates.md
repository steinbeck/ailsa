# Coordinator gates before the results

Two gates run after the ranking, once [RANKING-COMPLETE] has arrived, and before the result is
declared and presented: the multiplicity coverage gate, only when the multiplicity was ambiguous,
and the identity gate. The coverage gate runs first, because it can reopen the run. Both involve the
devil's advocate (DA): its multiplicity gate (G-MULT) feeds the coverage gate, and its name and
structure cross-check (G-IDENT) is the identity gate's review. Each gate ends in a recorded
verdict, because `ailsa run finalize` refuses to declare a result while a verdict is missing.

## Contents

- Coverage gate
- Identity gate
- A devil's advocate that stays silent

## Coverage gate

The pre-accept multiplicity coverage gate is deterministic and independent of the error between
predicted and experimental shifts.

**When it runs:** only when a `[MULTIPLICITY-AMBIGUOUS]` record exists for this run, that is when
`Multiplicity coverage:` notes are present in the generated progress log (run `ailsa run render`
and read the path it prints). Without that record, skip this step and go straight to the identity
gate; the single-family flow is unaffected.

**Lifecycle position:** the same pre-accept point as the identity gate, after the union has been
ranked and [RANKING-COMPLETE] has arrived, before accept, present_results and the declaration. It
runs before the identity gate, because it may reopen the run and has to resolve first. It is the
coverage-triggered analogue of the Quality Convergence Failure loop pattern: that pattern reopens
on implausible candidates, this gate reopens on missing-family coverage.

**Deterministic.** The gate does not look at the shift error, plausibility or rank. A structure
from the wrong multiplicity class can score a good shift match and be judged plausible while a
quality-based loop stays silent, because the true class was never searched. Read the ledger, the
latest note that begins with `Multiplicity coverage:`, and evaluate two set-containment
conditions:

1. `viable_families ⊆ searched_families`: every family the NMR chemist enumerated has its own
   `iteration_NN_<family>/` run and `[ITERATION-COMPLETE]`. Count by searched, not ranked: a family
   whose `solutions.smi` conversion was skipped for size still counts as searched; a ranked
   `solutions.smi` is not required, because a ranked-only count loses such a family.
2. Every DA-mandated model (each `[MULT-EVIDENCE-FOR] model=X` from G-MULT) is in
   `searched_families`.

**Verdict:** write the ledger note first, then record the verdict with the command, because the
declaration reads the recorded verdict and not the note.

- **PASS**: both conditions hold. Record `gate verdict: PASS` in a new `Multiplicity coverage:`
  note (`--sender coordinator`), then `ailsa run gate coverage --verdict pass`, and proceed to the
  identity gate.
- **FAIL**: a viable family or a DA-mandated model is not in searched_families. The run does not
  accept. Record `gate verdict: FAIL — missing: <family/model list>` in a new
  `Multiplicity coverage:` note and run `ailsa run gate coverage --verdict fail --missing "<family or model>"`
  (repeat the option for each item), then reopen:
  push the LSD engineer to run the missing families or models, with the multiplicity-coverage
  reopen advisory (what, not how: name the missing family or model and say that it has to be
  searched in its own `iteration_NN_<family>/` directory). When their `[ITERATION-COMPLETE]`
  messages arrive, record the updated searched_families in a new `Multiplicity coverage:` note.
  You do no ranking yourself: write the phase note `--phase ranking` and push the solution analyst
  the union ranking (one atom-by-atom call over every family):

  ```
  SendMessage(
    to="solution-analyst",
    message="[BEGIN] ranking — rank the union of the multiplicity families now, after the coverage reopen. LSD inputs: the compound.lsd of every searched family, {work_dir}/iteration_NN_<family>/compound.lsd, one --assigned each in a single call (this decides) ; union solutions: {work_dir}/union_solutions.smi (nearest-line cross-check) ; experimental 13C: {shift_list}. Assess plausibility, then send [RANKING-COMPLETE] with the Ranking id of the atom-by-atom ranking and a Declaration draft; write no report file.",
    summary="Rank the union after the coverage reopen"
  )
  ```

  Wait for the new `[RANKING-COMPLETE]`, record its ranking note, and re-enter the coverage gate on
  it. Do not advance to the identity gate until the gate passes; the identity gate and the
  declaration then use this new message and its ranking id, never the earlier
  `[RANKING-COMPLETE]`, because a solver ran after the old ranking.

This gate triggers on coverage only. A converged, plausible-looking run is still rejected if a
viable family or a DA-mandated model was never searched, because a family never searched cannot be
recovered by ranking. The reopen follows the Multiplicity Coverage Gap loop pattern.

## Identity gate

The post-solution G-IDENT review is the independent advisory layer, and it runs before
present_results and before the result is declared, because agents attach wrong trivial names to
correct structures.

This step runs once, after [RANKING-COMPLETE] (and after a passed coverage gate, where it applies)
and before the declaration. It is the independent second opinion on the reported mapping of name to
structure. The solution analyst's own run of the deterministic `ailsa identify` is the binding
check; this G-IDENT pass is the separate cross-check by reasoning, and it does not re-run
`ailsa identify`.

The DA is idle and does not act on its own, so write the phase note
`--phase identity-check` (`--sender coordinator`) and push the trigger. Review the candidate that
will be declared, which is not always rank 1: take its rank from the `candidate` of the analyst's
`Declaration draft:`, its SMILES from that rank's row in `Top candidates:`, its ranking id from
`Ranking id:`, and the name from the `Identity:` line, which the analyst derives for that
candidate:

```
SendMessage(
  to="devils-advocate",
  message="[BEGIN] G-IDENT — post-solution name↔structure review. Reported name: <name from the Identity: line>; candidate SMILES (rank <N>): <SMILES of the recommended candidate>; ranking id: <rkNN>. Run only your G-IDENT gate (name and structure cross-check, post-solution): read the reported trivial name and the candidate SMILES, reason independently about whether the name plausibly matches the drawn structure; do not call ailsa identify (that is the analyst's binding layer). Apply the two G-IDENT triggers: a specific isomer name asserted where the data do not resolve the regiochemistry, and a recalled trivial name whose ring linkage or symmetry does not match the drawn structure. Record your verdict with `ailsa run gate identity --verdict passed|flagged --ranking <rkNN> --candidate <N> --rationale \"<one line>\"`, then reply to `main` with [G-IDENT-PASSED] or [G-IDENT-FLAGGED] and the same one-line rationale.",
  summary="Post-solution G-IDENT review"
)
```

The DA records the verdict itself, because the verdict is its judgement and the coordinator must not
write it for it. Then wait for the DA's reply (it arrives as a turn and wakes you). On the reply:

- Check the progress log (`ailsa run render`) for a `Gate identity:` line. If it is there, write
  the note `ailsa run note "Identity gate: <PASSED or FLAGGED>; <rationale>" --sender ailsa-devils-advocate`.
  If it is missing, follow "A devil's advocate that stays silent" below.
- [G-IDENT-FLAGGED] is advisory and never blocks the declaration, because the review is a second
  opinion and a blocked run would hand the owner no result. If flagged, declare with
  `--caveat "name not confirmed: <rationale>"`, present the reported trivial name as
  `(tentative, unverified)` and carry the DA's concern into the results presentation. Then
  proceed.
- [G-IDENT-PASSED]: proceed.

After the verdict is recorded, proceed to deliver_advisory_and_results.

## A devil's advocate that stays silent

The review can fail to happen, but it is never skipped silently: an unattended run that waits for
a silent teammate never finishes, and a run that proceeds without saying so loses the review
unnoticed. The coordinator cannot record the DA's verdict itself, so there are two paths, each
ending in a recorded verdict.

**The DA's turn ends without any G-IDENT reply.** Push the same `[BEGIN] G-IDENT` request once more.
If that turn also ends without a reply, record

```
ailsa run gate identity --verdict unavailable --ranking <rkNN> --candidate <N> --rationale "no reply to two requests"
```

The command is accepted only when the unanswered request is on record. `ailsa run finalize` then
adds the caveat that the review did not happen; do not add it by hand.

**The DA replies without recording its verdict.** The progress log shows no `Gate identity:` line.
Push a second `[BEGIN] G-IDENT` request that names the exact command it has to run
(`ailsa run gate identity --verdict passed|flagged --ranking <rkNN> --candidate <N> --rationale "<one line>"`).
If it answers again without recording, record
`ailsa run gate identity --verdict unavailable --ranking <rkNN> --candidate <N> --rationale "two replies without a recorded verdict"`;
the command accepts that evidence. Without this step the run could not finish, because only a
recorded verdict opens the declaration.
