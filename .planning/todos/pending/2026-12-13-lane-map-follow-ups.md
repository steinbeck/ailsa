---
created: 2026-12-13
title: Follow-ups from the three-lane map (faulon-ng, AILSA, shiftprediction) — after Phase 110, each needs the owner's yes
area: cross-lane
files:
  - scripts/faulon-bridge/lsd2sml.py
  - src/ailsa/prediction/hose.py
  - src/ailsa/ranking/
---

The faulon-ng lane compiled a map of the three related lanes on the owner's request (2026-12-13; kept
privately in the faulon-ng repo). Points that concern AILSA, none to be done during Phase 110:

1. **Structures LSD never produces.** For some large molecules the true structure is outside LSD's
   solution set (a generation, not a ranking, problem). faulon-ng offers to run such cases privately on
   Draco through lsd2sml (tried on 2026-12-10 with one more case: 6 of 10 at rank 1, 31 min each). We
   would hand over case numbers only, never answers. Owner decision.
2. **lsd2sml:** combine the SENECA fixes (todo `2026-12-10-lsd2sml-seneca-spectrum-types.md`) with the
   two rules from faulon-ng's private preprocessing: drop grouped correlation lines, give every H-bearing
   carbon a unique synthetic 1H key.
3. **Common COCONUT source.** AILSA DB v6 already stores shiftpred 1.2.0 accurate-tier shifts with sigma,
   status and support per shift (plus the Zenodo shift dataset v2.0); the shiftprediction lane was told on
   2026-12-13. If the owner agrees, this becomes the common source and faulon-ng rebuilds its table from it.
4. **Heteroatom bond frequencies.** faulon-ng offers a table of heteroatom bond frequencies per composition
   (from COCONUT structures, CC0) as data for the plausibility judgement in ranking. As data for the agents,
   not as a hard-coded check (owner rule 2026-11-23: tools report, agents judge).
5. **HOSE codes.** Nothing now; at the next rebuild of the HOSE statistics check whether to adopt
   faulon-ng's canonical HOSE code. Owner decision.
