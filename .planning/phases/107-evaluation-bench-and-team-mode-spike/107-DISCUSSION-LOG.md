# Phase 107: Evaluation bench and team-mode spike - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-11-28
**Phase:** 107-evaluation-bench-and-team-mode-spike
**Areas discussed:** Comparison baseline, Team spike (selected by the owner from: Comparison baseline, Sample, Team spike, Mechanics report)
**Todos folded:** team-run recording gap (from 106.2); not folded: status DB path (→ 108), 2D picker crash (→ 108)

---

## Comparison baseline

| Option | Description | Selected |
|--------|-------------|----------|
| Re-run the old skill (recommended) | Old skill with today's model on the sample, old results kept alongside; separates skill from model; about half a weekly quota | ✓ (then overridden, see notes) |
| Existing results only | Free; differences cannot be attributed to the skill because the model changed too | |

| Option | Description | Selected |
|--------|-------------|----------|
| Faithful (recommended) | Old skill and package version, old database state, today's model | |
| Old skill, today's tools | Simpler; tool repairs leak into the baseline | |

**Owner's free text:** "Eigentlich wollen wir nur, dass Ailsa erfolgreich ist. Wenn der neue Skill mit neuen Programmversionen und der neuen GUI gut abschneidet, dann brauchen wir keinen Vergleich mit einer alten Version."

| Option | Description | Selected |
|--------|-------------|----------|
| In the comparison phase (recommended) | Baseline and new skill run under identical versions | |
| Now in this phase | Baseline earlier; might run under another Claude Code version than the new skill | |

**Owner's free text:** "Siehe vorherigen Antwort. Der neue skill muss gut sein. Wir brauchen keinen Vergleich mit einer neuen alten version."

**Reflected back and confirmed ("ja, passt so"):** no re-run of the old skill; the ~25 blind datasets stay as the measuring instrument for the new skill; existing old results recorded per dataset only as orientation, not an acceptance criterion; "good" is defined in Phase 110, whose roadmap wording gets reworded there.

---

## Team spike

| Option | Description | Selected |
|--------|-------------|----------|
| Both, headless only briefly (recommended) | One or two targeted headless runs with named helpers; main effort on the interactive tmux session | ✓ |
| Interactive session only | Saves half a day; the simpler headless route stays untested | |

| Option | Description | Selected |
|--------|-------------|----------|
| Test a newer version too (recommended) | Current release alongside 2.1.332; switch only for team functions or stability; pin and document the choice | ✓ |
| Stay on 2.1.332 | No new unknown; team functions stay absent | |

| Option | Description | Selected |
|--------|-------------|----------|
| Strict: 3 of 3 (recommended) | Every run finishes unattended, declared or cleanly closed, no stall, direct specialist messages in each | ✓ |
| Lenient: 2 of 3 | One failure allowed if understood and fixable | |

| Option | Description | Selected |
|--------|-------------|----------|
| Stop and decide with data (recommended) | Phase ends with spike data and a prepared owner decision | ✓ |
| Fall back to single-agent mode | Evaluation runs hub-and-spoke; team stays unmeasured | |

---

## Claude's Discretion

- Sample selection: random with fixed seed, stratified by heavy-atom count from the formula, blind only, solved/unsolved about half and half, large molecules adequately represented, stored privately. (Proposed to the owner before writing; owner chose "Aufschreiben".)
- Mechanics report: automatic from the run record, no model judging; per run plus a sample table.
- Parity check: contents and failure behaviour.
- Spike datasets and quota budget.

## Deferred Ideas

- Rewording Phase 110 (no old-vs-new comparison; define "good") — in Phase 110's discussion.
