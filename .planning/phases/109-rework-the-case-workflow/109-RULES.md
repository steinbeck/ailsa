# Phase 109 rule inventory

Public record of which rules of the frontier skill text were kept, replaced or removed during the workflow rework, and why. It carries no dataset numbers, compound identities, run ids or vendor names. The source pointers for every row live in a private table outside the repository (same rule id), together with the snapshot of the old skill tree.

## Method

**What counts as a rule.** A sentence or bullet that obliges, forbids, fixes an order or sets a numeric cutoff (must, never, always, only, do not, exactly, before or after as an obligation, thresholds). Plain step descriptions without an obligation are workflow, not rules, and are not listed.

**Rule ids.** One id `R-<file key>-<nn>` per rule. A rule that appears in several files shares one id.

**Evidence classes.**

| Class | Meaning | Kind |
|-------|---------|------|
| run-record | seen in the run record of one of our runs | observed |
| uat-log | seen in a blind acceptance run and logged | observed |
| benchmark | seen in the benchmark results | observed |
| phase-report | recorded in a phase summary or verification report | observed |
| measurement | backed by a dedicated measurement | observed |
| lsd-necessity | the LSD solver rejects or mis-reads the input otherwise | compelling |
| chemistry-necessity | the chemistry makes the opposite wrong | compelling |
| none | no evidence found | none |

**Decisions.**

- keep: the class is not none. The skill text states the failure the rule prevents in one plain sentence, in place of capital-letter emphasis.
- remove: class none. The rule leaves the skill and is listed in the removal list below with one sentence.
- replaced: superseded by a gate of this phase, by the route of the preceding rework, or by a measured replacement of a threshold.

The skill carries only the one-sentence failure reason. Source pointers (file and entry, date, run label) stay in the private table. No "to be measured" markers appear in the skill.

## Kept rules

| Rule | File | Rule in short | Failure it prevents | Evidence class |
|------|------|---------------|---------------------|----------------|
| R-diag-01 | ailsa-diagnostic | Run every check, document PASS and FAIL | The root cause may be a combination, which a failures-only report hides | phase-report |
| R-diag-02 | ailsa-diagnostic | Specific LSD commands, no generic advice | The team cannot act on advice without concrete syntax | phase-report |
| R-diag-03 | ailsa-diagnostic | Quantitative evidence | A diagnosis without numbers cannot be checked | phase-report |
| R-diag-04 | ailsa-diagnostic | Rate confidence honestly | A wrong HIGH rating sends the team in the wrong direction | phase-report |
| R-diag-05 | ailsa-diagnostic | One primary fix, secondary fixes optional | The coordinator needs the root-cause fix first | phase-report |
| R-diag-06 | ailsa-diagnostic | Verification step with every fix | The team cannot tell whether the fix worked | phase-report |
| R-diag-07 | ailsa-diagnostic | Document the spectral quality | S/N decides whether a recommendation is feasible | phase-report |
| R-diag-08 | ailsa-diagnostic | Timestamped name for a further report | Overwriting loses the diagnostic history | phase-report |
| R-diag-09 | ailsa-diagnostic | No subagents (leaf agent) | Only the coordinator spawns | phase-report |
| R-diag-12 | ailsa-diagnostic | Ring-exclusion count must not decrease | A decrease means ring exclusions were lost | phase-report |
| R-zero-01 | diagnose-zero-solutions | sp2 count even | Each double bond joins two sp2 atoms; an odd count gives 0 solutions | chemistry-necessity |
| R-zero-02 | diagnose-zero-solutions | Hydrogen budget equals the formula | LSD must place every formula hydrogen | lsd-necessity |
| R-zero-03 | diagnose-zero-solutions | HMBC at an HSQC position is a one-bond artefact | The two correlations contradict each other | lsd-necessity |
| R-zero-05 | diagnose-zero-solutions | Declare every HMBC proton, no atom twice | LSD aborts before searching | lsd-necessity |
| R-zero-06 | diagnose-zero-solutions | Line order is not a cause | Chasing the order wastes an iteration | lsd-necessity |
| R-zero-07 | diagnose-zero-solutions | Group only the carbon side of HMBC | A grouped proton side aborts LSD | lsd-necessity |
| R-zero-08 | diagnose-zero-solutions | Carbons closer than one data point are ambiguous | The correlation may be assigned to the wrong carbon | chemistry-necessity |
| R-exp-01 | diagnose-solution-explosion | ELIM only after all HMBC are in | ELIM hides a wrong line instead of exposing it | lsd-necessity |
| R-exp-03 | diagnose-solution-explosion | No explicit bond range if ELIM should act | ELIM cannot act on such a line | lsd-necessity |
| R-exp-05 | diagnose-solution-explosion | Quaternary carbon needs HMBC | Without it the atom floats and solutions explode | chemistry-necessity |
| R-exp-07 | diagnose-solution-explosion | Constrain heteroatom positions | Unconstrained heteroatoms permute | chemistry-necessity |
| R-exp-08 | diagnose-solution-explosion | List names and exact counts | LSD aborts, or the true structure is excluded | lsd-necessity |
| R-exp-09 | diagnose-solution-explosion | Tag equivalence COSY; no SYME | The devil's advocate needs the tag; SYME aborts LSD | lsd-necessity |
| R-rep-02 | diagnostic-report | Fixed report structure, written outside the dataset | The coordinator extracts fixed sections; the dataset stays read-only | phase-report |
| R-lsdref-01 | lsd-reference | Shift in each MULT comment | The atom-by-atom ranking reads the shift there | phase-report |
| R-lsdref-02 | lsd-reference | Bridgehead carbon is sp3 with 0 H | Marking it sp2 breaks the sp2 count and the ring fusion | chemistry-necessity |
| R-lsdref-03 | lsd-reference | Pyrrole-type N-H is N 3 1 | An odd sp2 count aborts the run | lsd-necessity |
| R-lsdref-04 | lsd-reference | One HSQC line per atom | A second line aborts the run | lsd-necessity |
| R-lsdref-05 | lsd-reference | Own HSQC line for every HMBC proton, heteroatoms included | LSD aborts before searching | lsd-necessity |
| R-lsdref-07 | lsd-reference | Group only the carbon side of HMBC | A grouped proton side aborts LSD | lsd-necessity |
| R-lsdref-08 | lsd-reference | List names L1 to L20 | Other names abort the run | lsd-necessity |
| R-lsdref-09 | lsd-reference | Hard heteroatom constraint needs direct evidence | A wrong hard constraint excludes the true structure, which ranking cannot recover | uat-log |
| R-lsdref-10 | lsd-reference | No SYME, no DEFF NOT | LSD aborts on both | lsd-necessity |
| R-lsdref-11 | lsd-reference | Equivalence COSY with explicit range, tagged | ELIM may drop the pair; the tag lets the review tell it from peak-data COSY | lsd-necessity |
| R-lsdref-12 | lsd-reference | Even sp2 count | Each double bond joins two sp2 atoms | chemistry-necessity |
| R-lsdref-13 | lsd-reference | ELIM only after all HMBC lines are in | ELIM hides a wrong line instead of exposing it | lsd-necessity |
| R-lsdref-15 | lsd-reference | A line with an explicit range is immune to ELIM | ELIM cannot act on it | lsd-necessity |
| R-lsdref-16 | lsd-reference | One FEXP line, filter block in every file | A second FEXP aborts; dropped filters readmit strained rings | lsd-necessity |
| R-lsdref-17 | lsd-reference | Ring3 exception for 45-55 ppm with oxygen | Excluding three-membered rings removes a real epoxide | chemistry-necessity |
| R-lsdref-18 | lsd-reference | Run LSD through the runner | A hand-run solver once reported success without the ring filters | phase-report |
| R-lsdref-20 | lsd-reference | Solver runs only after review of exactly that file | An unreviewed or edited file reaches the solver | phase-report |
| R-lsdsearch-01 | lsd-search | DUPL 1 and MAXS in every file | The ranking may judge a right structure by an arbitrary assignment; a count at the cap is incomplete | phase-report |
| R-lsdsearch-03 | lsd-search | Fragment search needs the formula and returns only smaller fragments | The database could hand a blind run the whole answer | phase-report |
| R-lsdsearch-04 | lsd-search | Failed fragment search: report unavailable, continue, no filesystem search | Agents spent iterations searching the disk for a missing database | phase-report |
| R-lsdsearch-05 | lsd-search | Zero-solution fallback keeps FEXP and the ring lines | Without FEXP the ring filters are silently off | lsd-necessity |
| R-lsdsearch-06 | lsd-search | Every viable family searched separately | The correct family is otherwise never handed to LSD | benchmark |
| R-lsdsearch-07 | lsd-search | Deduplicated union, one ranking with the accurate tier | Duplicates distort ranks; a per-family ranking hides the winner | phase-report |
| R-cinv-01 | constraint-inventory | Update the previous inventory, never rebuild | A block rebuilt from memory drops constraints | phase-report |
| R-cinv-02 | constraint-inventory | Inventory and commands in one write | The counts drift from the commands | phase-report |
| R-cinv-03 | constraint-inventory | Check ring exclusion and the one FEXP at the first iteration | Ring exclusion was lost between iterations | phase-report |
| R-case-01 | case | No dereplication inside CASE | Dereplication is a separate workflow; CASE starts from the NMR spectra only | phase-report |
| R-case-02 | case | Environment checks before any spawn, stop on a failure | A team spawned without solver or database fails late and wastes the run | phase-report |
| R-case-03 | case | No filesystem search for a missing database or binary | Agents spent iterations searching the disk instead of reporting it | phase-report |
| R-case-04 | case | Read the formula from a sidecar file before asking | A prompt stalls an unattended run | phase-report |
| R-case-05 | case | Create the run record before any spawn | Work done before the record exists is missing from it | phase-report |
| R-case-06 | case | Work folder outside the dataset | A later blind run of the same data finds earlier results there | phase-report |
| R-case-07 | case | Push, never pull: the coordinator sends every [BEGIN] | Idle teammates are woken by messages only, so the run stalls | run-record |
| R-case-08 | case | Headless run: drive every stage inline and read the artefacts | A headless process exits when the turn ends while it waits | run-record |
| R-case-09 | case | Every teammate states its runtime model, recorded as a self-report | The model behind an agent was unknown or wrong in earlier runs | phase-report |
| R-case-10 | case | No model argument in a spawn call | An environment setting overrides a pin and hides the real model | phase-report |
| R-case-11 | case | The coordinator never hand-writes the progress log or the results | A hand-written copy is not the record | phase-report |
| R-case-12 | case | One note per validated message, a phase note before every [BEGIN] | The record cannot time or replay a phase without them | phase-report |
| R-case-13 | case | Validate the required fields of each structured message | A message without its fields breaks the loop checks and the declaration | phase-report |
| R-case-14 | case | Declare against the explicit ranking id from the analyst | The newest ranking is the cross-check ranking, not the decisive one | phase-report |
| R-case-15 | case | Coverage gate before the identity gate and the declaration | A family never searched cannot be recovered by ranking | benchmark |
| R-case-16 | case | Identity review before the declaration, a flag downgrades the name | Agents attach wrong trivial names to correct structures | uat-log |
| R-case-17 | case | Close the record after finalize and on every exit | An open record stays bound to the session and a second run writes into it | phase-report |
| R-case-18 | case | The coordinator never picks peaks, runs the solver or ranks | Work done by the coordinator escapes the specialists' reviews | phase-report |
| R-case-19 | case | A refused command is a normal result: do the named step and retry | A refusal read as a failure stops an unattended run | phase-report |
| R-case-20 | case | Finalize refuses until the identity and coverage verdicts exist | A proposal without the checks reaches the record | phase-report |
| R-case-21 | case | The agent-teams flag must be set | Without it the named spawns do not form a team | phase-report |
| R-case-22 | case | Coverage ledger counts searched, not ranked, families | A ranked-only count loses families whose conversion was skipped | phase-report |
| R-case-28 | case | Read the time budget once after the record exists and note it | A coordinator that does not know its limit iterates until the launcher stops the run | run-record |
| R-case-29 | case, monitoring, run-record | On every wake read the budget; at reserve start no new iteration, at closing wait for none; declare the best result reached and close the run | Two large runs kept iterating until the launcher stopped them at the limit and declared nothing | run-record |
| R-status-01 | status | Meaning of the three exit codes | The report must tell ready from not ready | phase-report |
| R-status-02 | status | Exit 127 means the CLI is missing: stop with that message | There is no JSON to report from | phase-report |
| R-status-03 | status | On exit 2 the detail comes from the stdout JSON | The probe's message is on stdout, not on stderr | phase-report |
| R-status-04 | status | Check the accurate shift tier | Without it the ranking silently differs from the one the skill relies on | measurement |
| R-gates-01 | coordinator-gates | Coverage gate before the identity gate and the declaration, deterministic | A family never searched cannot be recovered by ranking | benchmark |
| R-gates-02 | coordinator-gates | Count searched, not ranked, families | A ranked-only count loses families whose conversion was skipped | phase-report |
| R-gates-03 | coordinator-gates | Record the coverage verdict with the command | Finalize reads the recorded verdict, not the note | phase-report |
| R-gates-04 | coordinator-gates | Reopen through the analyst; the coordinator ranks nothing | The identity gate and the declaration would read a stale ranking | phase-report |
| R-gates-05 | coordinator-gates | Identity review of the declared candidate, before the declaration | Agents attach wrong trivial names to correct structures | uat-log |
| R-gates-06 | coordinator-gates | The devil's advocate records its own identity verdict | The coordinator cannot write a verdict that is the other agent's judgement | phase-report |
| R-gates-07 | coordinator-gates | A flag becomes a caveat and never blocks | A blocked run hands the owner no result | phase-report |
| R-gates-08 | coordinator-gates | A silent devil's advocate is asked twice, then recorded as unavailable | A run that waits for a silent teammate never finishes | phase-report |
| R-loop-01 | loop-patterns | Quality pattern reopens only on all top candidates implausible or questionable, once | Without the ranking record the pattern fires falsely before ranking | uat-log |
| R-loop-02 | loop-patterns | Review loop stalls: same objection twice in a row, detected from the recorded validation results or two copies, triggers the coordinator | A repeated objection burns iterations without progress | run-record |
| R-loop-03 | loop-patterns | Coverage gap counts searched, not ranked, families and reopens until covered | A whole multiplicity class was never in the search space | benchmark |
| R-loop-04 | loop-patterns | The solver-level patterns (elimination thrashing, zero solutions, explosion, churning) with their counts | Repeated blind retries of one approach waste the iteration budget | uat-log |
| R-rrec-01 | run-record | The coordinator never writes the progress log or the results by hand | A hand-written copy is not the record | phase-report |
| R-rrec-02 | run-record | Work files outside the dataset, absolute paths | A later blind run of the same data finds earlier results | phase-report |
| R-rrec-03 | run-record | Declare against the explicit ranking id, never latest | The newest ranking is the cross-check ranking | phase-report |
| R-rrec-04 | run-record | Close the record right after finalize | An open record stays bound to the session | phase-report |
| R-rrec-05 | run-record | A refusal with exit 3 is a normal result; do the named step and repeat | A refusal read as a failure stops an unattended run | phase-report |
| R-mult-01 | multiplicity-ambiguity | Every viable family searched separately | The correct family is otherwise never handed to LSD | benchmark |
| R-mult-02 | multiplicity-ambiguity | Decide ambiguity from the program's boolean, not by eye | A judgement by eye missed the unedited spectrum | phase-report |
| R-mult-03 | multiplicity-ambiguity | Cap of three families, truncation documented | Each family is a full solver run; a silent drop hides a viable family | phase-report |
| R-mon-01 | monitoring | Primary defence: the engineer waits for its solver within its turn; backstop when woken without an iteration signal: read the solver wait and the run status, wake the engineer by message while a round is still running, record the note only when the round finished without a signal, never run a specialist step | A headless run that waits for a signal that never comes exits when the turn ends | run-record |
| R-mon-03 | monitoring | Safety cap of ten iterations, then ranking with a caveat | A loop without a cap never ends | phase-report |
| R-mon-04 | monitoring | The ranking directive embeds the shift list and the paths and requests the accurate tier | The analyst has no other source for the inputs, and a ranking on another tier differs silently | phase-report |
| R-mon-05 | monitoring | Close-out order: current ranking -> coverage (no reopen) -> identity -> declare; solutions without ranking -> one ranking; nothing -> close with a budget reason | A run the launcher stops leaves no declaration and no closed record | run-record |
| R-mon-06 | monitoring, case | Close and termination reasons say "time budget", never "time limit" or "deadline" | The run report reads those words as a run the launcher cut off | phase-report |
| R-intv-01 | intervention | An advisory says what to fix, not how | The agent keeps the autonomy to decide the implementation | phase-report |
| R-intv-02 | intervention | One counter per loop pattern | A global counter masks which failure mode recurs | phase-report |
| R-intv-03 | intervention | The diagnostic specialist only at the second recurrence | The specialist is overkill for issues the basic diagnosis catches | phase-report |
| R-intv-04 | intervention | Escalate after ten failed cycles of one pattern and declare the hand-over | A loop without a cap never hands over to the owner | phase-report |
| R-intv-05 | intervention | One re-examination for the quality pattern, then honest termination | A quality failure is a peak-picking issue the solver specialist cannot fix | uat-log |
| R-adv-01 | advisory-templates | Advisories go by message to the running teammate, never by re-spawn | A re-spawned agent starts without its context and constraint inventory | phase-report |
| R-eng-01 | ailsa-lsd-engineer | No peak picking, no ranking by the engineer | The independent reviews of the NMR chemist and the analyst are bypassed | phase-report |
| R-eng-02 | ailsa-lsd-engineer | Send the iteration report the moment the solver exits, before analysis and conversion | An idle coordinator is woken by messages only, so the run hangs | run-record |
| R-eng-04 | ailsa-lsd-engineer | Read the previous LSD file, never rebuild from memory | Constraints rebuilt from memory get dropped | phase-report |
| R-eng-05 | ailsa-lsd-engineer | HMBC correlations are added in batches of three to five | A conflicting batch can be traced and taken out again | uat-log |
| R-eng-07 | ailsa-lsd-engineer | An aromatic ring is expected when shifts lie in the aromatic region | A plausible solution without the expected ring is not accepted | chemistry-necessity |
| R-eng-08 | ailsa-lsd-engineer | Safety cap of about ten iterations | A loop without a cap never ends | phase-report |
| R-eng-09 | ailsa-lsd-engineer | Zero-solution recovery in a fixed order (last batch, sp2 parity, H budget, artefacts) | Blind retries waste the iteration budget | lsd-necessity |
| R-eng-10 | ailsa-lsd-engineer | Convergence stall stops adding correlations and ranks with a caveat | Repeated retries of one approach waste the budget | uat-log |
| R-eng-11 | ailsa-lsd-engineer | Dataset folder read-only, no hand-written progress log | Later blind runs find earlier results; a hand copy is not the record | phase-report |
| R-eng-12 | ailsa-lsd-engineer | Every labelled field in the iteration report | Loop detection parses the fields | phase-report |
| R-eng-14 | ailsa-lsd-engineer | Constraint inventory block in every file, written in one write | The counts drift from the commands | phase-report |
| R-eng-16 | ailsa-lsd-engineer | One run per viable multiplicity family, each recorded as searched | The correct family is never handed to LSD | benchmark |
| R-eng-17 | ailsa-lsd-engineer | Fragment search with the formula, smaller fragments only, a failure reported as unavailable, no filesystem search | The database could hand over the answer; the disk search cost iterations | phase-report |
| R-eng-18 | ailsa-lsd-engineer | The fragment filter joins the single filter-expression line | A second line aborts LSD | lsd-necessity |
| R-eng-20 | ailsa-lsd-engineer | Review request before every solver input, direct resubmission after a block, new review after any edit | The file that runs is not the file that was reviewed | phase-report |
| R-eng-21 | ailsa-lsd-engineer | Run the solver through the runner, family runs marked | A hand-run solver once reported success without the ring filters | phase-report |
| R-eng-22 | ailsa-lsd-engineer | The aromatic ring emerges from cross-ring pairs; ring bonds only as a documented escalation | Forced ring bonds hide whether the data support the ring | uat-log |
| R-eng-24 | ailsa-lsd-engineer | Ask the NMR chemist directly for re-picking or more HMBC | A gap in the peak data waits on the coordinator | phase-report |
| R-eng-25 | ailsa-lsd-engineer | Stay in the turn until every solver round started has finished, waiting with `ailsa lsd wait` | The end of a background solver wakes nobody, so the team idles until an outside nudge | run-record |
| R-eng-26 | ailsa-lsd-engineer, case | Solver --timeout within the longest solver timeout of `ailsa run budget`; none under 60 s; also for re-runs | A round that runs into the closing time leaves no room to rank, review and declare before the limit | run-record |
| R-da-01 | ailsa-devils-advocate | No LSD edits, no peak picking, no ranking by the devil's advocate | The independent check is lost if the checker changes the file | phase-report |
| R-da-03 | ailsa-devils-advocate | Count comparison between iterations with severities | Constraint loss between iterations | phase-report |
| R-da-04 | ailsa-devils-advocate | Content comparison of filter, bond and grouping lines | Counts can match while content is lost | phase-report |
| R-da-05 | ailsa-devils-advocate | Severity classes and the decision per class | An approval without a defined bar | phase-report |
| R-da-07 | ailsa-devils-advocate | Hard heteroatom constraints need direct evidence | A wrong hard constraint excludes the true structure | uat-log |
| R-da-08 | ailsa-devils-advocate | Name check by independent reasoning, no identity tool, advisory only | Agents attach wrong trivial names to correct structures | uat-log |
| R-da-10 | ailsa-devils-advocate | Multiplicity evidence is closed only by an actual search | A flag argued away leaves the correct family unsearched | benchmark |
| R-da-12 | ailsa-devils-advocate | Mechanical check by command, then the judgement checks | The command does not reach grouping, detection coverage and heteroatom evidence | phase-report |
| R-da-15 | ailsa-devils-advocate | Approve with the command so the approval is recorded; override only with a reason | A prose approval is not the record | phase-report |
| R-da-16 | ailsa-devils-advocate | The devil's advocate records its own identity verdict and does not challenge the ranking outside the request | The coordinator cannot write the other agent's judgement | phase-report |
| R-da-17 | ailsa-devils-advocate | The devil's advocate runs the validation command on every file version it reviews, also a blocked stale path | A review without a recorded check result does not reach the coordinator, which reads the record | run-record |
| R-vchk-01 | validation-checks | Ring exclusion block present, judged against the expected skeleton | A block not carried forward readmits strained rings | phase-report |
| R-vchk-02 | validation-checks | Filter lines need exactly one filter-expression line | Filters are inactive, or the solver aborts on a second line | lsd-necessity |
| R-vchk-03 | validation-checks | No DEFF NOT line | The solver aborts on it | lsd-necessity |
| R-vchk-04 | validation-checks | Small-ring exception for the expected skeleton | Excluding small rings removes a real epoxide | chemistry-necessity |
| R-vchk-05 | validation-checks | Signal grouping reaches the file | Close signals are never expressed as grouping | phase-report |
| R-vchk-06 | validation-checks | Equivalence pairs cross the ring, critical | Within-group pairs stop the ring from emerging | uat-log |
| R-vchk-07 | validation-checks | Equivalence pairs come from the detect command | Hand-assigned pairs join atoms of one shift group | uat-log |
| R-vchk-08 | validation-checks | Grouped HMBC notation kept, critical | An ambiguous correlation becomes an assignment | phase-report |
| R-vchk-10 | validation-checks | Detection constraints beyond the carbonyl are written | Mandatory neighbours found but never entered | phase-report |
| R-vchk-11 | validation-checks | sp2 parity, critical | An odd count gives zero solutions | chemistry-necessity |
| R-vchk-12 | validation-checks | Hydrogen budget, critical | The solver must place every formula hydrogen | lsd-necessity |
| R-vchk-13 | validation-checks | Correlation order is a warning only | The solver accepts either order; the check never blocks | lsd-necessity |
| R-vchk-14 | validation-checks | One HSQC line per atom, critical | A second line aborts the run | lsd-necessity |
| R-vchk-15 | validation-checks | HMBC atoms and protons declared, critical | An undeclared reference aborts the solver | lsd-necessity |
| R-vchk-16 | validation-checks | Filter block complete in every file | Dropped filters readmit strained rings | phase-report |
| R-vchk-17 | validation-checks | Ranking prerequisites present | The ranking may judge a right structure by an arbitrary assignment | phase-report |
| R-vchk-18 | validation-checks | ELIM not before all HMBC are in | ELIM hides a wrong line instead of exposing it | lsd-necessity |
| R-vchk-20 | validation-checks | Fragment file exists, inventory claim matches the file | A missing goodlist aborts or is silently dropped | lsd-necessity |
| R-vchk-21 | validation-checks | One expression naming every filter, critical | A second line aborts; an unnamed filter is inactive | lsd-necessity |
| R-vchk-22 | validation-checks | Aromatic expectation checked after ranking, warning only | A solution set without the expected ring is accepted | chemistry-necessity |
| R-invv-01 | inventory-validation | Inventory counts match the file, critical | Drifting counts make comparisons meaningless | phase-report |
| R-invv-02 | inventory-validation | No regression of counts against the previous inventory | A constraint is lost between iterations | phase-report |
| R-invv-03 | inventory-validation | Content preserved item by item | Counts match while content is lost | phase-report |
| R-invv-05 | inventory-validation | Explicit-range HMBC is immune to ELIM | ELIM cannot act on it | lsd-necessity |
| R-invv-06 | inventory-validation | No ELIM in the first iteration before all HMBC are in | ELIM hides a wrong line | lsd-necessity |
| R-invv-07 | inventory-validation | Plain equivalence COSY can be dropped by ELIM | ELIM drops the aromatic pair | lsd-necessity |
| R-invv-09 | inventory-validation | Hard heteroatom constraint needs direct or convergent evidence | A wrong hard constraint excludes the true structure | uat-log |
| R-invv-11 | inventory-validation | Legacy fallback when the inventory block is missing | Older files lack the block | phase-report |
| R-nmrc-01 | ailsa-nmr-chemist | No LSD files, no ranking, no solver run by the chemist | The independent reviews of the engineer and the analyst are bypassed | phase-report |
| R-nmrc-02 | ailsa-nmr-chemist | Fewer signals than atoms usually means equivalent atoms; check symmetry and HSQC intensities | Equivalent atoms read as missing data lose the structure | chemistry-necessity |
| R-nmrc-03 | ailsa-nmr-chemist | Guided HMBC picking with 13C, DEPT and HSQC cross-validation | Raw HMBC picking finds hundreds of noise peaks | phase-report |
| R-nmrc-04 | ailsa-nmr-chemist | Neighbour output is advisory, never the sole basis of a hard heteroatom constraint; read the whole distribution | Typical means sometimes, and a wrong hard constraint excludes the true structure | uat-log |
| R-nmrc-05 | ailsa-nmr-chemist | Report raw frequencies, never renormalised | A renormalised frequency is inflated and fabricated | phase-report |
| R-nmrc-06 | ailsa-nmr-chemist | Aromatic carbon at 145-160 ppm is ambiguous between ring-oxygen and benzylic substitution | Detection oxygen frequency is raised in both cases and cannot separate them | uat-log |
| R-nmrc-07 | ailsa-nmr-chemist | Carbonyl is the only hard heteroatom constraint that may draw on detection, from converging sources | A single probability does not establish a carbonyl | chemistry-necessity |
| R-nmrc-08 | ailsa-nmr-chemist | Heteroatom placement from direct evidence, otherwise left open for ranking | An over-constrained heteroatom excludes the true structure, which ranking cannot recover | uat-log |
| R-nmrc-09 | ailsa-nmr-chemist | Hydrogen budget gap: check OH and NH first, change multiplicities last and only with DEPT evidence | OH and NH are invisible in HSQC | lsd-necessity |
| R-nmrc-10 | ailsa-nmr-chemist | Check the formula before applying detection; DEPT and HSQC outrank detection | Detection gives database frequencies, not chemical laws | uat-log |
| R-nmrc-11 | ailsa-nmr-chemist | Run detection for the three shift ranges and grouping for all shifts | Mandatory neighbours found but never entered | phase-report |
| R-nmrc-12 | ailsa-nmr-chemist | SNR floor 5; no manual curation by deleting peaks; overcount: symmetry first, then re-pick | Peaks below the floor are baseline ripple, not carbons | phase-report |
| R-nmrc-13 | ailsa-nmr-chemist | A carbonyl peak above the SNR floor is never discarded | Losing it misallocates the DBE and excludes the correct structure before LSD runs | uat-log |
| R-nmrc-14 | ailsa-nmr-chemist | SNR-floor HMBC pick; weak long-range correlations that clear the floor are real | A fraction-of-max threshold discards genuine 3J correlations | uat-log |
| R-nmrc-15 | ailsa-nmr-chemist | Flag potential 4J aromatic-to-benzylic correlations and report them, never drop them silently | The engineer needs the deferral decision | uat-log |
| R-nmrc-19 | ailsa-nmr-chemist | Intensity-symmetry check on HSQC-confirmed aromatic CH peaks | A para-substituted ring gives two signals of about twice the intensity, which the aromatic equivalence step needs | uat-log |
| R-nmrc-24 | ailsa-nmr-chemist | Hhb with no data means no exclusion, reported as no data | A missing table must not read as an absence of the bond | phase-report |
| R-nmrc-25 | ailsa-nmr-chemist | Detection overrides documented under conflicts | The coordinator records them | phase-report |
| R-nmrc-26 | ailsa-nmr-chemist | DBE self-check before the setup message | A deficit reveals an unassigned or lost peak such as a weak carbonyl | chemistry-necessity |
| R-nmrc-28 | ailsa-nmr-chemist | Multiplicity ambiguity check before the setup message | With one fixed multiplicity model the correct family is never searched | benchmark |
| R-nmrc-29 | ailsa-nmr-chemist | Evidence order: DEPT-135 sign, HSQC, HMBC, shift ranges, detection | The DEPT-135 sign is definitive and detection is a prior | chemistry-necessity |
| R-nmrc-31 | ailsa-nmr-chemist | Carbons closer than one data point are unresolvable and reported for grouping | The correlation may be assigned to the wrong carbon | chemistry-necessity |
| R-nmrc-32 | ailsa-nmr-chemist | Multiplicity conflict resolved to one value in the evidence order, conflict documented | An unresolved conflict reaches LSD as two answers | chemistry-necessity |
| R-nmrc-36 | ailsa-nmr-chemist | Downgrades: ambiguity at most Medium, no HMBC on a quaternary Low, unresolved DEPT/HSQC conflict Medium at best | An atom without support cannot be reported as confident | chemistry-necessity |
| R-nmrc-41 | ailsa-nmr-chemist | Answer a re-analysis request from the engineer or the devil's advocate directly | A gap in the peak data waits on the coordinator otherwise | phase-report |
| R-ana-01 | ailsa-solution-analyst | No LSD files, no peak picking, no solver run by the analyst | The independent reviews of the engineer and the chemist are bypassed | phase-report |
| R-ana-02 | ailsa-solution-analyst | Both ranking calls on the accurate tier | A ranking on another tier differs silently from the one the skill relies on | measurement |
| R-ana-03 | ailsa-solution-analyst | Order by the shiftpred posterior | The posterior uses the calibrated per-carbon uncertainty | measurement |
| R-ana-04 | ailsa-solution-analyst | Report error, within-tolerance and match counts next to the posterior as facts | Incomplete coverage suggests a wrong structure | measurement |
| R-ana-05 | ailsa-solution-analyst | A support flag is information for judgement, never a reason to discard a candidate | A flagged environment can still be the right structure | measurement |
| R-ana-08 | ailsa-solution-analyst | Report both rankings; the atom-by-atom ranking decides, disagreement reported | Nearest-line borrows lines that belong to other atoms | phase-report |
| R-ana-09 | ailsa-solution-analyst | Report a missing DUPL 1 to the coordinator | LSD kept one arbitrary assignment, so a right structure may be judged wrongly | phase-report |
| R-ana-10 | ailsa-solution-analyst | Near tie: report rank 1 and rank 2, name the deciding carbons, draft rank 2 as an alternative not excluded | A wrong winner is declared in a near tie | phase-report |
| R-ana-11 | ailsa-solution-analyst | Canonicalise a candidate before predicting | An un-aromatised ring predicts as a diene and gives a false implausible verdict | phase-report |
| R-ana-12 | ailsa-solution-analyst | Plausibility checks: functional groups, DBE, strain, natural-product likelihood | A structure that contradicts the formula or the spectrum is not a result | chemistry-necessity |
| R-ana-14 | ailsa-solution-analyst | Aromatic ring verification in two tiers, warning only | A solution set without the expected ring is accepted | chemistry-necessity |
| R-ana-15 | ailsa-solution-analyst | 4J explanation is a post-hoc annotation, no advice to remove correlations | ELIM already handles them | phase-report |
| R-ana-17 | ailsa-solution-analyst | Downgrades: ambiguity at most Medium, no HMBC on a quaternary Low, unresolved DEPT/HSQC conflict Medium at best | An atom without support cannot be reported as confident | chemistry-necessity |
| R-ana-20 | ailsa-solution-analyst | Identity derived by the tool, never from recalled knowledge | Agents attach wrong trivial names to correct structures | uat-log |
| R-ana-21 | ailsa-solution-analyst | Identity rendered by the tool verdict; non-confirmed names marked tentative | The name is downgraded, never the structural result | uat-log |
| R-ana-22 | ailsa-solution-analyst | Declaration draft names the decisive ranking id | The newest ranking is the cross-check ranking | phase-report |
| R-ana-23 | ailsa-solution-analyst | No report or ranking file written by the analyst | A hand-written copy is not the record | phase-report |
| R-nmrb-01 | nmr-basics | DEPT-135 negative peaks are CH2, never inverted or ignored | A negative peak is a CH2 carbon, not noise | chemistry-necessity |
| R-deref-01 | dereplicate | Report the tie group as it is, do not resolve it by order | Any order inside a tie is arbitrary and presents one stereoisomer as the answer | phase-report |
| R-pred-01 | predict | The HOSE backend is for comparison only, never chosen automatically | It reports no uncertainty per carbon | phase-report |
| R-pred-02 | predict | A support flag is information, not a rejection | A flagged environment can still be right | measurement |
| R-san-01 | sanitise | Names never go on the command line | A command line stays in the process list and history of a session that must remain blind | phase-report |
| R-san-02 | sanitise | Only the exit code of the check proves sanitisation | A re-reading is the step that let names through | uat-log |
| R-san-03 | sanitise | Blind CASE only in a fresh session | The session has seen the identity, and per-folder memory carries answers | uat-log |
| R-san-04 | sanitise | A file the check cannot see into is never counted as clean | An unseen file may hold the name | phase-report |

## Replaced by this phase

| Rule | File | Rule in short | Replaced by |
|------|------|---------------|-------------|
| R-zero-04 | diagnose-zero-solutions | Fixed carbon and proton tolerance for a one-bond artefact | The peak widths of the run itself (replaced-measured) |
| R-lsdref-06 | lsd-reference | Fixed 1.5 and 0.3 ppm window for the one-bond artefact | The peak widths of the run itself, as for R-zero-04 |
| R-case-25 | case | Team namespace, task ledger, task-list monitoring and team cleanup | The route of the preceding spike: named spawns, messages and the run record (replaced-route) |
| R-case-26 | case | Quality (mean error) field in the ranking message | The Margin field, from the measured error distribution (replaced-measured) |
| R-case-27 | case | Validation verdicts relayed through the coordinator | the direct reply to the engineer; the coordinator reads the recorded review result (validation result and approval); the `[COPY]` message stays as a courtesy (replaced-route; owner decision after the first test round) |
| R-loop-05 | loop-patterns | Quality pattern also fires on best shift error above a fixed ppm value with at most a fixed solution count | Fixed ppm thresholds removed on the measured basis of the shift-error distribution (replaced-measured) |
| R-case-25 (also in monitoring and advisory-templates) | monitoring, advisory-templates | Task list as status ledger, task blocks for iterations, team deletion after shutdown requests | The named-spawn route: messages, the run record and `ailsa run status` (replaced-route) |
| R-case-27 (also in monitoring) | monitoring | The coordinator relays the devil's advocate's verdict | the direct reply to the engineer; the coordinator reads the recorded review result (validation result and approval); the `[COPY]` message stays as a courtesy (replaced-route; owner decision after the first test round) |
| R-case-26 (also in advisory-templates) | advisory-templates | Error tier and confidence words in the results tables | Posterior, margin to rank 2, error and per-carbon support reported as facts (replaced-measured) |
| R-loop-05 (also in advisory-templates) | advisory-templates | Quality advisory triggered by a fixed shift-error value | The primary criterion only (replaced-measured) |
| R-zero-04 (also in monitoring and intervention) | monitoring, intervention | Fixed ppm windows for the one-bond artefact in the diagnose steps and advisories | The peak widths of the run itself (replaced-measured) |
| R-eng-15 (also R-da-13) | ailsa-lsd-engineer, ailsa-devils-advocate | Task claiming, task updates and team posts | Named spawns and direct messages (replaced-route) |
| R-eng-19 | ailsa-lsd-engineer | Do not run the solver before the devil's advocate approves (text rule) | The solver refuses a file without the approval of exactly that content; one sentence tells the engineer what the refusal means (replaced-gate) |
| R-da-02 | ailsa-devils-advocate | No approval of a file with a critical issue (text rule) | The approval command; an override needs a recorded reason (replaced-gate) |
| R-da-06 | ailsa-devils-advocate | A file hash changed after approval is critical | The content-bound approval in `ailsa lsd validate --approve` and the solver refusal (replaced-gate) |
| R-da-09 | ailsa-devils-advocate | Run the identity review unprompted when no trigger arrives | Acting only on the coordinator's request, with the coordinator recording an unavailable verdict after two unanswered requests (replaced-gate) |
| R-da-14 | ailsa-devils-advocate | The coordinator relays the verdict to the engineer | the direct reply to the engineer; the coordinator reads the recorded review result (validation result and approval); the `[COPY]` message stays as a courtesy (replaced-route; owner decision after the first test round) |
| R-gates-09 | coordinator-gates | Proceed with a note "review unavailable" when the devil's advocate does not reply | The two-request rule and the evidenced unavailable verdict, accepted by the command only with the request on record (replaced-gate) |
| R-invv-08 | inventory-validation | File hash check by the engineer at the solver call (md5 in the approval message) | The content-bound approval in `ailsa lsd validate --approve` and the solver refusal (replaced-gate) |
| R-nmrc-17 | ailsa-nmr-chemist | Digital resolution tiers with 1.5, 2.0 and 3.0 ppm windows | Peak widths of the run (replaced-measured) |
| R-nmrc-18 | ailsa-nmr-chemist | 1J leakage window of 1.5 ppm and 0.3 ppm | Peak widths of the run (replaced-measured) |
| R-nmrc-34 | ailsa-nmr-chemist | Per-atom confidence with a prediction-quality factor from mean error tiers | Resolution and correlation support (replaced-measured) |
| R-nmrc-35 | ailsa-nmr-chemist | Mean error above 3.5 ppm makes an atom Low | Replaced-measured (replaced-measured) |
| R-nmrc-39 | ailsa-nmr-chemist | Task claiming, task updates and task-list monitoring | Named spawns and messages (replaced-route) |
| R-ana-06 | ailsa-solution-analyst | Quality tier table by matched share and mean error | Posterior, margin and support (replaced-measured) |
| R-ana-07 | ailsa-solution-analyst | Quality from mean error alone in the nearest-line output | Replaced-measured (replaced-measured) |
| R-ana-16 | ailsa-solution-analyst | Per-atom confidence with mean error tiers and a downgrade above 3.5 ppm | Per-carbon sigma, status and support (replaced-measured) |
| R-ana-24 | ailsa-solution-analyst | Task claiming, task updates and team posts | Named spawns and messages (replaced-route) |
| R-ana-25 | ailsa-solution-analyst | Quality field in the ranking message | The Margin field (replaced-measured) |

## Removal list

| Rule | File | Rule in short | What it said and why it goes: no evidence |
|------|------|---------------|-------------------------------------------|
| R-diag-10 | ailsa-diagnostic | Cite reference files instead of re-explaining | Style rule; no failure behind it |
| R-diag-11 | ailsa-diagnostic | A fixed number of findings and fixes per report | Counts with no failure behind them; the same in the report template (R-rep-01) |
| R-zero-09 | diagnose-zero-solutions | Minimum carbon spacing of 1.5 resolution points | The factor had no source; the spacing is now one data point |
| R-exp-02 | diagnose-solution-explosion | ELIM above 3 is excessive, 3 is the ceiling | No run or measurement singles out 3 |
| R-exp-04 | diagnose-solution-explosion | Ratio bands with expected solution counts and a 0.5 fail line | Cutoffs and predicted counts without any measurement; the ratio stays as context |
| R-exp-06 | diagnose-solution-explosion | Fixed threshold steps, search window and correlation count for floating quaternary carbons | Numbers without evidence; the procedure stays, the values go |
| R-rep-01 | diagnostic-report | Typical number of findings and fixes | Counts with no failure behind them |
| R-lsdref-14 | lsd-reference | ELIM ceiling of 3 and fixed plausibility numbers | No run or measurement singles out the numbers; plausibility now rests on shifts and double-bond equivalents |
| R-lsdref-19 | lsd-reference | Solution-count bands (10-100, over 100) | Cutoffs without any measurement; the count stays as context |
| R-lsdsearch-02 | lsd-search | Always one fragment, never several | No run or measurement showed harm from several; the size guard stays as a Phase 108 decision, and the file still carries one goodlist |
| R-lsdsearch-08 | lsd-search | Family with more than about 50 solutions is not converted | The number had no source |
| R-case-23 | case | A fixed number of failed intervention cycles named in the command | The number had no source; the reference carries the procedure and the limit |
| R-case-24 | case | Tell the user which file the formula came from | A courtesy line with no failure behind it |
| R-mon-02 | monitoring | Smoke test: a five-minute timeout per checkpoint | The number had no source; the checkpoints stay |
| R-adv-02 | advisory-templates | Do not duplicate agent knowledge in prompts | A style rule with no failure behind it |
| R-eng-03 | ailsa-lsd-engineer | Convert only up to about 20 solutions, none above about 50 | The two numbers had no source; the text says to convert a set small enough to rank |
| R-eng-06 | ailsa-lsd-engineer | Batch selection numbers (3.0 ppm, 0.2 ppm, top quartile) | No run or measurement singles out the numbers; the criteria stay without them |
| R-eng-13 | ailsa-lsd-engineer | No follow-up message about the same iteration | No failure behind it; the revised-suffix form stays as a format |
| R-da-11 | ailsa-devils-advocate | No follow-up message about the same iteration | No failure behind it; the revised-suffix form stays as a format |
| R-vchk-09 | validation-checks | PROP used where documented | A consistency note with no incident behind it; the NMR chemist's own constraint documentation stays |
| R-vchk-19 | validation-checks | ELIM above a fixed N is excessive | No run or measurement singles out the ceiling; the value is judged from the run's history |
| R-invv-04 | inventory-validation | Excessive ELIM value without documented escalation history | The same ceiling without evidence, as above |
| R-invv-10 | inventory-validation | Detection item pending three or more iterations | The number had no source; the check now asks for a stated reason |
| R-nmrc-16 | ailsa-nmr-chemist | SNR quality tiers with threshold, HMBC share and batch-size strategy | Numbers without any measurement behind them: no evidence |
| R-nmrc-20 | ailsa-nmr-chemist | Cutoff of 1.6 times the class median intensity | Factor without measurement: no evidence |
| R-nmrc-21 | ailsa-nmr-chemist | Hybridisation cutoffs 80 percent and 40-60 percent | Cutoffs without measurement; the frequencies are read, not thresholded: no evidence |
| R-nmrc-22 | ailsa-nmr-chemist | Numeric restatement of the neighbour labels (0.95, 0.5-0.9, 0.01) | The tool reports the label; a second copy can drift: no evidence |
| R-nmrc-23 | ailsa-nmr-chemist | Numeric restatement of the hhb forbidden cutoff (1 percent) | The tool reports the verdict: no evidence |
| R-nmrc-27 | ailsa-nmr-chemist | SNR 3-4 ripple and SNR 8 carbonyl numbers in the DBE flag | Numbers without measurement: no evidence |
| R-nmrc-30 | ailsa-nmr-chemist | Trust percentages 100/95/80/70/60 and SNR bands 30 and 10 for conflicts | Numbers without measurement: no evidence |
| R-nmrc-33 | ailsa-nmr-chemist | Shift heuristics with fixed ppm ranges for multiplicity fallback | Ranges without evidence: no evidence |
| R-nmrc-37 | ailsa-nmr-chemist | Targeted threshold reduction failed makes a quaternary Low | No stated failure behind it: no evidence |
| R-nmrc-38 | ailsa-nmr-chemist | Per-structure confidence percentages in the chemist file | The structure confidence is the analyst's part and the percentages have no measurement: no evidence |
| R-nmrc-40 | ailsa-nmr-chemist | The pitfall that too many LSD solutions usually mean too few constraints | Descriptive statement with no failure behind it: no evidence |
| R-ana-13 | ailsa-solution-analyst | Systematic-deviation check with a stereochemistry guess | A guess with no incident behind it: no evidence |
| R-ana-18 | ailsa-solution-analyst | Per-structure confidence percentages 80 and 50 | Cutoffs without measurement; the analyst judges from the atoms: no evidence |
| R-ana-19 | ailsa-solution-analyst | Err on the side of honesty | A style rule with no incident behind it: no evidence |

## Loss audit

The inventory was re-run against the reworked tree: every rule unit of the old skill (all files, the change log excluded) was matched to the new text. The private outputs stay outside the repository.

| Measure | Count |
|---------|-------|
| Old rule units | 1702 (29 files) |
| Found unchanged in the new text | 1358 |
| Found reworded | 322 |
| Not found | 22 |

Verdicts for the 22 units not found (each unit has one; unresolved: 0):

| Verdict | Units |
|---------|-------|
| removed-no-evidence | 8 |
| replaced-route | 7 |
| found (matched by the checker to a reworded rule) | 4 |
| replaced-measured | 2 |
| replaced-gate | 1 |

Rules by decision (one row per rule in the tables above):

| Decision | Rules |
|----------|-------|
| Kept, with the failure stated | 211 |
| Replaced | 29 |
| Removed, no evidence | 37 |

Kept rules by evidence class: phase-report 109, lsd-necessity 35, uat-log 26, chemistry-necessity 22, benchmark 8, measurement 6, run-record 5. Every kept rule has an observed or compelling class; none is class none.

Cross-check: the six rules behind the eight removed-no-evidence units (the units of one rule can repeat across files) are all in the removal list above, and the checker flagged no removal as lost silently. One kept rule of the private table (the completion message goes first) merges with another kept rule and carries no row of its own.

One open item remains in the command line: the validator still warns when the elimination value exceeds a fixed number, a ceiling the skill text no longer states, removed above for lack of evidence. This is an open item for a later code plan, not a skill-text matter.
