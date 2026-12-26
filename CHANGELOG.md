# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and the project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `tools/run-viewer/`: the run viewer. `ailsa-view` builds one self-contained web page from a
  finished run record (chemist and expert views, all spectra, team messages, solver runs,
  candidates, replay) and opens it in the browser. Not part of the installed package yet.
- `ailsa lsd validate` checks explicit path lengths the way LSD reads them: `path-lengths`
  (CRITICAL) flags an HMBC range above 3 bonds without an ELIM exception, which LSD silently
  limits to 3 bonds so the 4J it is meant to allow is refused, as well as an exact length of 4 or
  more without ELIM and a length above the ELIM bond limit (both stop LSD); `elim-budget`
  (WARNING) counts HMBC ranges allowed beyond 3 bonds and COSY lines allowed beyond 4 bonds
  against the ELIM exceptions, since LSD uses one exception per atom pair met that way. Measured
  with LSD 3.5.3; real-LSD tests guard both behaviours. Both skills give this reason in their
  rule against bond ranges (ailsa 0.3.4, ailsa-lite 0.3.3). Both skills (ailsa 0.3.5, ailsa-lite
  0.3.4) and `elim-usage` no longer claim that ELIM can drop a COSY line: LSD stores a COSY as a
  fixed bond.

### Changed

- Project documentation: `CLAUDE.md` is short, decisions with their reasons are in `docs/ENTSCHEIDUNGEN.md`, and
  `scripts/check.sh` runs a small LSD example plus the core tests. The pre-commit skill checks also find the
  `ailsa-pinned` environment (they were skipped there).
- `docs/INSTALLATION.md` matches the code again: current minimum versions, shiftpred as a normal
  dependency, `hosegen` only for the HOSE backend, setup of the test environment and the pre-commit
  hook. The advice `pip install pylsd` is gone: that PyPI package is an unrelated line-segment detector.
- The preprint is public, so the README, `docs/BENCHMARK.md` and the project page name it instead
  of saying that a paper is in preparation: Nainala, Kuhn, Schlörer, Liermann, Steinbeck, *Ailsa:
  structure elucidation of organic compounds from 2D NMR data by language-model agents driving the
  LSD solver*, ChemRxiv 2026, doi:10.26434/chemrxiv.15014849/v1. The DOI needs its `/v1`; without
  it the resolver answers 404 (checked 2026-12-24, metadata verified at Crossref).
- README with figures: the caffeine spectra a run starts from, the agent team, the working loop,
  one benchmark run round by round, and the benchmark by size and as a funnel, each in a light
  and a dark variant (`docs/site/`, with the scripts that draw or recolour them). The paired
  comparison in the README now uses the paper's counting too (67 vs 39, 31 : 3, p = 7.7 · 10⁻⁷).
- Benchmark figures (README, `docs/BENCHMARK.md`, the slide deck) now count against the structures
  deposited at nmrXiv at the time of the benchmark, as the paper and its preprint do: 178 / 256
  (69.5 %) at rank 1 and 189 / 256 (73.8 %) in the top 10; 77.1 % and 81.8 % of the 231 runs with a
  report. The seven later-corrected answer keys follow as an addendum (182 / 256 and 193 / 256).
  All derived figures (size bands, arms, paired comparison, blind-only subset, per-dataset table)
  were regenerated with `scripts/build_benchmark_table.py` against the deposited structures.

### Fixed

- `ailsa case scan` and `ailsa run start` now find the molecular-formula sidecar file under any
  capitalisation of its name (for example `Molecular-Formula.txt`) on case-sensitive file systems.
- `ailsa lsd run` no longer loses all solutions when the LSD input contains a `#`, for example in
  a comment such as "rank #1". LSD copies the input into the `.sol` file, and `outlsd` took any
  `#` in that copy for the end marker ("This is not a file for OUTLSD"); the run was then
  reported as failed with missing ring-filter files as the supposed cause. The copy handed to
  `outlsd` now has `#` removed from the copied input; the `.sol` file itself is unchanged.
  The end marker itself stays, also when it follows the last input line directly (`EXIT#`,
  an input without a final newline); the first version of this fix removed it there.
- Under OpenCode (`OPENCODE=1`, or `AILSA_BIND_FOLDER=1` for other harnesses without a session
  id) `ailsa run init` binds the run to the working folder, so later commands record into it and
  a repeated `run init` on the same data no longer creates another run record. The binding is
  kept in the workspace; nothing is written into the project or dataset folder. The run record
  names OpenCode as the harness.
- Inside an active run `ailsa run index` lists only that run (other runs' names and states
  stayed visible to a blind agent before).
- `ailsa run close --reason "result declared"` is refused (exit 1) when no result is declared. The
  run stays open, so a failed `ailsa run finalize` can be repeated; before, the close went through
  and the result was lost.
- `ailsa --help` no longer lists the retired `ailsa case` commands, which neither skill uses
  (they still run). Help texts no longer use the example compound's name or shifts.

## [0.1.0] - 2026-12-15

First release under the name AILSA (AI + LSD + Agents). Package version 0.1.0; milestone tag v11.0.

### Added

- The `ailsa` package and command-line interface for computer-assisted structure elucidation of
  organic natural products from NMR data; the analysis commands support `--format json`.
- The CASE agent-team skill (frontier skill, version 0.3.2): the `/ailsa:*` commands and five
  `ailsa-*` agents, installed with `ailsa skill install ailsa`.
- The lean skill `ailsa-lite` (version 0.3.2) for smaller models.
- The run record: `ailsa run ...` commands and the `ailsa-hook` entry point write a workspace, an
  event log and a manifest for every elucidation.
- `ailsa parity check` compares toolchain and data between two machines.
- Reconstruction of non-uniformly sampled 2D spectra (`ailsa nus`, NMRPipe with SMILE) and input
  from JCAMP-DX files (`ailsa jcamp`).
- `ailsa database download` fetches the pre-built reference database
  ([DOI 10.6084/m9.figshare.31073554](https://doi.org/10.6084/m9.figshare.31073554)). Sources,
  licences and credits are in the
  [README](https://github.com/steinbeck/ailsa/blob/master/README.md#license--citation).
- 13C shift prediction and candidate ranking with shiftpred 1.2.0.
- The blind evaluation described in
  [docs/BENCHMARK.md](https://github.com/steinbeck/ailsa/blob/master/docs/BENCHMARK.md): on 256
  datasets the correct structure is ranked first in 182 (71.1 %) and within the top 10 in 193
  (75.4 %); on 101 datasets run on both models, Opus 5 ranks the correct structure first in 69 and
  Opus 4.8 in 39 (exact McNemar p = 2.3 · 10⁻⁷).

### Requirements

- Python 3.10 or newer.
- LSD by Jean-Marc Nuzillard, installed separately.

[0.1.0]: https://github.com/steinbeck/ailsa/releases/tag/v0.1.0
