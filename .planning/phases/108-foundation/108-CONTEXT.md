# Phase 108: Foundation - Context

**Gathered:** 2026-11-29 (short form: the owner judged the phase to need no long discussion; the
two decisions the requirements reserve for the owner were asked directly)
**Status:** Ready for planning

<domain>
## Phase Boundary

Every tool the frontier skill relies on works on every host it runs on (maintainer Mac `vitus`
and the compute host Sheldon), and failures are loud (FOUND-01..06):

1. the compute host has the full current reference DB, and the detection commands
   (`detect hybridisation` / `neighbours` / `hhb`) return data; it is known whether the public
   figshare file is the outdated schema (FOUND-01);
2. `detect hhb` reports "no data" when its table is missing instead of `has_data: true` with
   empty lists (FOUND-02);
3. the fragment DB is installed on the compute host and used (FOUND-03, decided below);
4. the prerequisite check (`/ailsa:status` and the coordinator's first step) verifies every
   capability the skill relies on and stops with a clear message if one is missing (FOUND-04);
5. the devil's-advocate structural checks run as a CLI command instead of shell snippets in the
   prompt (FOUND-05);
6. sanitisation runs as a script whose final check fails loudly if a known compound name remains
   anywhere in the dataset, directory names included (FOUND-06).

Not in this phase: reworking the workflow on the route chosen in Phase 107 (Phase 109, which also
takes the deferred team-driver robustness todo), the measurement on the evaluation sample
(Phase 110). FLOW-02 (Phase 109) aligns the skill's use of detection and fragment search with
what this phase delivers.

</domain>

<decisions>
## Implementation Decisions

### Fragment search (owner, 2026-11-29) — FOUND-03
- **D-01:** Install the fragment DB on the compute host and keep fragment search in the
  workflow; whether it helps is measured in Phase 110 (most plausibly for large molecules, where
  structure generation is the known limit).
- **D-02:** Before it is used in blind runs, verify that a fragment can never amount to the whole
  molecule (otherwise fragment search is a hidden database lookup and a blind run is invalid).
  The check must be mechanical (e.g. fragment heavy-atom count strictly below the query's, or a
  hard cap) and must fail loudly; how exactly is for research/planning.

### Public database file (owner, 2026-11-29) — FOUND-01
- **D-03:** Determine whether the public figshare file (DOI 10.6084/m9.figshare.31073554) is
  the outdated schema. If it is, publish the current DB as a **new version** of the same figshare
  item (DOI stays). No figshare token is stored: Claude prepares the file (compressed) and the
  record text (with the source credit, see CLAUDE.md § Database Reference); the owner uploads in
  the browser or creates a fresh personal token. This upload step is a human action.

### Claude's Discretion
- **Host alignment:** the Phase 107 parity check (`ailsa parity check --remote sheldon`)
  currently fails on 11 fields (record `parity-dbfix.json` in the private spike folder):
  fragment DB absent on Sheldon; LSD 3.4.9 on vitus vs 3.5.3 on Sheldon; click, numpy, pydantic,
  rdkit, scipy patch levels; Python 3.12.15 vs 3.12.12. Direction: vitus follows Sheldon's LSD
  3.5.3 (the benchmark version); libraries pinned to the same versions on both hosts. Phase goal
  includes a parity run with **no waivers** at the end, or every remaining difference named with
  a reason.
- **Detection data:** the statistical-detection table (`bond_pair_stats`) has 0 rows on BOTH
  hosts' current DB (schema 7), so "detection returns data" needs a (re)build, not just a copy —
  research how it was built, where it runs (Sheldon, never the Mac: one-minute rule) and how the
  result reaches both hosts and, per D-03, figshare.
- FOUND-02, FOUND-04, FOUND-05, FOUND-06: technical design.

### Folded Todos
- `.planning/todos/pending/2026-11-27-ailsa-status-db-relative-path.md` → FOUND-04
  (`/ailsa:status` must find the DB the same way the CLI does, not by a fixed relative path).
- `.planning/todos/pending/2026-11-24-2d-picker-indexerror-on-empty-spectrum.md` → foundation
  (a tool must report "no peaks" instead of crashing).
- `.planning/todos/pending/2026-06-30-ranking-tests-hardfail-without-hosegen.md` → foundation
  (tests that need an optional dependency skip cleanly instead of hard-failing).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase scope and requirements
- `.planning/ROADMAP.md` § Phase 108 — goal and success criteria
- `.planning/REQUIREMENTS.md` — FOUND-01..06 (and FLOW-02 for the boundary with Phase 109)

### What Phase 107 found
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-07-SUMMARY.md` — parity runs,
  the old reference DB on Sheldon (fixed in `f0865b3`; the checkout's old file was renamed and
  replaced by a link to the current DB on 2026-11-29), "Waivers for Plan 08"
- `.planning/phases/107-evaluation-bench-and-team-mode-spike/107-SPIKE.md` and `107-08-SUMMARY.md`
  — in every gating run fragment search failed once (DB missing) and agents then searched the
  filesystem for it; the prerequisite check (FOUND-04) must prevent that
- `docs/BENCHMARK.md` § parity check; `src/ailsa/record/parity.py` (`ailsa parity`)

### Tooling
- `src/ailsa/database/finder.py` — DB lookup order (`LUCY_DATABASE` → `data/reference/`)
- `src/ailsa/skills/ailsa/commands/status.md`, `commands/case.md`, `agents/ailsa-devils-advocate.md`
  — hash-guarded skill files (regenerate `tests/skill_files.sha256` in the same commit as a text
  change)
- CLAUDE.md § Database Reference (source credit) and § HOSE codes (no explicit hydrogens)

</canonical_refs>

<code_context>
## Existing Code Insights

- Sheldon: current DB `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` (schema 7); the
  checkout's `data/reference/ailsa-derep.db` links to it; the old schema-3 file is kept as
  `data/reference/lucy-ng-derep-schema3-2026-07.db`. Watchdog runs export `LUCY_DATABASE`.
- vitus: `data/reference/lucy-ng-derep.db` (schema 7) and the fragment DB under its legacy name
  `data/reference/lucy-ng-fragments.db` (605 MB).
- Compute only on Sheldon/Draco/Ara; code reaches Sheldon by git bundle + fast-forward; the repo
  is PUBLIC (no compound identities in tracked files).

</code_context>

<deferred>
## Deferred Ideas

- Team-driver robustness (`2026-11-29-team-driver-robustness.md`) — Phase 109.
- `2026-06-25-…-regiochemistry-enumeration-gap.md` — unrelated to this phase.

</deferred>

---

*Phase: 108-foundation*
*Context gathered: 2026-11-29*
