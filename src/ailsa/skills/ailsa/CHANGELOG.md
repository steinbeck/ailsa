# ailsa changelog

Each entry says which skill it applies to (see docs/SKILLS.md) and, for a change of behaviour,
which measurement supports it.

## 0.3.6

Applies to: ailsa (frontier skill).

- Neutral wording: all agents and the coordinator argue from data, LSD file and connectivity, with
  no compound names, compound classes or biosynthesis arguments. The analyst's "natural product
  likelihood" check is replaced by a check of the heteroatom arrangement, the strain check no
  longer refers to natural products, the analyst passes no name to `ailsa identify`, and G-IDENT
  also flags class terms. Basis: owner decision 2026-12-23 after reading 18 blind runs: agents used
  class terms in 10 of them, and one analyst searched the candidates for a class skeleton. No
  measurement of the effect yet.

## 0.3.5

Applies to: ailsa (frontier skill).

- ELIM never drops a COSY line: LSD stores a COSY without a longer range as a fixed bond between
  the two carbons (`COSY X Y` and `COSY X Y 3 3` alike). The LSD reference no longer says ELIM drops
  "HMBC or COSY" correlations, and the gate G-ELIM-4 (a plain equivalence COSY could be dropped)
  and its `elim-usage` sub-check are removed; `COSY X Y 3 3` stays the convention for equivalence
  pairs. Basis: LSD 3.5.3 on a pentane with `COSY 1 5`, plain or `3 3`, with `ELIM 1 0` or
  `ELIM 3 0`: error 420 every time, while `HMBC 1 5` with `ELIM 1 0` is dropped and solved
  (2026-12-21; the weblucy lane found it in LSD's source, `corr.c`).

## 0.3.4

Applies to: ailsa (frontier skill).

- Correction of 0.3.3: with ELIM, an HMBC range met beyond 3 bonds does use up an ELIM exception,
  one per atom pair, like a COSY met beyond 4 bonds. The `cosy-long-range` check is replaced by
  `elim-budget`, which counts both against the ELIM exceptions. Basis: LSD 3.5.3 on a pentane
  chain (ranges on two pairs: no solution with `ELIM 1 4`, one with `ELIM 2 4`; the earlier
  example used the same pair twice), and two benchmark files whose true structure LSD accepts
  only with one exception per long pair (2026-12-21).

## 0.3.3

Applies to: ailsa (frontier skill).

- Explicit HMBC path lengths: the LSD reference and the devil's advocate's checks give the second
  reason against a range such as `HMBC X Y 2 4`. Without an ELIM exception LSD counts a range above
  3 bonds only up to 3 bonds, so the 4J it is meant to allow is refused. G-ELIM-2 now applies with
  or without ELIM, and the new `ailsa lsd validate` checks `path-lengths` (CRITICAL; also the
  exact length of 4 or more without ELIM and a length above the ELIM bond limit, both of which
  stop LSD) and `cosy-long-range` (WARNING; each COSY met beyond 4 bonds uses up one ELIM
  exception) are listed. Basis: minimal LSD 3.5.3 examples (no solution with `HMBC 1 4 2 4` on a
  butane chain, one with `ELIM 1 4` added), and one benchmark dataset whose truth was excluded
  that way (no solution without ELIM, the truth among 22 candidates with it). Found by the
  WebLucy work, 2026-12-17; rechecked 2026-12-21.

## 0.3.2

Applies to: ailsa (frontier skill).

- The coordinator reads the run's time budget with `ailsa run budget` at the start and on every
  wake. Inside the reserve it starts no new iteration, in the closing time it waits for none; it
  then declares the best result reached (proposal, under-determined proposal or inconclusive) after
  the usual final checks, or closes the run with a budget reason when nothing can be ranked. Close
  and termination reasons say "time budget". Basis: second test round, in which two large runs kept
  iterating until the launcher stopped them at the limit and declared nothing; reserve and closing
  time measured on the closing phase of 14 completed team runs.
- The LSD engineer keeps every solver round inside the time that still fits and starts none when
  less than a minute is left. Same basis.

## 0.3.1

Applies to: ailsa (frontier skill).

- The devil's advocate runs `ailsa lsd validate` on every file version it reviews, also a blocked
  stale path, so that every review leaves a recorded check result; the coordinator reads review
  results from the record and the `[COPY]` message stays welcome. Basis: owner decision after the
  first test round, in which review results reached the coordinator by no copy in three runs.
- The coordinator reads review results and recurring objections from the validation and approval
  lines of the progress log: loop detection, the review advisory and the smoke checkpoint count a
  recorded validation result, and a `[COPY]` is noted when it arrives. Same basis.
- The LSD engineer stays in its turn until every solver round it started has finished, waiting
  with `ailsa lsd wait` for a solve that runs in the background. Basis: first test round, in which
  three large runs idled after a background solve until an outside nudge.
- Coordinator side of the same change: both lsd-iteration directives remind the engineer to wait
  for a background solve, and the stall recovery reads `ailsa lsd wait` and wakes the engineer by
  message when a round is still running.

## 0.3.0

Applies to: ailsa (frontier skill).

- The coordinator forms the team with four named spawns and addresses the teammates by name; the
  task tools, team creation and the team cleanup are gone. Supported by the team-mode spike
  (named spawns and `main` as the coordinator's name worked on both routes).
- Two direct channels: every solver input goes from the LSD engineer to the devil's advocate and
  runs only after its approval of that exact file, the devil's advocate answers the engineer and
  copies the coordinator, and engineer and devil's advocate may ask the NMR chemist directly.
- Gates and refusals: the coordinator never picks peaks, runs the solver or ranks; a refused
  command (exit 3) is a normal result that names the step to do; finalize waits for the identity
  verdict and, after a multiplicity-ambiguous signal, the coverage verdict.
- The prerequisite check requires the accurate shift tier.
- The ranking message carries a Margin field in place of the mean-error Quality label, supported
  by the measured error distribution of the shift predictions.
- Gate references: the coordinator records the coverage verdict, the devil's advocate records the
  identity verdict, and a devil's advocate that stays silent (no reply, or a reply without a
  recorded verdict) is asked a second time and then recorded as unavailable, which `finalize`
  turns into a caveat; the review can fail to happen but is never skipped silently.
- Loop patterns: the fixed trigger on the best shift error together with a small solution count is
  removed (supported by the measured error distribution of the shift predictions: it fired in a
  small share of runs, and in some of them the correct structure was already in the set); new
  pattern "Review loop stalls" for an objection that recurs in two consecutive copies.
- Run loop without task tools: `monitoring.md` drives the run by messages and the generated
  progress log only; the coordinator no longer relays the devil's advocate's verdict, waits for
  `[ITERATION-COMPLETE]` after a passed copy and leaves a single objection alone. Stall recovery
  reads the artefacts and `ailsa run status`.
- The ranking directive to the analyst requests the accurate shift tier on both ranking calls and
  asks for the Margin; results templates report posterior, margin, error and per-carbon support as
  facts, without error tiers; the fixed ppm windows in the diagnose steps use the peak widths of
  the run.
- New advisory for the Review loop stalls pattern in the intervention and advisory references.
- LSD engineer and devil's advocate run the review loop in their own files: every solver input
  (main, family, control, diagnostic) goes to the devil's advocate as a review request with the
  file hash, the devil's advocate approves with `ailsa lsd validate --approve` (with a recorded
  reason when it overrides a critical finding) and answers the engineer directly with a copy to
  the coordinator, and the devil's advocate records the identity verdict itself. Both agents list
  `SendMessage`, carry no task-tool wording and may ask the NMR chemist for a re-analysis. The
  fragment step states that `--formula` is required and that a failed search is reported as
  unavailable without a filesystem search. Removed for lack of evidence: the numbers in the batch
  selection and conversion size, and the no-follow-up rule on terminal messages.
- The run-record reference follows the copies for validation notes, the ranking note carries the
  Margin, and the gates and refusals are described.
- The devil's advocate's check references state the order of a review (mechanical checks from
  `ailsa lsd validate`, then the judgement checks, then the recorded approval with `--approve`,
  then the verdict to the engineer with a copy to the coordinator) and give each check the failure
  it prevents. The file-hash gate is replaced by the content-bound approval. Removed for lack of
  evidence: the PROP-documented note, the fixed ELIM ceiling and its escalation-history gate, and
  the three-iteration threshold for pending detection results.
- The coordinator command states the failure behind each rule; rules without evidence were removed
  (list in the phase's rule inventory).

- The diagnostic specialist's rules now each state the failure they prevent; rules without evidence
  were removed (list in the phase's rule inventory): the numeric cutoffs of the one-bond artefact
  tolerance, the constraint-to-atom ratio and its expected solution counts, the ELIM ceiling and
  the threshold-lowering steps. The close-carbon spacing is one data point.
- Fragment search has a failure branch: a missing or unreadable fragment database is reported as
  unavailable and the iteration continues without a goodlist, with no search of the filesystem.
- The ranking calls in the LSD references request the accurate shiftpred tier; the HOSE wording is
  gone.
- The run checklist ends with the review step: every solver input goes to the devil's advocate and
  runs only after approval of exactly that file.
- The LSD references state the failure behind each rule; rules without evidence were removed (the
  ELIM ceiling and plausibility numbers, the solution-count bands, the single-fragment limit, the
  family size number).
- Solution analyst: both ranking calls use the accurate tier. The quality tier table, "quality
  from the mean error alone" and the per-atom error tiers with the downgrade above a fixed ppm
  value are removed, supported by the measured shift-error distribution (a quarter of the correct
  answers lie above the old tier line with the accurate tier). The analyst judges from the
  posterior, the margin to rank 2 and the per-carbon sigma, status and support; the mean error
  stays a reported field. A near tie (gap small against the sigma of the deciding carbons, no
  numeric cutoff) is reported with the deciding carbons, and rank 2 goes into the declaration draft
  as an alternative that is not excluded. `[RANKING-COMPLETE]` carries Margin instead of Quality.
- NMR chemist: no prediction-quality tiers and no HOSE wording. The detection statistics are named
  as the reference database's shiftpred-based statistics and rebuilt bond-pair table; the
  hybridisation percentage cutoffs, the quality tier tables, the trust percentages and the
  intensity ratio factor are removed for lack of evidence. `detect hhb` with no data means no
  exclusion and is reported as "HHB: no data". The chemist answers `[REANALYSIS-REQUEST]` from the
  engineer and the devil's advocate directly with `[REANALYSIS-RESULT]`.
- Both agents list `SendMessage`, carry no task-tool wording and state the failure behind each
  rule.
- The dereplicate, predict and sanitise commands state the failure behind their remaining rules
  (tie group not resolved by order, HOSE backend for comparison only, names never on the command
  line, the check's exit code as the only proof); the help command carries no rules. The predict
  default stays the fast tier.

## 0.2.3

Applies to: ailsa (frontier skill).

- The database credit names the COCONUT 2.0 December 2026 release as the structure source
  (database versions 1–5 used an earlier COCONUT release); the compound and statistics counts follow database
  version 6. No behaviour, threshold or workflow change.

## 0.2.2

Applies to: ailsa (frontier skill).

- The ranking order comes from shiftpred's posterior over the candidate set; MAE and match counts
  stay as fields. The analyst text explains posterior, log_evidence, sigma, status and support;
  a flag never discards a candidate.
- `/ailsa:predict` describes shiftpred and its backends; `/ailsa:dereplicate` describes tie groups.
- The database credit names shiftpred 1.2.0 as the source of the COCONUT 13C shifts and an earlier COCONUT
  release as the source of the structures.
- Thresholds and quality tiers are unchanged; Phase 109 re-checks them against this phase's measurement.

## 0.2.1

Applies to: ailsa (frontier skill); the lean skill only for the fragment-search call.

- `/ailsa:status` and the coordinator's prerequisite step run `ailsa check --format json`; the
  coordinator stops on exit 1 or 2 and does not search the filesystem for what is missing.
- Fragment search passes `--formula` and returns only fragments smaller than the molecule.
- The devil's advocate runs `ailsa lsd validate` for the mechanical checks and keeps the
  judgement checks.
- `/ailsa:sanitise` writes a names file and runs `ailsa sanitise run` and `ailsa sanitise check`.
- `/ailsa:sanitise`: the check decodes PDF streams and PNG text chunks; files it cannot see into
  are left out of the copy and listed (`left_out_uncheckable`), and a `not checkable:` error is
  never clean.
- `/ailsa:sanitise`: the check also examines every directory above the checked folder, so the
  output folder's full path must not contain a listed name.
- `/ailsa:sanitise`: more structure-file suffixes are left out of the copy, and the check reports
  structure files and structure content (molfile, SD, MOL2, CDXML, InChI) as findings.
- `/ailsa:sanitise`: the re-check passes the same `--min-prefix N` as `ailsa sanitise run`.
- `ailsa lsd validate` resolves PROP neighbour lists (`ELEM L2 O` with `PROP 12 1 L2`) for the
  G-PROP-EVIDENCE listing and fails on a PROP it cannot resolve; the references describe the
  real PROP syntax.
- `ailsa fragment search` accepts periodic-table symbols only in `--formula` (no `D`/`T`, no zero
  counts; exit 2 otherwise) and echoes `formula_parsed` with `molecule_heavy_atoms`.
- `ailsa lsd validate` no longer exempts C=O candidates (Cq at 160-220 ppm) from the
  G-PROP-EVIDENCE listing: it lists every BOND to a heteroatom with the raw atom facts, and the
  devil's advocate applies the carbonyl exception (the rule itself is unchanged).
- `ailsa lsd validate`: a missing ring exclusion block (`DEFF F1`/`F2`) is a `WARNING` ("ring
  exclusion not active") the devil's advocate decides on; `DEFF NOT`, a second FEXP and DEFF lines
  without FEXP stay `CRITICAL`; a file without DEFF needs no FEXP.
- `/ailsa:status` and the coordinator's prerequisite step: on exit 2 they show the `detail` of
  the failed checks from the JSON on stdout (not stderr), and a missing `ailsa` CLI (shell exit
  127, `command not found`) stops with "install the ailsa package and put `ailsa` on PATH".
- Measurement: tooling only, no chemistry rule changed.

## 0.2.0

Applies to: ailsa (frontier skill) only; the lean skill writes the record since its 0.3.0. Recording only: no chemistry rule changed.

- New reference `references/run-record.md`: what the coordinator notes and in which format (the
  field names loop detection reads are unchanged), how it reads the progress log that
  `ailsa run render` generates, how model self-reports are recorded, and how every exit path
  declares the result with `ailsa run finalize` or closes the run with `ailsa run close`.
- The coordinator creates the run record as its first step after the environment checks
  (`ailsa run init <compound_path> --formula <formula> --skill ailsa --mode team`), before any
  team, task or spawn; after a context compaction the same command reads the run back.
- Every spawn prompt and the first push carry the absolute work folder `{work_dir}`; agents write
  there, and the dataset folder stays read-only. The coordinator no longer creates an analysis
  folder in the dataset.
- The coordinator records one `ailsa run note` per validated structured message and a `--phase`
  note before every `[BEGIN]` push; it reads the progress log that `ailsa run render` generates
  instead of writing `CASE-PROGRESS.md` itself. The multiplicity coverage ledger is kept as
  `Multiplicity coverage:` notes.
- Every exit path declares the result with `ailsa run finalize` naming the ranking id from
  `[RANKING-COMPLETE]` explicitly (never the newest ranking, which is the analyst's cross-check),
  or closes the run with `ailsa run close`, then renders; `final_results.md` is a rendering.
  `[RANKING-COMPLETE]` now requires `Ranking id` and `Declaration draft`; the solution analyst
  writes no report file.
- Each specialist's `[MODEL]` line is recorded as a self-report note under the agent's frontmatter
  name; the coordinator records its own model the same way.
- The web-view launch, the wall-clock timing stamps and the run manifest written into the dataset
  are gone; the record's event times and the phase notes replace the timing.
- References `timing` and `progress-format` are replaced by `run-record`.
- The solution analyst writes no report file and no ranking file: it ranks from the absolute work
  folder, reports the `ranking_id` of the atom-by-atom ranking as `Ranking id:` (the cross-check
  ranking is recorded later and would otherwise count as the newest) and sends a
  `Declaration draft:` (outcome, candidate, confidence, caveats, open questions, next steps) in
  `[RANKING-COMPLETE]`. The verdict-keyed identity rules now govern the message's `Identity:`
  line instead of a report header.
- The devil's advocate's name gate runs after `[RANKING-COMPLETE]` and before the result is
  declared, on the reported name and top SMILES in the coordinator's `[BEGIN] G-IDENT` message;
  a flag becomes a caveat of the declaration. Its file paths are under the work folder.
- The LSD engineer, the NMR chemist and the diagnostic specialist work in the absolute work
  folder: the engineer's file layout is `{work_dir}/iteration_NN/` (per-family runs in
  `iteration_NN_<family>/`, run with `ailsa lsd run compound.lsd --purpose family`, so the record
  tells main and family searches apart), and a ring-BOND escalation is stated in the
  `[ITERATION-COMPLETE]` message instead of a progress-log entry. The diagnostic specialist reads
  the generated progress log and writes `DIAGNOSTIC-REPORT.md` into the work folder. "Contribution
  Protocol" sections became "Message protocol to the coordinator": the coordinator records the
  agents' messages as notes, and no agent writes a progress log.
- The coordinator's procedures (monitoring, gates, advisory and result templates, intervention,
  loop patterns, multiplicity ambiguity, smoke test) run on the record: each reply becomes a note,
  each `[BEGIN]` push is preceded by a `--phase` note instead of a timing stamp, and history is
  read from the progress log that `ailsa run render` generates. The ranking directive asks for the
  ranking id and a declaration draft instead of a report file; the run is done once the result is
  declared. Both gates run after `[RANKING-COMPLETE]` and before the declaration, read the
  `Multiplicity coverage:` notes, and turn a name flag into a `--caveat`. Elapsed time comes from
  the `Run created` row of the generated log; the diagnostic specialist gets the work folder and
  the log path and writes its report to `{work_dir}/DIAGNOSTIC-REPORT.md`; an escalation is
  declared `handed_to_human` and a smoke test closes the record.
- The specialists' procedures (inventory validation, validation checks, LSD search and command
  reference, constraint inventory, both diagnosis references, the diagnostic report) name paths
  under the work folder only: `{work_dir}/iteration_NN/compound.lsd` in every shell snippet,
  per-family runs in `{work_dir}/iteration_NN_<family>/` with
  `ailsa lsd run compound.lsd --purpose family`, `{work_dir}/union_solutions.smi`, and the
  diagnostic report in `{work_dir}/DIAGNOSTIC-REPORT.md`. History, symmetry notes and the PROP and
  aromatic-cosy documentation are read from the notes of the generated progress log; the setup
  note now carries the `Aromatic expectation:` field the aromatic ring check reads.
- Both maintained skills write the record with the same commands: the frontier skill names every
  record command the lean skill names (`ailsa run init`, `ailsa run note`, `ailsa run finalize`)
  and, for its exit paths, `ailsa run close` and `ailsa run render`. The lean skill's contract
  test no longer needs an exception for them, and a whole-skill test keeps the dataset's analysis
  folder, the dataset manifest, the timing log and the web view out of every frontier file.
- The notes carry every labelled field that the old progress log copied from each message, with
  the same names: setup (`Statistical detection`, `Grouping`, `HHB`, `Conflicts with NMR
  evidence`, `Key observations`), iteration (`Constraint inventory delta`, `Why`, `Constraint
  effectiveness`), validation (the per-check results, `Concerns`, and `CRITICAL issues` and
  `Action required` when blocked), ranking (`Solutions`, `Strained rings`, `Chemical
  plausibility`, `Quality`) and the diagnosis in the intervention note. The devil's advocate's
  checks (a documented aromatic-cosy call, an announced PROP constraint, evidence for a
  heteroatom constraint, the ELIM history) and the diagnostic specialist read these fields; a
  second reader of the skill diff found that the first note formats had dropped them.
- Measurement: recording only. Two runs on the public example dataset with a Sonnet-class model,
  both started by the launcher, each left a valid record (hash chain clean, manifest and
  artefacts verified), a declared result (a proposal, candidate 1) and an unchanged dataset: one
  headless run, in which the specialists worked one after another, and one interactive team run,
  in which four named teammates messaged each other directly (spawned without the team-creation
  tools, which Claude Code 2.1.332 did not offer). The team run showed one recording defect in the
  package, fixed there (teammates' model self-reports did not join their agent entries); the
  `ailsa` tools' own events carry no agent id, which a later phase takes up.
- Review fix, control path only (no chemistry rule changed, not measured): the identity check
  works on the candidate that will be declared, which is not always rank 1. The solution analyst
  runs `ailsa identify` on the candidate it recommends (and on rank 1 when that is another
  structure), its `Identity:` line names that candidate's rank, and the coordinator's G-IDENT
  push carries that candidate's SMILES (the devil's advocate's "candidate SMILES"). The rendered
  `final_results.md` names the structure behind each identity verdict.
- Review fix, control path only (not measured): after the coverage gate reopens the run, the
  coordinator no longer re-ranks the union itself. It pushes the solution analyst a
  `[BEGIN] ranking` over every searched family's `compound.lsd`, waits for the new
  `[RANKING-COMPLETE]`, and runs the coverage gate, the identity gate and the declaration on that
  message, never on the ranking from before the reopen.
- Review fix, control path only (not measured): the coordinator closes the record right after a
  successful `ailsa run finalize` (`ailsa run close --reason "result declared"`), then renders. A
  run started with `/ailsa:case` has no launcher to close it; left open, it stayed bound to the
  session, a second `/ailsa:case` on the same data wrote into it, and a tool step during the
  shutdown could mark the declaration stale. The state stays "result declared"; the launcher
  accepts a run its agent has closed.
- Review fix, wording only: after the escalation report the coordinator goes to terminate_team
  (declare `handed_to_human`, close, render) and stops only then; "stop" no longer comes first,
  which in an interactive session left the record undeclared until the user acted.

## 0.1.0

Applies to: ailsa (frontier skill) only.

- Commands renamed to `/ailsa:*` and agents to `ailsa-*`.
- Packaged with the CLI and installed with `ailsa skill install ailsa`.
- Unused supervisor agent removed.
- CLI calls use `ailsa`.
- Restructured to the skill-authoring form: every file under 500 lines, a contents list in every
  file over 100 lines, and details in one-level reference files that a command or agent reads at
  a named step; a reference never sends the reader on to another reference. The LSD facts that
  the LSD engineer, the devil's advocate and the diagnostic specialist share are one reference,
  `references/lsd-reference.md`, instead of separate copies.
- Model check: each agent reports the model it runs on in its first message, and the coordinator
  records the reported models in the progress log. They are no longer compared with an intended
  model, and the spawn calls of the four specialists name no model.
- Rules are plain sentences with their reason where one is known, instead of capital-letter
  emphasis.
- Examples name no compound and no dataset number; usage examples use placeholders.
- Project history, dead references and model IDs removed; one term per role.
- The commands that describe the reference database credit the source of the COCONUT shifts.
- No chemistry rule was added, removed or changed.
- Measurement: a rule inventory maps every rule of the old files to its new place. The old files
  hold 1642 rule units in 15 files: 1029 match their new text closely, 555 are reworded and 58
  have no close match. Every reworded rule was read against its old text by a reviewer that did
  not do the restructuring: 3 had turned an obligation into a plain statement and were restored,
  and all reworded rules now state the same rule. Each of the 58 without a match is accounted for:
  19 found at another place, 8 merged duplicates, 18 removed examples that named a compound or
  dataset, 10 project-history notes, 2 model IDs, 1 dead reference. Of the 406 rules that used
  capital-letter emphasis, 388 now carry their reason and 18 have no known reason. One blind
  acceptance run, on a benchmark dataset that the paper skill had solved at rank 1, completed on
  its first attempt through `/ailsa:case` and placed the true structure at rank 1.
- Rules kept without a known reason: 18. They are marked for measurement before the workflow is
  rewritten (planning phase 109). The list is in the maintainer's private inventory folder
  `~/Dropbox/develop/data/skill-rule-inventory-106/` (files `reasons-*.tsv`, column
  `reason_known=no`). It quotes the old rule text, which names benchmark datasets, so it must
  never be added to this repository.
