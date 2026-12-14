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
6. **Support wording (from the shiftprediction lane, 2026-12-13).** `support` is not a HOSE radius but the
   largest radius (0–6) of shiftpred's Weisfeiler-Lehman environment keys seen at least twice in training;
   −1 = not even the atom with its direct features was seen. Status follows from it: ok at support ≥ 3,
   low support at 0–2, unknown environment at −1. The keys see no ring closures. Fix the text
   `SUPPORT_SEMANTICS` in `scripts/build_shift_sdf.py` (written to schema_meta `shiftpred_support_semantics`
   and the shift SDF) to "accurate tier: largest environment radius (WL keys, 0–6) with at least 2 training
   environments" with the next DB / Zenodo version (reference: shiftpred `src/shiftpred/support.py`,
   `models/accurate/support.spft`).
8. **13C consolidation proposal (faulon-ng, 2026-12-14, v2 after our fact check; private, faulon-ng
   commit e2353ad).** shiftprediction would own a precise and a fast variant built from one central
   COCONUT run (possibly our DB v6 run). For AILSA, as its own phase after Phase 111: ranking precise
   (as now); detection statistics from a per-atom table of the central run (shift, sigma, status,
   hybridisation, neighbour elements, ring) instead of our HOSE statistics; our HOSE predictor
   (`predictor.py`, `--backend hose`) dropped; re-measure detection (log loss) and the benchmark.
   bond_pair_stats and faulon-ng's heteroatom table are a recorded duplication (owner of the table open).
   Owner, 2026-12-14: agrees with AILSA's objections (switch only as its own phase after 111; the
   per-atom table must carry full atom counts, not a truncated fast table). The consolidation itself is
   still to be decided.
   **Owner, same day: no new agent benchmark for a change like this.** "Re-measure" means offline only,
   without agents or quota: (a) detection log loss of old vs new table over compounds with known
   structure (as in Phase 108.2); (b) run `ailsa detect` with old and new table on the recorded peak lists
   of the benchmark runs and compare the constraints the agents would get. Only if they change materially,
   a small agent sample, never a full benchmark.
7. **Training-data attribution.** The Zenodo shift dataset description already names nmrshiftdb2 and
   NMRexp (Zenodo 17296666, CC BY 4.0) and asks reusers to attribute them. Check that the figshare
   reference-DB description carries the same sentence (wording in shiftpred `LICENSES.md` and
   `docs/MODEL_CARD.md`); add it with the next figshare version if missing.
