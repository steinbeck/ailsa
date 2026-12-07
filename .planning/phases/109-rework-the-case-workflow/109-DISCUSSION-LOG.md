# Phase 109: Rework the CASE workflow - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-07
**Phase:** 109-rework-the-case-workflow
**Areas discussed:** Who talks to whom, Hard or soft gates, Sorting out old rules, Test runs during the phase
(The questions were asked in German; options are translated here.)

---

## Folded todos

| Option | Description | Selected |
|--------|-------------|----------|
| Team driver robustness | Six known weaknesses of the program that drives unattended team runs; Phase 110 runs ~25 datasets with it | ✓ |
| Atom-index error | Fragment search and DB-path statistics rebuild off by one atom for COCONUT compounds | ✓ |
| Ranking outliers | Few runs where shiftpred drops the answer from rank 1; show margin rank 1/2, decide tier | ✓ |
| Three measurement notes | Small DB-switch findings needing no action; carry and close | ✓ |

**User's choice:** all four.

---

## Who talks to whom

| Option | Description | Selected |
|--------|-------------|----------|
| Two fixed channels | LSD engineer ↔ DA review loop until approval; LSD engineer and DA may ask the NMR chemist directly; rest via coordinator | ✓ |
| Anyone may ask anyone | Additional channels (analyst → NMR chemist, DA challenges ranking); harder to trace | |
| Everything via coordinator | As in the old benchmark; contradicts the phase goal | |

**User's choice:** Two fixed channels.

| Option | Description | Selected |
|--------|-------------|----------|
| Every result as copy | Approval and objection copied to the coordinator; it steps in on recurring identical objections | ✓ |
| Only the approval | Fewer messages; a loop between the two shows only via timeout | |
| Every objection via coordinator | More control; no longer a direct channel | |

**User's choice:** Every result as copy.

---

## Hard or soft gates

| Option | Description | Selected |
|--------|-------------|----------|
| Hard, no bypass | Command refuses and names what is missing; agent fixes and retries; risk only if the gate itself is defective | ✓ |
| Hard with escape hatch | Agent may bypass with a reason; counted as violation | |
| Soft, record only | Call proceeds, violation recorded | |

**User's choice:** Hard, no bypass. (Process order only; chemical judgement stays with the agents.)

| Option | Description | Selected |
|--------|-------------|----------|
| Solver only after approval | Solver refuses a file the DA has not approved in exactly this version | ✓ |
| Result only after final checks | Finalize refused without identity check (and coverage check if multiplicity ambiguous) | ✓ |
| Coordinator does not compute | Pick/solver/rank refused when called by the coordinator; no observed failure cited | ✓ |

**User's choice:** all three.

---

## Sorting out old rules

| Option | Description | Selected |
|--------|-------------|----------|
| Observed or compelling | Failure seen in our runs, or follows necessarily from chemistry or LSD | ✓ |
| Observed only | Stricter; correct basic rules would need an incident | |
| Plausible is enough | Little shortening | |

**User's choice:** Observed or compelling.

| Option | Description | Selected |
|--------|-------------|----------|
| Remove, keep a list | Removed rules listed with one sentence in a phase document | ✓ |
| Keep, mark "to be measured" | Safer, skill stays long, never measured individually | |
| Owner sees list first | Owner reviews several dozen rules before removal | |

**User's choice:** Remove, keep a list.

| Option | Description | Selected |
|--------|-------------|----------|
| Remove fixed thresholds | Analyst judges from posterior, margin to rank 2, support; 4-ppm trigger goes | ✓ |
| Recalibrate per tier | New fixed values from the measured distributions | |
| Leave as is | Known false triggers stay | |

**User's choice:** Remove fixed thresholds.

| Option | Description | Selected |
|--------|-------------|----------|
| Accurate tier | Slightly better (top 10 155 vs 153, answer MAE 1.4 vs 1.7 ppm); needs PyTorch on vitus and Sheldon | ✓ |
| Accurate with solvent | Slightly more accurate answer shifts; rank 1 unchanged; solvent unknown in a quarter | |
| Fast stays | No install; two known losses stay | |

**User's choice:** Accurate tier.

---

## Test runs during the phase

| Option | Description | Selected |
|--------|-------------|----------|
| Only outside the sample | Spike datasets plus further blind datasets incl. large molecules; sample untouched until Phase 110 | ✓ |
| Also parts of the sample | Faster feedback on the cases that count; biases Phase 110 | |

**User's choice:** Only outside the sample.

| Option | Description | Selected |
|--------|-------------|----------|
| Medium: 6–10 runs | Single runs during work plus a final round of 6–10, watchdog ceiling 50 % | ✓ |
| Lean: only 3 runs | Spike datasets only, ceiling 30 % | |
| Generous: 15–20 runs | Ceiling 70 %; may delay Phase 110 by a week | |

**User's choice:** Medium.

| Option | Description | Selected |
|--------|-------------|----------|
| Mechanics, not hits | All runs finish unattended, channels and gates visible in the record, no gate stalled a run | ✓ |
| Mechanics and no regression | Plus previously solved datasets must come out right again; noisy at this size | |

**User's choice:** Mechanics, not hits.

---

## Claude's Discretion

- Team step rewrite (named spawns, no TeamCreate), headless fallback text, gate implementation
  (CLI refusal and/or hooks, approval record, caller identification), message formats, FLOW-02
  alignment of detection and fragment search, rank-1/rank-2 margin in the ranking report,
  atom-index convention and test, rule inventory method, choice of the private test set.

## Deferred Ideas

- Aligning `ailsa-lite` with the reworked workflow.
- Question to the shiftpred lane on tetrahedral-stereo shift differences vs model error.
- Reviewed, not folded: the azulene regiochemistry todo (structure generation, not workflow).
