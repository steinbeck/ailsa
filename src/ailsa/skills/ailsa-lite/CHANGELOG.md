# ailsa-lite changelog

Each entry says which skill it applies to (see docs/SKILLS.md) and, for a change of behaviour,
which measurement supports it.

## 0.3.5

Applies to: ailsa-lite.

- Neutral wording and the heteroatom check instead of "natural-product likelihood". Basis:
  see the ailsa changelog, 0.3.6.

## 0.3.4

Applies to: ailsa-lite.

- ELIM never drops a COSY line (LSD stores it as a fixed bond), so the LSD-input reference no
  longer says that ELIM may drop a COSY correlation or that the `3 3` range protects equivalence
  pairs from it. Basis: see the ailsa changelog, 0.3.5.

## 0.3.3

Applies to: ailsa-lite.

- The rule against HMBC bond ranges gives its second reason: without an ELIM exception LSD
  counts a range above 3 bonds only up to 3 bonds, so the 4J it is meant to allow is refused.
  The correlation check in `checks-and-diagnosis.md` now also flags a range on a grouped line
  (`HMBC (1 2) 4 2 4`). Basis: minimal LSD 3.5.3 examples (see the ailsa changelog, 0.3.3); 4 of
  524 LSD files of the MiMo benchmark (2026-12-17) still had a range without ELIM.

## 0.3.2

Applies to: ailsa-lite.

- The ranking reference states that the order comes from shiftpred's posterior and explains
  posterior, sigma and status. Thresholds unchanged.

## 0.3.1

Applies to: ailsa-lite.

- Fragment search requires `--formula` and returns only fragments smaller than the molecule.
- Measurement: tooling only, no chemistry rule changed.

## 0.3.0

Applies to: ailsa-lite; the frontier skill follows when it is wired to the run record.

- The record is created by `ailsa run init` as the first step; the work folder lies outside the
  dataset and paths in the skill are relative to it.
- Step summaries go in with `ailsa run note`.
- The result is declared with `ailsa run finalize`, which refuses hand-made or stale rankings;
  `final_results.md` and the progress log are generated, no longer written by hand.
- Multiplicity variants run with `--purpose family`.
- No frontmatter hooks: skill-frontmatter hooks fired only for PostToolUse and Stop in the
  spike, so open sessions use `ailsa run hooks install`.
- Measurement: recording changes no chemistry rule; the acceptance run (one lean run with a small
  Claude model on the public example dataset) checks that a small model completes init, notes and
  finalize.

## 0.2.1

Applies to: both skills (frontier: LSD engineer, devil's advocate, diagnostic, solution analyst,
advisory templates; the lean skill already had most of these from 0.2.0).

- LSD facts corrected, each tested against LSD 3.4.9 on a small known molecule: one FEXP line
  per file (a second aborts with error 402; a fragment goodlist joins the ring filters as
  `FEXP "F3 AND NOT F1 AND NOT F2"`); one HSQC line per atom, also for a CH2 with two proton
  shifts (error 234); pyrrole N-H is `N 3 1` (`N 2 1` gives an odd sp2 count, error 390); PROP
  counts are exact (`+` at least, `-` at most, 0 all); `lsd analyze` reports 4J as
  `j_coupling` 4 = `path_length` 3; `DEFF NOT` and SYME abort LSD (errors 150, 102) and
  `lsd run` does not translate them; list names are `L1`-`L20` (error 114); grouped HMBC only on
  the carbon side (error 116 otherwise); the order of HSQC and HMBC lines is a convention, not an
  error.
- Lean skill: a heteroatom on one of several candidate carbons is written `PROP X 1 L1` on the
  heteroatom; `PROP L1 1 L2` forced an O onto every candidate.

## 0.2.0

Applies to: ailsa-lite only (content derived from the frontier skill).

- Same tools and rules as the frontier skill, condensed for one agent: the model builds the atom
  list, writes and checks every LSD file, diagnoses failures and ranks the candidates itself.
  Core instruction plus four reference files read on demand (NMR analysis, LSD input, checks and
  diagnosis, ranking). The `ailsa case` commands are no longer used.
- Atom-by-atom ranking (`ailsa lsd rank --assigned`), `DUPL 1` in every LSD file, and the
  measured shift first in each carbon's MULT comment. Applies to both skills (frontier: solution
  analyst, LSD engineer, devil's advocate, coordinator). Measured: on a blind dataset the
  nearest-line ranking had the right structure at rank 3, the atom-by-atom ranking at rank 1.
- Reason: with 0.1, a 27 B open-weight model found 2 of 40 blind benchmark structures, the same 2 the commands
  found without a model; the scripts set the limit and the evaluation measured them, not the model.

## 0.1.0

Applies to: ailsa-lite only.

- First version. One agent, six steps (`ailsa case scan`, `setup`, `check`/`edit`, `solve`,
  `rank`, `report`); the commands keep all state in `analysis/problem.json` and write the LSD
  input themselves.
- Measured so far only on the development datasets, driving the commands without a model.
  Not yet measured with a small model.
