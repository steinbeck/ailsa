# Phase 110: Comparison run - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-09
**Phase:** 110-comparison-run
**Areas discussed:** What counts as good, Repeats, Ablation arms, Conditions and consequences

---

## What counts as good

| Option | Description | Selected |
|--------|-------------|----------|
| Not worse | At least the old benchmark's 12 of 25 at rank 1 minus run-to-run noise (≥ 10 of 25); matches the docs/SKILLS.md rule | ✓ |
| Measure only, no bar | Report figures and a loss analysis; owner decides afterwards | |
| Clearly better | ≥ 15 of 25 at rank 1; confounded by the model change | |

**User's choice:** Not worse (recommended).

| Option | Description | Selected |
|--------|-------------|----------|
| Report only | Mechanics reported per run; a run without a result counts as a miss; infrastructure failures re-run once | ✓ |
| Separate hurdle | e.g. ≥ 23 of 25 runs clean without intervention | |

**User's choice:** Report only (recommended).

---

## Repeats

| Option | Description | Selected |
|--------|-------------|----------|
| Two full passes | 50 runs; variation read directly; bar on the mean (≥ 20 of 50); ~75 % quota over two weeks | ✓ |
| One pass + 8 repeated | Fresh noise figure at ~50 % quota; main figure from one pass | |
| One pass | 35–40 % quota; old noise figure (11 of 15, old skill) quoted | |

**User's choice:** Two full passes (recommended).

---

## Ablation arms

| Option | Description | Selected |
|--------|-------------|----------|
| None, later if needed | Full system only; owner decides on a no-team comparison after the result, as its own phase | ✓ |
| No-team only | One pass with sequential helpers (~40 %, third week); visible only above ~3 datasets | |
| Both arms | No-team and no-statistics (~80 %, two more weeks, switch to build) | |

**User's choice:** None, later if needed (recommended).

---

## Conditions and consequences

| Option | Description | Selected |
|--------|-------------|----------|
| 3 hours | Same effective cap as the old benchmark | ✓ |
| 2.5 hours | Runner default; slightly unfavourable to large molecules | |
| 4 hours | As in the Phase 109 second round; more time than the old skill had | |

**User's choice:** 3 hours (recommended).

| Option | Description | Selected |
|--------|-------------|----------|
| 50 % per week | One pass per week; half the quota left for other lanes | ✓ |
| 80 % per week | Both passes in one week; little left for other lanes | |

**User's choice:** 50 % per week (recommended).

| Option | Description | Selected |
|--------|-------------|----------|
| Analysis, repair later | Phase ends with measurement and per-dataset loss analysis; repair phase decided by the owner | ✓ |
| Repair within the phase | Fix and re-run affected datasets; tunes the skill to the sample | |

**User's choice:** Analysis, repair later (recommended).

| Option | Description | Selected |
|--------|-------------|----------|
| Docs + paper lane | Aggregate figures without dataset names in docs/BENCHMARK.md plus a paper-lane note; push at the end with the owner's yes | ✓ |
| Internal first | Figures only in the phase report; owner decides afterwards | |

**User's choice:** Docs + paper lane (recommended).

---

## Claude's Discretion

- Grading rules identical to the final benchmark; old results from the final regrade (checked: 12 rank 1, 13 top 10, identical to the draw-time table).
- Parity check, bundle fast-forward and one smoke run outside the sample before pass 1.
- Team route, sequential runs, pass 2 after pass 1, recorded shuffle seed.
- Report structure; watchdog panes closed after each pass.
- Small Phase 109 leftovers not touched before the measurement.

## Deferred Ideas

- No-team (and possibly no-statistics) ablation as its own phase if the paper needs it.
- Repair phase if the bar is missed.
- Phase 109 leftovers after the measurement.
