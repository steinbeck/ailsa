# The AILSA run record

Every CASE run leaves a record: what the agent was given, what each tool did, which rankings
existed and which result the agent declared. The record lives in the `ailsa` package, so every
skill and every harness can use it. Both maintained skills write it, the lean skill `ailsa-lite`
and the frontier skill `ailsa` ([SKILLS.md](SKILLS.md)).

## Contents

- [Idea](#idea)
- [Run folder](#run-folder)
- [Workspace and configuration](#workspace-and-configuration)
- [Environment variables](#environment-variables)
- [Starting a run](#starting-a-run)
- [Team runs](#team-runs)
- [Gates](#gates)
- [Time budget](#time-budget)
- [Mechanics report](#mechanics-report)
- [Agent ids on tool events](#agent-ids-on-tool-events)
- [Commands](#commands)
- [Hooks for open sessions](#hooks-for-open-sessions)
- [Remote solves](#remote-solves)
- [Outcomes](#outcomes)
- [Blind mode](#blind-mode)
- [What the hash chain proves](#what-the-hash-chain-proves)
- [Transcripts](#transcripts)
- [Batch commands not yet required](#batch-commands-not-yet-required)
- [Limits](#limits)

## Idea

Agents decide, tools write. The tools (`ailsa lsd run`, `ailsa lsd rank`, the peak pickers) append
their own events to the record; the agent never edits it. The result of a run is declared by the
agent with `ailsa run finalize`, never inferred from files. Reports such as `final_results.md`
and the progress log are renderings of the record, regenerated on demand with `ailsa run render`.

## Run folder

One folder per run inside the workspace:

| Part | Content |
|---|---|
| record files | the event log (hash chained), the manifest of registered files, the run summary |
| `agent/` | the agents' working corner (the `WORK:` folder): the lean skill's `setup.md` and `iterations.md`, the LSD files in `iteration_NN/`, the frontier diagnostic specialist's report. Not verified by the record unless a tool registers them |
| `iterations/` | solver inputs and outputs written by `ailsa lsd run` |
| `rankings/` | every ranking `ailsa lsd rank` made, with an id |
| `peaks/` | picked peak lists |
| `spectra/` | inventory and view products of the spectra, for display |
| `transcript/` | copies of the harness transcripts (see below) |
| `renderings/` | generated reports |

The spectra are never modified and never copied into the record except as view products.

## Workspace and configuration

The workspace is resolved in this order:

1. `AILSA_WORKSPACE`
2. `workspace` in `~/.config/ailsa/config.json` (`AILSA_CONFIG` overrides the path of that file)
3. `~/ailsa-runs`

Do not put the workspace in a synchronised folder such as Dropbox: the record is append-only and
file locks do not survive synchronisation. The user config can also hold per-host settings for
remote solves (below).

## Environment variables

| Variable | Meaning |
|---|---|
| `AILSA_WORKSPACE` | workspace folder |
| `AILSA_CONFIG` | path of the user config file |
| `AILSA_RUN_DIR` | the run a command belongs to; set by the launcher and by `run init` in hooks |
| `AILSA_REQUIRE_RUN` | tools refuse to run outside a run when set to `1` |
| `AILSA_HARNESS` | name of the harness that drives the agent |
| `AILSA_AGENT_ROLE` | default sender of notes |
| `AILSA_NO_TRANSCRIPT` | do not copy harness transcripts |
| `AILSA_HOOKS_VIA_SETTINGS` | set by the launcher; hooks started from skill frontmatter then do nothing, so no event is recorded twice |
| `LUCY_DATABASE` | path of the reference database |

## Starting a run

Two ways, one record:

- **Launcher.** `ailsa run start DATASET --model M` creates the run, starts the harness with the
  skill, sets the variables and finalises the run when the harness ends. Use it for headless runs
  and benchmarks.
- **From the skill.** In an open session the skill's first step is `ailsa run init DATASET`. It
  prints `RUN:` and `WORK:`; the agent works in the WORK folder. Calling it again while a run is
  active prints the same folder.

Tools find their run through `AILSA_RUN_DIR`, or else through the run bound to the current work
folder. With `AILSA_REQUIRE_RUN=1` a tool that finds none stops.

Launcher options for the skill and for long runs:

| Option | Meaning |
|---|---|
| `--skill ailsa-lite\|ailsa` | which skill to run; default `ailsa-lite`. The lean skill is copied into the run's work folder. The frontier skill `ailsa` starts as `/ailsa:case DATASET [FORMULA]` and needs Claude Code and the global install (`ailsa skill install ailsa --target claude`); without either the launcher refuses before it creates a run folder. It sets `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` for the frontier skill. |
| `--resume-attempts N` | headless Claude Code only; default 1. When the harness ends before the run is settled, the launcher resumes the same session (`claude --resume`) with a short nudge to finish and declare, inside the same record. It stops when the run declares a result or is closed, when it is interrupted, when the deadline passes, or after N attempts in total. |
| `--deadline SECONDS` | total time over all attempts. Each attempt gets the smaller of `--time-limit` and the time left; a run stopped by the deadline is closed with the reason "deadline". |
| `--harness-bin PATH` | the harness executable to run, for every attempt (default: the harness name on the child's PATH). A pinned binary may have any name. Each `run.attempt.started` event records the binary that ran (`harness_bin`) and the first line of its `--version` (`harness_version`); a missing or non-executable file is refused before a run folder exists. |
| `--result-file PATH` | also write the launcher's result JSON to PATH. Needed for interactive runs, whose stdout is the terminal UI. |

Whatever happens, the launcher closes the run once at the end (unless the agent already closed
it), copies the transcripts and renders the reports.

## Team runs

The frontier skill runs a coordinator with specialists (NMR chemist, LSD engineer, solution
analyst, devil's advocate, a diagnostic specialist on escalation). Its record follows the same
rule as a lean run, agents decide and tools write, with one declarant:

- **The coordinator creates the record first.** Started by slash command in an open session, its
  first step after the environment checks is
  `ailsa run init DATASET --formula F --skill ailsa --mode team`, before any team, task or spawn. Under the launcher the record already exists and `run init`
  returns the launcher's run. Every specialist gets the absolute `WORK:` folder in its prompt; the
  dataset stays read-only.
- **A note per specialist message.** The coordinator records each validated structured message as
  one `ailsa run note`, with the sending agent as sender, and keeps the fields that its loop
  detection reads. Every hand-over to a specialist starts a phase: a note with `--phase` precedes
  the push, so the record times each phase without separate stamps.
- **Specialists' tool calls record themselves.** Solver rounds, rankings, identity checks and peak
  lists are written by the tools a specialist calls, as in a lean run.
- **The coordinator alone declares.** It runs `ailsa run finalize` once, naming the ranking id the
  solution analyst reported (`--ranking rkNN`), because a team may make more than one ranking: the
  analyst's cross-check ranking comes after the decisive one, so the newest ranking is the wrong
  one. It then closes the record (`ailsa run close --reason "result declared"`): the result stays
  declared, the session is released, so a second `/ailsa:case` in the same session starts a new
  run, and no tool step during the team's shutdown can make the declaration stale. Every other exit
  closes the run with `ailsa run close` alone; all are followed by `ailsa run render`. The launcher
  accepts a run its agent has closed.
- **Messages, spawns and models come from the hooks.** Agent messages, spawns and the models the
  harness saw are recorded by the recording hooks (always under the launcher; in an open session
  after `ailsa run hooks install`). Without them the rendering says "not recorded by this
  harness"; the tool events are recorded either way.
- **Model evidence per agent.** For each agent the record keeps up to three statements of the
  model it ran on: what the harness saw, what the transcript shows and what the agent said itself
  (each specialist reports its model in its first message; the coordinator records it with
  `ailsa run note "model reported" --sender <agent name> --self-reported-model <model>`). The
  statements are joined by the agent's name, with or without the `ailsa-` prefix: a teammate the
  coordinator spawned as `nmr-chemist` and its self-report as `ailsa-nmr-chemist` are one agent.
  The self-report is marked provisional, because it is what the agent said, not what the harness
  saw.

**What the proof runs showed (November 2026).** Two runs of the frontier skill on the public
example dataset, with a Sonnet-class model under Claude Code 2.1.332 and both started by the
launcher, each left a valid record (`ailsa run verify`: chain clean, manifest and artefacts
matching, no unregistered file), a declared result and a byte-identical dataset.

- *Interactive team run* (`--interactive`, agent-teams variable set, in-process teammates). Four
  named teammates formed: they went idle and busy on their own and wrote to each other directly
  (46 agent messages, 9 of them between specialists). For each teammate the hooks recorded its
  spawns, turns, stops and messages and the model the harness and the transcript showed; its own
  model report joined the same entry. The teammates' shell commands landed in the record under
  their agent ids, and the steps of the `ailsa` tools were recorded too (four solver rounds, two
  rankings, one identity check, eight peak lists), but without an agent id (see
  [Limits](#limits)). The team-creation tools named in the coordinator's procedure were not offered
  by that Claude Code version, so the coordinator spawned the teammates directly by name (see
  the Phase 107 spike below).
- *Headless run* (`claude -p`). The session offered no team tools; the coordinator noted this and
  ran the specialists one after another, each reply returning as the result of its call. The
  record has the same parts: spawns, messages, model evidence from three sources per agent, every
  solver round and the declaration.

Neither run was started by typing the slash command in an open session, where the skill's own
`ailsa run init` creates the record; in both, that first step found the launcher's run.

**What the spike showed about teams (Phase 107).** A team forms when the coordinator spawns
named agents in an interactive session with the agent-teams variable set. The team-creation tools
are not offered by Claude Code 2.1.332 and do not appear in the current documentation; the
coordinator's spawns by name are the mechanism. The task tools need
`CLAUDE_CODE_ENABLE_TODO_TOOLS=1` on current models.

*Unattended team runs (Phase 107 spike).* Two routes were tried on three small datasets each, on
Opus, with the strict gate of the mechanics report below (no nudge and no resume allowed, direct
messages between specialists required). The driven interactive session (`tests/case-benchmark/
team_driver.py` with `blind_case_team.sh`, started through the quota watchdog with `--route team`)
passed 3 of 3 runs, with 3 to 6 direct specialist messages per run. The headless variant with the
specialists defined as named helpers (`--route named-helpers`) passed 3 of 3 after one allowed
restart of its series, with 2 to 4 direct messages per run; it is shorter and uses about half the
tokens, but its peer messaging rests on behaviour the documentation does not state. **The decided
route is the interactive session driven through tmux.** The named-helper result stays recorded as
the fallback if the interactive route regresses on a later Claude Code version. Nothing in the
spike was graded.

## Gates

Gates are active only in runs of the frontier skill (`run.created.request.skill` is `ailsa`);
plain CLI use, the lean skill and manual runs behave as before. They cover **process order
only**: which step must have happened before another. Chemical judgements stay with the agents.
A gate refusal names what is missing, is recorded, and is a normal tool result: the agent
completes the missing step and retries.

There are three gates:

- **Solver input.** `ailsa lsd run` is refused unless the devil's advocate approved exactly this
  file content with `ailsa lsd validate FILE --approve` (an edit after the approval invalidates
  it; a CRITICAL check needs `--override-reason`). Every purpose is included (control and
  diagnostic solves too), and the alternate solver entries (`ailsa pylsd run`, `ailsa case
  solve`) are closed, so the solver cannot be started around the gate. The approval stays in
  force for that exact content: a re-run of the unchanged file (a retry with a longer time
  limit, a control or diagnostic run) needs no new approval, while any edit does.
- **Final checks.** `ailsa run finalize` of a proposal is refused until an identity verdict for
  the declared structure is recorded and, after a multiplicity-ambiguous signal, a coverage
  `pass` as well. Both are recorded with `ailsa run gate identity --verdict passed|flagged|
  unavailable --ranking R --candidate N` and `ailsa run gate coverage --verdict pass|fail`.
  `passed` and `flagged` come from the devil's advocate; a flagged review never blocks, it adds
  a caveat to the result. `unavailable` is written by the coordinator and accepted only with
  evidence in the record: its identity request to the devil's advocate and no devil's advocate
  message after it (or two replies without a recorded verdict). Only a devil's advocate message
  to the coordinator counts as a reply, and a `[COPY]` of a review result does not; only
  verdicts for the reviewed structure count. A result finalized that way carries a caveat
  automatically, and the mechanics report counts it as a warning. The final checks count only
  recorded verdicts written by the role allowed to write them (`passed` and `flagged` by the
  devil's advocate, `unavailable` and coverage by the coordinator); a refused attempt never
  counts.
- **Coordinator.** The coordinator is refused for picking peaks, running the solver and ranking;
  the work stays with the specialists.

Every refusal exits with **exit code 3** (exit 1 and 2 keep their usual meaning of a failed
check and an unreadable input). The record holds `gate.result` events (gate, verdict, what was
missing), `validation.result` events and the warning codes `gate_error`, `gate_unattributed`
and `identity_review_unavailable`.

Every `ailsa lsd validate` inside a run leaves a `validation.result`. It carries the caller's
`role` (for example `devils-advocate` or `lsd-engineer`; absent when the caller has no agent
id), and the progress log names it: `Validation by ailsa lsd validate (devils-advocate):
critical (<check ids>)`. A file that cannot be read or is not an LSD file is recorded with
the verdict `unreadable` (exit code 2 unchanged), so no review disappears from the record.

**Solver rounds.** `ailsa lsd run` prints `Solver round itNN started (...)` on stderr when the
solver starts, and `solver.started` records the solver's `pid`. `ailsa lsd wait [--iteration
itNN] [--max-wait S] [--poll S] [--grace S] [--format json]` waits, for a bounded time, until
the running solver rounds have a `solver.finished` event. It reports the state `finished`,
`pending` or `none` and, per round, the elapsed time, the round's own limit, the process state
on this host and, once finished, the outcome and count. Exit 1 means no run, an unknown
iteration or an unreadable record. It only reads: it writes nothing and judges nothing.

**Fail-open.** A defective gate must not stall an unattended run, so an unreadable log or an
unexpected payload counts as "no evidence" for the check and writes one `gate_error` warning
instead of blocking. The caller is identified by `AILSA_AGENT_ID`, which the hook injects
(see below). That makes the gates a process guard, not a security boundary: an agent can
overwrite its own id, and the mechanics report shows such cases after the fact.

## Time budget

`ailsa run budget [--run R] [--format json]` reports the time budget of the run. The limit comes
from the launcher's `run.attempt.started` event of the current attempt (counted from that event),
else from `CASE_RUN_TIME_LIMIT_S` (counted from `run.created`). The command reports the limit, its
source, elapsed and remaining time, the reserve (1260 s), the closing time (720 s), the stage
(`no_limit`, `work`, `reserve`, `closing`, `over`) and `solver_timeout_max_s` (remaining time minus
the closing time, not below 0). It only reads. Without a limit it prints `budget: no limit`.
Outside a run (no active run resolves) it exits 1 with `ailsa: no active run`; a limit in
`CASE_RUN_TIME_LIMIT_S` is not applied then, since elapsed time needs the run's start. For a closed run the time is measured up to `run.finished`. `ailsa run status`
shows the same line.

The basis of the two constants is measured, not guessed. The closing time is the longest observed
time from the end of the last solver round to the closed record in 14 completed team runs (522 s,
median about 140 s), plus about 60 s for the harness to exit after the close, plus about two
minutes of slack. The reserve is the closing time plus one bounded solver wait (540 s; the longest
gap between record events in the second test round was 557 s).

The skill uses the stages like this: the coordinator starts no new iteration in the reserve and
closes out within the closing time; the engineer keeps each solver `--timeout` within
`solver_timeout_max_s`.

## Mechanics report

`ailsa run mechanics --run RUN | --results DIR [--cases-file FILE] [--out DIR] [--gate]
[--flow] [--max-nudges N] [--max-resumes N] [--expect-model M] [--format text|json]` reports how a run executed, read from
its record, its transcripts and the driver's post-run files. It is a pure read: it never writes
into a run folder, and `--out` refuses a folder inside one (the reports go next to the run, for
example in the results folder). The reports contain no structures or names.

What it reports:

- **Team.** Distinct specialist types (not spawn ids: in hub-and-spoke mode every call gets a
  new id), spawn events and named spawns. A team counts as formed only when at least two
  specialist types took part and were spawned as named teammates or messaged each other
  directly; one-at-a-time spawns alone are not a team.
- **Messages.** The sender-to-receiver matrix, with the number of messages between two
  specialists (not through the coordinator).
- **Channels.** The two direct channels of the workflow, counted from the message text tags:
  review requests (LSD engineer to devil's advocate), review replies (back), copies of the
  devil's advocate's results to the coordinator (text starting `[COPY]`), requests to and
  replies from the NMR chemist, devil's advocate results without a copy, and any other
  specialist-to-specialist direction as off-route (a warning, not a failure). Copies are
  counted as information. Each review cycle (one review request to the next) that holds a
  result of the devil's advocate is checked for that result in the record: a validation result
  written by the devil's advocate and, for an approval, the recorded solver-input approval. The
  fields are `review_results` (cycles with a result), `recorded_results` and
  `unrecorded_results`.
- **Gates.** Every gate decision by gate and verdict, refusals by gate, the longest run of
  consecutive refusals per gate, refusals still open at the end, solver starts against
  solver-input passes, whether the final checks passed, unattributed gate calls, gate errors,
  and results declared on an unavailable identity review. A tool call that exits 3 is counted
  as a gate refusal (per agent and in total), not as an unusable tool result.
- **Tool outputs, usable or not.** Judged by a rule table, not by the model; the text of each
  rule is printed in the report:
  a tool call that exits non-zero is unusable; a call that exits 0 but prints nothing where the
  tool always prints is unusable; a solver run that ends in `error`, `timeout`, `blocked` or
  `not_run` is unusable; a solver run with `no_solution` or `limit_reached` is a usable negative
  result and is counted separately. Each call counts once: a solver run is judged together with
  the `ailsa lsd` call of the same agent that ran it, and a solver run without such a call counts
  as its own unit (`solver_only`). Tool results the harness marked as errors in a transcript (any
  tool, `ailsa` or not) are reported separately as harness errors and are not counted as unusable
  tool outputs, since a failing `ailsa` call already counts by its exit code.
- **Runtime** and where the figure comes from.
- **Tokens**, deduplicated by API message id, per agent, with an incomplete flag when a
  transcript is missing.
- **Attempts and resumes** of the launcher.
- **Inputs.** Human messages, driver nudges (they start with the prefix `[ailsa-driver]`) and
  waits for a permission versus idle waits. The launcher's own prompt that resumes a headless
  attempt is counted as a launcher resume, not as a human message.
- **Claude Code version** and the **model of each agent**.
- **Termination reason and time budget.** `termination_reason` is the reason of the valid
  declaration as the agent wrote it (capped like the close reason; none without a valid
  declaration). `time_budget` holds `limit_s`, `source`, `settled_by` (`declaration`, `agent
  close` or none), `settled_s` (seconds from the attempt start to that settle event), `margin_s`
  (limit minus `settled_s`) and `closed_s` (seconds from the attempt start to `run.finished`,
  whoever closed). It is read from the launcher's record only, never from the caller's
  environment, so a run without a launcher attempt shows no limit. Both are reported facts, not
  criteria.

**The gate** (`--gate`, exit 1 on failure) applies the unattended-run criteria of the phase: the
agent itself settled the run; no time limit ended it; no permission waits; no human messages;
nudges within the cap; resumes within the cap; direct messages between specialists; `ailsa run
verify` clean; a clean exit (after `/exit` too, the launcher must have ended with code 0); no
leftover processes; the report is complete (no report section failed and the hook lost no
event, since a lost permission request would otherwise read as no wait); the hooks recorded the
session; models as requested (`--expect-model`, an exact model id, only a bracket suffix such
as `[1m]` is accepted, so `claude-opus-5` does not accept `claude-opus-5-5`; every agent,
including each spawn of a specialist, must have reported a model). A report section that failed
counts as missing evidence, never as zero. The
defaults are `--max-nudges 0 --max-resumes 0`, the strict reading: a run that needed a driver
nudge or an automatic resume does not pass, although the driver and the runner may still nudge or
resume to rescue it. For a headless run whose agent sealed the record itself, the launcher cannot
append its attempt-ended event; the runner then writes the launcher's reason and exit code into
`postcheck.json` and the gate uses them only when no attempt-ended event exists (a non-zero exit,
a resume or an unsettled run still fail).

**The flow criteria** (`--gate --flow`; `--flow` alone is refused) add the phase criteria for the
reworked workflow: `review_loop_both_directions` (at least one review request and one reply),
`da_results_copied` (at least one review cycle with a devil's advocate result and none
without its record; the `[COPY]` message is welcome but no acceptance condition, because the
coordinator reads the recorded result),
`gate_decisions_recorded` (every solver start has a solver-input pass and, for a declared
proposal, the final checks passed), `no_gate_stall` (no gate refused more than three times in a
row and no refusal of the solver-input or final-checks gate is still open at the end) and
`no_gate_errors`. Each is missing evidence, and fails, when the section it reads failed.
`--gate` alone keeps exactly the criteria listed above, so later measurements stay comparable
with the first team-route spike.

An inconclusive declaration counts as settled like any other declaration: the gate requires no
final-checks pass for it (that gate binds a candidate's identity, and an inconclusive declaration
names none) and no particular close reason. The report shows the termination reason and the
time-budget position at settle, so a close forced by the budget can be told from others; the
criteria themselves are unchanged.

Over a results tree the gate also fails when a run is missing: a case folder that holds
`driver.json`, `postcheck.json` or `meta.json` but no run folder (its launcher was refused or
never started), every case named in `--cases-file` (one folder name per line) that has no run
folder, and a tree without any run at all (a wrong `--results` path). Such a case is listed in
the report with the error `no run folder`.

The driver and the headless runner call the report after each run; `mechanics.json` and
`mechanics.md` land beside the run in the results folder, never inside it.

## Agent ids on tool events

In a run started with permission prompts off, a synchronous PreToolUse hook (matcher Bash) puts
the line `export AILSA_AGENT_ID=<agent id>` before the agent's command (`main` for the
coordinator). The `ailsa` tools stamp that id on every event they write, so solver rounds,
rankings, identity checks and peak lists carry the agent that ran them. The shell record strips
the hook's own line again (exactly the line the hook wrote for that call, nothing else), so the
recorded command is the one the agent typed. The hook prepends its line even when the agent's
command already sets `AILSA_AGENT_ID` itself; such a self-set id stays visible in the shell
record, and the mechanics report counts these commands and labels the attribution
`self_asserted`, because a recorded id may then be one the agent chose. The hook never decides a
permission: a call that would prompt still prompts, and in sessions with permission prompts, or
outside a run, it does nothing. There a tool event's agent is only inferred from the
neighbouring shell event, and the mechanics report counts recorded, inferred and unattributed
steps separately. The hook settings now hold 14 events.

What the runs showed: in the team smoke run all 27 tool events carried a recorded agent id (none
inferred, none unattributed), so the rewrite is honoured for in-process teammates too.

## Commands

```bash
ailsa run init DATASET --skill ailsa-lite        # create the run, print RUN: and WORK:
ailsa run note "13C list done, 11 carbons" --phase atoms
ailsa run status                                 # state of the run
ailsa run verify                                 # check the chain and the manifest
ailsa run render                                 # regenerate final_results.md and the progress log
ailsa run index --rebuild                        # rescan the workspace
ailsa run finalize --outcome proposal --ranking latest --candidate 1 --confidence medium
ailsa run finalize --outcome proposal --ranking rk02 --candidate 1 --confidence medium  # a named ranking (team runs)
ailsa run close --reason "abandoned"             # close without a declared result
ailsa run close --reason "result declared"       # after finalize; refused (exit 1, run stays open) without a declaration
ailsa run budget                                 # time budget: limit, elapsed, remaining, stage
ailsa run gate identity --verdict passed --ranking latest --candidate 1   # identity review (G-IDENT)
ailsa run gate coverage --verdict pass           # multiplicity coverage verdict
ailsa lsd validate FILE --approve                # the devil's advocate approves this file content
ailsa run start DATASET --model M                # launcher, lean skill
ailsa run start DATASET --model M --skill ailsa --formula F --resume-attempts 4 --deadline 9000
ailsa run hooks show                             # what `hooks install` would write
```

In a frontier-skill run `finalize` also needs the final-checks verdicts (see Gates). It refuses a ranking the agent wrote by hand and a ranking older than the last solver run.
`--withdraw --reason TEXT` withdraws a declaration; a later `finalize` replaces it.

## Hooks for open sessions

In a Claude Code session the transcript, the agent turns and the model in use are recorded by
hooks. `ailsa run hooks install` adds them to `~/.claude/settings.json`; `hooks uninstall` removes
them. The hooks do nothing outside a run. Claude Code applies hooks of a project only after its
folder is trusted, so open the work folder once in a trusted session. Skill frontmatter hooks are
not used: in tests only some events fired there.

A harness without hooks still gets the tool events, because the tools write them. Its transcript
and models are marked "not recorded by this harness".

## Remote solves

`ailsa lsd run FILE --host ALIAS` runs LSD on another machine over SSH and copies the result back.
The alias is an SSH alias. Per-host settings go in the user config:
`hosts.<alias>.lsd`, `hosts.<alias>.outlsd` and `hosts.<alias>.scratch` (paths of the programs and
of a scratch folder on that host).

## Outcomes

Solver outcomes: `not_run`, `blocked`, `solutions`, `no_solution`, `limit_reached`, `timeout`,
`error`.

Declared outcomes: `proposal`, `proposal_under_determined`, `inconclusive`, `no_structure_fits`,
`insufficient_data`, `handed_to_human`. The first two need a candidate; those and `inconclusive`
need a ranking. How an inconclusive declaration is judged by the gate is described under
[Mechanics report](#mechanics-report).

## Blind mode

`ailsa run init --blind` (or the launcher with `--blind`) refuses to start when earlier runs or
results for the same data are readable from the workspace. `--allow-prior-runs` overrides the
refusal and marks the run as not blind. This protects against accident only: the workspace is
readable by the agent, and an agent that looks for earlier results can find them. In blind mode
`--label`, `--source` and `--licence` are neither used nor stored in the run folder (which the
agent can read): the folder is named after the dataset folder, source and licence are recorded
only as "withheld (blind)", and these options are removed from the recorded command line.

## What the hash chain proves

Each event contains the hash of the one before. Changing, removing or reordering an event breaks
the chain, and `ailsa run verify` reports "record changed or incomplete from here" at the first
break. The chain is tamper-evident, not tamper-proof: someone who rewrites the whole record and
recomputes every hash cannot be detected from the record alone. The same message appears for an
incomplete record, for example after a crash; the record does not say which of the two it was.

`ailsa run verify` also compares the stored `manifest.json` with a fresh fold of the event log by
the installed package. After a package update that changes the fold, an older record shows
`manifest_matches: false` until `ailsa run render` or `ailsa run status` rewrites the derived
manifest from the untouched event log; the hash chain (`clean`) is what proves integrity.

## Transcripts

Harness transcripts are copied into the run folder and stay there. They leave the machine only on
an explicit request. `AILSA_NO_TRANSCRIPT=1` or `--no-transcript` turns the copy off.

## Batch commands not yet required

`ailsa peaks decide` and `ailsa model import` exist for decisions made in bulk. The skills do not
require them yet: their burden on a small model is measured first.

## Limits

- Windows is not supported; the record relies on POSIX file locks. Use WSL2.
- **Tool steps without an agent id.** In sessions with permission prompts and in harnesses
  without hooks, the events the `ailsa` tools write carry no agent id (see
  [Agent ids on tool events](#agent-ids-on-tool-events)); which specialist ran a step can then be
  read only from the hook's shell event recorded next to it. The steps themselves are recorded
  either way.
- **Team tools depend on the Claude Code version.** Claude Code 2.1.332 does not offer the
  team-creation tools even with the agent-teams variable set; the coordinator spawns named
  teammates directly, no team folder is created, and the shutdown goes by message. The record is
  complete either way. The unattended route is decided (see the Phase 107 spike above).
- **Teammates in a run typed as a slash command are not yet measured.** Under the launcher the
  run is named in the environment (`AILSA_RUN_DIR`), and the teammates' tool steps reached the
  record. In an open session the tools rely on the session pointer or on the run marker above
  their working folder; whether every teammate's tool steps reach the record there has not been
  observed. A tool that finds no run stays silent unless a run was expected (for example
  `AILSA_REQUIRE_RUN=1`), so a missed step need not show up as a warning.
- **Harnesses without a session id bind the run to a folder.** OpenCode passes no session id and
  starts every shell command afresh in the project folder. Under OpenCode (`OPENCODE=1`), or with
  `AILSA_BIND_FOLDER=1`, `ailsa run init` binds the run to the folder it was called from; the
  pointer is kept in the workspace (`.sessions/folder-…`), not in that folder. Tools called from
  the folder or below it find the run after the session pointer, and a repeated `run init` on
  the same data returns the same run (another dataset or a finished run gets a new one). Inside
  an active run `ailsa run index` lists only that run.
