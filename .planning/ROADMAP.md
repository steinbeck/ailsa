# AILSA Roadmap

## Milestones

- [v1.0 Core CASE Pipeline](milestones/v1.0-ROADMAP.md) - Phases 1-10 (shipped 2026-01-12)
- [v1.1 Database-Backed Dereplication](milestones/v1.1-ROADMAP.md) - Phases 11-15 (shipped 2026-01-15)
- [v1.2 HOSE Database Prediction](milestones/v1.2-ROADMAP.md) - Phases 16-19 (shipped 2026-01-18)
- **v2.0 Robust Multi-Agent CASE** - Phases 20-26 (shipped 2026-02-08)
- **v2.1 Working Multi-Agent CASE** - Phases 27-33 (shipped 2026-02-09)
- [v3.0 Statistical Detection](milestones/v3.0-ROADMAP.md) - Phases 34-40 (shipped 2026-02-16)
- [v4.0 Team-Based CASE](milestones/v4.0-ROADMAP.md) - Phases 41-48 (shipped 2026-02-18)
- [v5.0 Fragment Library](milestones/v5.0-ROADMAP.md) - Phases 49-54 (shipped 2026-02-21)
- [v6.0 Skill Quality Overhaul](milestones/v6.0-ROADMAP.md) - Phases 55-58 (shipped 2026-03-10)
- [v7.0 Statistical 4J Detection](milestones/v7.0-ROADMAP.md) - Phases 59-64 (ABANDONED 2026-03-12)
- **v8.0 pyLSD Integration** - Phases 65-71 (superseded by v9.0 before UAT passed)
- ✅ [v9.0 CASE Reliability & Skill Consolidation](milestones/v9.0-ROADMAP.md) - Phases 72-85 (shipped 2026-06-17)
- ✅ [v9.1 CASE Final-Answer Correctness & Verification Gates](milestones/v9.1-ROADMAP.md) - Phases 86-89 (shipped 2026-06-29)
- ✅ [v9.2 CASE Web-View](milestones/v9.2-ROADMAP.md) - Phases 90-92 (shipped 2026-07-07)
- ✅ [v9.3 CASE Web-View Stage 2](milestones/v9.3-ROADMAP.md) - Phases 93-96 (shipped 2026-07-12)
- 🟡 **v10.0 Automatic NUS 2D Reconstruction** - Phases 97-100 (PARTIAL, paused 2026-07-20 — PORT shipped, VAL blocked by SMILE memory abort, RECON-F1 tracked)
- 🟡 [v10.1 JCAMP-DX 2D Ingestion](milestones/v10.1-ROADMAP.md) - Phases 101-103 (PARTIAL, closed 2026-07-28 — reader + `lucy jcamp` shipped, JVAL real-data validation not achieved; JVAL-F2/JVAL-F3 tracked)
- 🚧 **v11.0 AILSA Rename** - Phases 104-107 (in progress, started 2026-09-26 — Phases 106-107 gated on the Opus-5 baseline re-run finishing, expected after the 2026-09-29 quota reset)

---

**v9.2 outcome:** A read-only web dashboard makes a CASE run observable live and after the fact —
`lucy webview serve/stop/status`, four JSON/SVG endpoints with graceful degradation, RDKit SVG
depictions, single-file vanilla-JS dashboard, auto-launched by `case.md`. Live-validated on CASE1
(ibuprofen, Rank 1 MAE 0.25). Full archive: [`milestones/v9.2-ROADMAP.md`](milestones/v9.2-ROADMAP.md).

---

**v9.3 outcome:** The read-only CASE web-view grew from a status monitor into a full
spectral-inspection suite — a persistent 4-tab bar (Run Log / 1D / 2D Spectra / Tables) over a
markdown-rendered run log, data tables (¹³C signals, HSQC/HMBC/COSY correlations, LSD constraint
inventory), and **real rendered 1D + 2D NMR spectra with the picked peaks overlaid** for visual
peak-picking QC. New `tables.py` + `spectra.py` routers; `.run_manifest.json` raw-Bruker-path
wiring; matplotlib in the `[webview]` extra (OO-API/lazy/WV-08); block-max decimation + MAD
contour levels + mtime PNG cache for 2D. Full archive:
[`milestones/v9.3-ROADMAP.md`](milestones/v9.3-ROADMAP.md).

---

## v10.0 Automatic NUS 2D Reconstruction

**Goal:** Lucy-ng reconstructs non-uniformly-sampled (NUS) 2D NMR spectra fully automatically and
without any GUI step — from Bruker `ser`+`nuslist` through a real compressed-sensing / IST / SMILE
reconstruction to clean JSON peak lists — so that CASE runs on NUS data get reliable
HSQC/HMBC/COSY connectivity. Backend locked to NMRPipe+SMILE (native macOS Apple Silicon + Linux,
100% CLI/headless); Windows is an accepted, documented WSL2/VM gap. Builds a new `nus/` package
(sibling of `lsd/`, `webview/`) that runs as a pre-CASE "dumb tool" — zero changes to `case.md` or
the 5-agent team.

### Phases

- [x] **Phase 97: Backend Integration + Params/Schedule** — `lucy nus check` backend detection (LSD precedent) + pure-Python `NusAcquisitionParams`/`NusSchedule` parsing, fixture-tested against real C20H32O2 data (completed 2026-07-12)
- [x] **Phase 98: Reconstruction + Processing** — real NMRPipe+SMILE subprocess chain (bruk2pipe → nusExpand.tcl → SMILE → FT/phase/baseline), FnMODE-aware, fail-loud wrapper (completed 2026-07-13)
- [x] **Phase 99: Peak-Pick Bridge + QC Gate + CLI** — bridge to existing `PeakPicker2D`, mandatory automated QC gate (PASS/PARTIAL/FAIL) blocking CASE handoff on FAIL, full `lucy nus` CLI group (completed 2026-07-16)
- [~] **Phase 100: Cross-Platform Hardening + End-to-End Validation** — **PARTIAL (closed 2026-07-20).** PORT-01/PORT-02 delivered (platform preflight + portability matrix, both verified). **VAL-01/VAL-02 NOT achieved** — honest stop per CONTEXT decision D-04: SMILE aborts with a ~5–7 GB `Cannot allocate memory` on this host and the bounded tuning budget is exhausted; success criteria 3 and 4 are therefore NOT true. Tracked next step: **RECON-F1**. See the limitation note under *Phase Details* + `phases/100-.../VALIDATION.md`.

### Phase Details

#### Phase 97: Backend Integration + Params/Schedule

**Goal**: Lucy-ng can detect the NUS reconstruction backend on the local machine and correctly parse any NUS experiment's Bruker acquisition parameters and sampling schedule, ready to drive reconstruction.
**Depends on**: Phase 96 (v9.3 shipped — base codebase for the new `nus/` package)
**Requirements**: NUS-01, NUS-02, NUS-03, NUS-04, NUS-05
**Success Criteria** (what must be TRUE):

  1. `lucy nus check` correctly reports NMRPipe+SMILE availability on PATH and fails loud with install guidance when missing — mirroring `lucy lsd check`; the backend is never a core `pyproject.toml` dependency.
  2. `lucy nus params <expdir> --format json` extracts a validated `NusAcquisitionParams` model (SFO1, SW_h, TD per dimension, FnMODE, GRPDLY/DECIM, byte order/dtype) from `acqus`/`acqu2s`, read per-experiment and never hard-coded, verified against the real C20H32O2 exp2/exp3/exp4 fixtures.
  3. `lucy nus schedule <expdir> --format json` builds the sampling schedule from the Bruker `nuslist` with correct 0-based, acquisition-order-preserved indexing (never sorted/regenerated), and the hard `n_sampled == len(nuslist)` assertion derived from FnMODE passes for all three real experiments (FnMODE 1 COSY, FnMODE 6 HSQC/HMBC).
  4. A clean `pip install lucy-ng` (core, no extras) still succeeds and the CLI imports without error — any genuinely pip-installable NUS pieces live behind an optional `[nus]` extra with lazy imports, following the `[webview]` precedent.

**Plans**: 5 plans (3 waves)

- [x] 97-01-PLAN.md — Fixtures + NusAcquisitionParams/NusSchedule Pydantic contracts + package skeleton (wave 1)
- [x] 97-02-PLAN.md — nus/params.py acqus/acqu2s/procs/proc2s extraction (NUS-02, wave 2)
- [x] 97-03-PLAN.md — nus/schedule.py FnMODE-derived hard-fail assertion (NUS-03, wave 2)
- [x] 97-04-PLAN.md — NmrPipeSmileBackend detection + SMILE capability probe + registry (NUS-01, wave 2)
- [x] 97-05-PLAN.md — lucy nus CLI group + registration + [nus] extra + import-safety (NUS-01/04/05, wave 3)

#### Phase 98: Reconstruction + Processing

**Goal**: Lucy-ng runs the full external reconstruction pipeline — Bruker→NMRPipe conversion, NUS expansion, SMILE reconstruction, and post-processing — fully automatically with no GUI step, for any NUS 2D experiment.
**Depends on**: Phase 97
**Requirements**: RECON-01, RECON-02, RECON-03, RECON-04, RECON-05
**Success Criteria** (what must be TRUE):

  1. `lucy nus reconstruct <expdir>` runs the whole chain (`bruk2pipe` → `nusExpand.tcl` → SMILE → FT/phase/baseline) with no GUI step or manual intervention, producing a processed 2D spectrum for all three C20H32O2 experiments (exp2 COSY, exp3 HSQC, exp4 HMBC).
  2. Direct-dimension-first (F2 before F1) processing order is enforced as a hard pipeline gate — an out-of-order attempt raises before any reconstruction runs — and output ppm axes are reversed and calibrated to match the reliable 1D reference.
  3. The pipeline is FnMODE-aware from one entrypoint: echo-antiecho phase-sensitive processing for HSQC/HMBC vs QF magnitude-mode for COSY, correct at both 25% and 33% sampling densities.
  4. Every external-tool subprocess invocation runs through a fail-loud wrapper checking both exit code and output-file non-emptiness; a deliberately truncated/empty intermediate aborts the pipeline with a clear error instead of silently passing through (guards against csh-piped NMRPipe stages that don't reliably propagate exit codes).
  5. `lucy nus reconstruct` exposes iteration count, threshold, and virtual-echo toggle as CLI flags with sane defaults, and stopping is convergence/residual-based rather than a fixed iteration count alone.

**Plans**: 6 plans (5 waves)

- [x] 98-01-PLAN.md — Nyquist Wave 0 test scaffolding: tests/nus/ package + conftest (run_stage mock seam, fake intermediates) + one RED-by-skip stub per RECON requirement (wave 1)
- [x] 98-02-PLAN.md — Fail-loud run_stage() wrapper (RECON-04) + FnMODE recipe/ordering helper (RECON-03) + NusReconstructionResult model (wave 2)
- [x] 98-03-PLAN.md — NmrPipeSmileBackend.reconstruct() chain: bruk2pipe/nusExpand.tcl/SMILE, FnMODE-branched order, nus_td grid, GRPDLY, convergence knobs (RECON-01/03, wave 3)
- [x] 98-04-PLAN.md — nus/postprocess.py: F2-first FT/apod/phase/baseline stage + reversed 1D-calibrated ppm axes (RECON-02, wave 3)
- [x] 98-05-PLAN.md — NusRunner.reconstruct orchestration + F2-before-F1 hard gate + skipif end-to-end integration test (RECON-01/02, wave 4)
- [x] 98-06-PLAN.md — lucy nus reconstruct CLI command + iteration/threshold/virtual-echo flags + import-safety companion edit (RECON-05, wave 5)

#### Phase 99: Peak-Pick Bridge + QC Gate + CLI

**Goal**: Reconstructed 2D spectra are automatically peak-picked into the existing JSON schema, and every reconstruction is gated by a mandatory, automated quality check before the CASE pipeline is allowed to consume it.
**Depends on**: Phase 98
**Requirements**: PICK-01, PICK-02, PICK-03, QC-01, QC-02, QC-03
**Success Criteria** (what must be TRUE):

  1. `lucy nus pipeline <expdir>` runs the whole chain end-to-end (params → schedule → reconstruct → process → peak-pick → QC) as one reusable command for any NUS CASE run, producing `analysis/nmr_peaks/*.json` byte-for-byte schema-identical to today's manual/GUI-derived output (built via a direct `Spectrum2D` → existing `PeakPicker2D` call, not a new picker).
  2. The QC gate emits a machine-readable PASS/PARTIAL/FAIL report cross-checking every reconstructed correlation against the trusted 1D shift data (protonated-carbon HSQC coverage, quaternary-carbon exclusion, edited-sign self-consistency, COSY diagonal symmetry, ppm calibration, signal-to-ridge ratio) with no human in the loop.
  3. Running the QC gate against the existing known-bad t1-ridge home-IST peak lists reports FAIL, and against a clean reconstruction reports PASS — proving it discriminates (regression floor, QC-02).
  4. When the QC gate reports FAIL, the CASE handoff refuses to start — extending the v9.0 constraint-hardness guard (FIX-10) to reconstruction-derived peaks so a fabricated cross-peak can never silently become a hard LSD constraint.
  5. Every `lucy nus` subcommand supports `--format json`, and emitted peak JSON embeds reconstruction-quality metadata (backend, iterations, QC verdict), replacing the current blanket `"confidence": "low"`.

**Plans**: 4 plans (3 waves)

- [x] 99-01-PLAN.md — Nyquist Wave 0: QcVerdict/QcCheckResult/QcReport models + known-bad & synthetic-clean fixtures + RED-by-skip stubs (wave 1)
- [x] 99-02-PLAN.md — nus/qc.py: 6 checks + aggregate_verdict + run_qc_checks + 3-tier prot/quaternary resolver (QC-01/QC-02, wave 2)
- [x] 99-03-PLAN.md — nus/bridge.py: Spectrum2D→PeakPicker2D bridge + per-experiment schema + metadata block + shared edited-sign helper (PICK-01/PICK-03, wave 2)
- [x] 99-04-PLAN.md — cli/nus.py: lucy nus qc + pipeline commands + D-07 write-boundary enforcement (PICK-02/QC-03, wave 3)

#### Phase 100: Cross-Platform Hardening + End-to-End Validation

**Goal**: The NUS reconstruction pipeline is preflight-checked and documented across supported platforms, and proven end-to-end on the milestone's real test case all the way through to CASE convergence.
**Depends on**: Phase 99
**Requirements**: PORT-01, PORT-02, VAL-01, VAL-02
**Success Criteria** (what must be TRUE):

  1. `lucy nus check` performs a platform preflight (Apple Silicon `arch`/Rosetta check, `csh`/`tcsh` availability, backend binaries) and reports clear readiness or failure before a run starts, never discovered mid-pipeline.
  2. A documented portability matrix (macOS Apple Silicon native, Linux native, Windows WSL2/VM gap with concrete workaround steps) exists in the repo — every known platform gap is investigated and written down, not silently accepted.
  3. C20H32O2 exp2 (COSY), exp3 (HSQC), exp4 (HMBC) are reconstructed end-to-end via `lucy nus pipeline` and pass the guide's §8 quality gate (clean 1-bond HSQC with correct edited signs, ridge-free HMBC, a real aliphatic COSY network).
  4. A fresh `/lucy-ng:case C20H32O2` run on the newly reconstructed peak lists converges on a small, rankable solution set — proving the reconstruction fixed the connectivity gap that timed out the original 2026-07-09 run at ~10⁶ candidates.

**Plans**: 3 plans (2 waves)

- [x] 100-01-PLAN.md — nus/platform_check.py detect_platform() + additive diagnose() 'platform' key + NusRunner.reconstruct() fail-loud preflight gate + lucy nus check platform section + --n-sigma flag (PORT-01, wave 1)
- [x] 100-02-PLAN.md — docs/NUS-PORTABILITY.md matrix (macOS-arm64/Linux/Windows-WSL2) + CLAUDE.md NMRPipe+SMILE prerequisite + README link + doc test (PORT-02, wave 1)
- [~] 100-03-PLAN.md — VAL end-to-end: install backend → reconstruct exp2/3/4 → §8/QC grade (D-04 tuning budget) → fresh /lucy-ng:case C20H32O2 convergence → VALIDATION.md (VAL-01/VAL-02, wave 2, autonomous:false) — **HONEST STOP per D-04, see limitation below**

> **⚠ Phase-100 limitation (VAL-01/VAL-02 NOT achieved) — recorded per CONTEXT decision D-04.**
> The NMRPipe+SMILE backend was installed natively on Apple Silicon and the reconstruction
> chain now runs correctly through `nusExpand.tcl` → `bruk2pipe` → F2 processing and **into**
> SMILE. Three real defects found by this first-ever real-binary run were fixed and committed
> (D-BUG-1 nusExpand `acqus` paths; D-BUG-2 `nmrPipe` multi-`-fn` verb chaining — F2 was never
> FT'd/transposed; plus install/XQuartz/quarantine environment work). **SMILE itself cannot
> complete on this host:** `nusPipe` reaches a ~5–7 GB working set and aborts with
> `Cannot allocate memory`, and that allocation is independent of direct-dimension size
> (2048/1024/256), `OMP_NUM_THREADS` (8/4/2/1) and `-maxIter` (5/50/500) — the bounded D-04
> tuning budget is therefore **exhausted**. VAL-02 was not reached (no reconstructed peaks;
> the D-07 write boundary correctly wrote nothing). PORT-01/PORT-02 shipped independently, as
> D-04 provides for.
> **Tracked next step: RECON-F1** (hmsIST/mddnmr fallback behind the existing `NusBackend`
> protocol). Secondary: re-run on a host with ≥ 8 GB free RAM, and expose/raise the hard-coded
> 600 s `run_stage` timeout. Full evidence: `phases/100-.../VALIDATION.md` +
> `100-03-VAL-EXECUTION-LOG.md`.

### Progress

| Phase | Plans Complete | Status | Completed |
|-------|-----------------|--------|-----------|
| 97. Backend Integration + Params/Schedule | 5/5 | Complete    | 2026-07-12 |
| 98. Reconstruction + Processing | 6/6 | Complete    | 2026-07-13 |
| 99. Peak-Pick Bridge + QC Gate + CLI | 4/4 | Complete    | 2026-07-16 |
| 100. Cross-Platform Hardening + End-to-End Validation | 3/3 | Complete   | 2026-07-20 |

---

**v10.1 outcome — CLOSED PARTIAL (2026-07-28).** A binary-free JCAMP-DX input path: pure-Python
2D NTUPLES/DIFDUP decoding into the existing `Spectrum2D`/`Spectrum1D` models with verified
reversed ppm axes (vendored New-BSD line decoder, zero nmrglue private-API), plus a single
`lucy jcamp` command running read → pick → QC → write by reusing the Phase-99 peak-pick bridge
and the byte-unchanged QC gate. JC-01..04 and JCLI-01/02 all met; `case.md` and the 5-agent team
byte-unchanged, now guarded by a committed SHA-256 check.

**Not achieved — the milestone's actual success bar.** On the real `C20H32O2-jcamp` dataset all
six `.dx` files read in one governed run with zero failures and the full 31-cell knob matrix was
exhausted, but the QC verdict is a critical FAIL (`quaternary_exclusion` — knob-independent
across all 8 HSQC cells — and `hsqc_coverage` 69 %), so **JVAL-01 was not met** and **JVAL-02 was
never attempted** (the D-07 write boundary correctly produced no consumable peaks). Ruled out:
the ppm-axis defect class — the narrow 13C window is a genuine export property (`exp6`/narrow
shipped, `exp7`/wide did not), proven against raw Bruker `acqus`/`procs`. Tracked: **JVAL-F2**,
**JVAL-F3**, plus **CR-02/CR-03** (Phase-102 `lucy jcamp` data-loss paths, filed not fixed). Full
archive: [`milestones/v10.1-ROADMAP.md`](milestones/v10.1-ROADMAP.md).

---

## v11.0 AILSA Rename and Skill Rebuild

**Goal:** The project is renamed from the working title *lucy-ng* to **AILSA** (*AI + LSD +
Agents*) everywhere it is visible — package, CLI, documentation, skill system, repository and
hosts — without rewriting the historical record. **Extended 2026-10-12:** the CASE skill is also
rebuilt to Anthropic's skill-authoring best practices and made *measurable as designed* — as a
team of specialists that coordinate with each other and use the full toolchain — because the
2026-08/09 benchmark ran a restricted configuration: no agent team (Claude Code forms no teams
in non-interactive `claude -p` mode) and no statistical detection (outdated reference DB on the
compute host). Plan: `AILSA-Skills-Ueberarbeitungsplan.pdf` (2026-10-12), best-practices review
`AILSA-Skills-Best-Practices-Pruefbericht.pdf` (same day). The original gate (Opus-5 re-run) is
lifted; the re-run finished 2026-09-29.

**Open decisions (user, pending):** (1) paper timing — submit with the restricted configuration
now, or wait for the Phase 110 comparison; (2) Phase 110 arms: decided 2026-12-09, the full system only, no ablation arms (Phase 110 context, D-05); (3) re-upload the full reference DB to figshare as a new
version if the public file is the outdated schema (conflicts with Phase 105's "no new upload");
(4) fragment DB — install and use, or drop fragment search; (5) a reference DB built from free CSP5 predictions over COCONUT in
place of the current predicted COCONUT shifts (see STATE.md) — whether it becomes a phase and where it
sits, to be discussed after Phase 105.

**External dependency — open-weight comparison (partner lab).** The partner lab runs a local
open-weight model (Qwen3.8-27B, Q4_K_M quantisation) in the OpenCode harness and waits for a skill
it can run. **User decision 2026-10-31 (supersedes the order of 2026-10-12):** the lean skill comes
*first*, as an additional skill next to the frontier skill, so the partner can work; then the
frontier skill is rebuilt (Phase 106); the measured skill is archived as the paper skill (git tags
`paper-skill-v1`/`paper-skill-v2`, set 2026-10-31). How the two maintained skills share code but no
prose: `docs/SKILLS.md`. Inserted as Phase 105.1. Background research:
`.planning/quick/261006-iob-*/`.

### Phases

- [x] **Phase 104: Package and CLI** — PyPI package `ailsa`, module `ailsa` replacing `lucy_ng`, CLI `ailsa` with `lucy` kept as a deprecated alias for one release; full suite/mypy/ruff green on the renamed tree (completed 2026-10-03; PyPI upload of 0.1.0 deferred by user until after Phase 105 — see 104-HUMAN-UAT.md)
- [x] **Phase 105: Documentation and outside face** — README, `docs/`, CLAUDE.md, the figshare record and the infographic deck under the new name; LSD and Nuzillard credited up front (completed 2026-10-14)
- [ ] **Phase 105.1: Lean skill for small open-weight models (INSERTED 2026-10-31)** — `ailsa-lite`, an Agent Skill of about 1 000 tokens on top of new `ailsa case` commands (scan, setup, check/edit, solve, rank, report) that do all bookkeeping; shipped as package data and installed with `ailsa skill install`; partner guide `docs/AILSA-LITE.md` (in progress: v0.1 built)
- [x] **Phase 106: Freeze, rename and restructure the skill** — (completed 2026-11-27) the two measured skill states tagged; `/ailsa:*` commands and `ailsa-*` agents; every skill file restructured to Anthropic's best practices (core under 500 lines, references, TOCs, no dead references, no history, no benchmark compounds, no model IDs, one term per role); an automated skill-lint check
- [x] **Phase 106.1: Run record core (INSERTED 2026-11-24)** — every run writes a structured record (manifest, event log, typed results, declared result) in a workspace folder outside the data; release R0a of the web-interface specification; package, hooks and the lean skill (split 2026-11-24, see 106.2) (completed 2026-11-24)
- [x] **Phase 106.2: Frontier skill writes the run record (INSERTED 2026-11-24)** — the renamed frontier skill writes the 106.1 record; team and headless runs proven; old web view removed; before Phases 109 and 110 (completed 2026-11-28)
- [x] **Phase 107: Evaluation bench and team-mode spike** — fixed ~25-dataset evaluation sample, per-run mechanics report, Mac/compute-host parity check, and a decided route for running the agent team unattended (completed 2026-11-29)
- [x] **Phase 108: Foundation** — full reference DB on the compute host (figshare checked), silent `detect hhb` defect fixed, fragment DB decided, prerequisite checks cover every capability the skill relies on, devil's-advocate checks and sanitiser as scripts (completed 2026-12-01)
- [x] **Phase 108.1: Licence-clean 13C shifts with shiftpred (INSERTED 2026-12-02)** — (completed 2026-12-06) ranking and prediction use shiftpred 1.2.0 (posterior order); reference DB rebuilt with shiftpred COCONUT shifts and HOSE statistics; measured on the benchmark (rank 1 +4 points); figshare version 5 and the Zenodo shift dataset published
- [x] **Phase 108.2: Fresh COCONUT export as structure source (INSERTED 2026-12-06)** — COCONUT part of the reference DB rebuilt from a current COCONUT export (shiftpred recomputed), DB-dependent measurements redone, figshare version 6 and Zenodo shift dataset version 2.0 (completed 2026-12-07)
- [x] **Phase 109: Rework the CASE workflow** — coordination along the route chosen in Phase 107, use of statistics/fragments per Phase 108, rules kept only with evidence (completed 2026-12-09)
- [x] **Phase 110: Comparison run** — the reworked skill, full system, two passes on the evaluation sample, judged against the old configuration: not worse within run-to-run noise (ablation arms not chosen, owner decision 2026-12-09) (completed 2026-12-15)
- [x] **Phase 111: Repository and hosts** — GitHub repo renamed with a redirect, local folder/LaunchAgent/remotes/compute-host checkout/auto-memory moved, planning documents speak the new name, a `v11.0` release tag; then the deferred PyPI upload (completed 2026-12-15)

### Phase Details

#### Phase 104: Package and CLI

**Goal**: A user installs and runs the project under its real name — `pip install ailsa` gives the actual package, the `ailsa` module and CLI replace `lucy_ng`/`lucy`, and the renamed tree is exactly as green as before the rename.
**Depends on**: Nothing (first phase of v11.0; not gated — package/docs can move before the Opus-5 re-run finishes)
**Requirements**: PKG-01, PKG-02, PKG-03, PKG-04, PKG-05
**Success Criteria** (what must be TRUE):

  1. `pip install ailsa` installs the real package (not the 0.0.1 name-reservation placeholder), and `pyproject.toml` names the project `ailsa`.
  2. Every import in `src/`, `tests/` and `scripts/` comes from the `ailsa` module; no `lucy_ng` module or import remains anywhere in the tree.
  3. A user runs every subcommand as `ailsa …`; `lucy …` still works for one release and prints a one-line deprecation hint pointing at `ailsa`.
  4. The full test suite passes on the renamed tree with the same pass count as before the rename (1345 passed / 74 environment failures, per STATE.md 2026-09-23), and `mypy --strict` and `ruff` report no new findings.
  5. A user with the existing database file `data/reference/lucy-ng-derep.db` keeps working — `ailsa database download` and `ailsa database info` accept the old file name as well as the new default.

**Plans**: 6 plans in 5 waves

Plans:
**Wave 1**

- [x] 104-01-PLAN.md — Wave 1: settle the dirty uv.lock; record the diffable pre-rename baseline (failing node IDs, mypy/ruff lines, golden JSON stdout)

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 104-02-PLAN.md — Wave 2: git mv src/lucy_ng → src/ailsa, rewrite all imports, rename project + user-facing CLI text with protected tokens kept

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 104-03-PLAN.md — Wave 3: deprecated `lucy` console script (stderr-only hint, byte-identical stdout) + webview launcher prefers `ailsa`
- [x] 104-04-PLAN.md — Wave 3: dual-filename resolution for lucy-ng-derep.db / ailsa-derep.db (and fragments DB) in finder + database/fragment CLI

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 104-05-PLAN.md — Wave 4: PyPI-uploadable metadata (nmrglue>=0.12, sdist include list), full baseline gate, global editable reinstall

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 104-06-PLAN.md — Wave 5 (human-gated): build + manifest, STOP for upload approval, then upload and verify from PyPI

#### Phase 105: Documentation and outside face

**Goal**: Everything a reader sees from outside the code — README, docs, the skill's own project memory, the figshare record and the infographic deck — presents the project as AILSA, with LSD credited up front and the old name not mentioned (amended 2026-10-06, 105-CONTEXT.md D-01).
**Depends on**: Phase 104 (docs describe the actually-renamed package and CLI, not a still-pending rename)
**Requirements**: DOC-01, DOC-02, DOC-03, DOC-04
**Success Criteria** (what must be TRUE):

  1. A reader of the README sees the project as AILSA, with the expansion *AI + LSD + Agents*, and LSD and Jean-Marc Nuzillard credited up front; the old name is not mentioned (amended 2026-10-06, 105-CONTEXT.md D-01).
  2. `docs/` (ARCHITECTURE, USER_GUIDE, BENCHMARK, NUS-PORTABILITY and the rest) and `CLAUDE.md` refer to the project, package, CLI and commands by the new names; no living document still instructs the reader to type `lucy`.
  3. The figshare record of the reference database carries the new project name in title and description; the DOI and the uploaded file are unchanged.
  4. The infographic deck (`docs/infographics/build.py`) is rebuilt under the new name with the current headline numbers, clearing the outstanding "stale deck" backlog item.

**Plans**: 10 plans in 4 waves

Plans:
**Wave 1**

- [x] 105-01-PLAN.md — README rewritten as AILSA: LSD/Nuzillard up front, no Lucy lineage, hub-and-spoke agent section, CLI examples that run, PyPI-safe absolute links
- [x] 105-02-PLAN.md — USER_GUIDE: rename, drop MCP, fix dead/drifted CLI examples, verify Python imports
- [x] 105-03-PLAN.md — ARCHITECTURE (MCP removed, real module tree, hub-and-spoke agent layer) + BENCHMARK (rename, run-execution method section, figures untouched)
- [x] 105-04-PLAN.md — INSTALLATION (MCP removed), SERVER_BOOTSTRAP (final names, neutral DB discovery), NUS-PORTABILITY renamed
- [x] 105-05-PLAN.md — CLAUDE.md developer memory + .gitignore comments + rdmo description + faulon-bridge spike renamed
- [x] 105-06-PLAN.md — Infographic deck: 8 slides incl. new blind-benchmark slide, examples slide, refreshed numbers, Get-it box; deck.html + ailsa-infographics.pdf rebuilt
- [x] 105-08-PLAN.md — Removal of old-name ballast documents after user approval (checkpoint), then git rm

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 105-10-PLAN.md — Credit the COCONUT 13C shift source (J.-M. Nuzillard, Zenodo doi:10.5281/zenodo.6561449, CC BY 4.0; D-17) in README, CLAUDE.md, docs, rdmo text, figshare paste text, upload scripts and deck (rebuilt, PDF re-exported)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 105-07-PLAN.md — figshare record: paste-ready text + click-path, user edits in browser (checkpoint), public-API check; upload scripts renamed (version 3 published 2026-10-14)

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 105-09-PLAN.md — Phase gate: positive-controlled old-name grep, residue allow-list, link check, CLI-example audit, deck/figshare/bookkeeping checks, shift-source credit check

#### Phase 105.1: Lean skill for small open-weight models (INSERTED)

**Goal**: A 20-35 B open-weight model in OpenCode can run AILSA end to end, because deterministic
commands do the bookkeeping the frontier skill leaves to the model.
**Depends on**: nothing (inserted before 106 by the user, 2026-10-31).
**Design and maintenance rules**: `docs/SKILLS.md` (share code, not prose; the CLI is the contract;
a skill ships with the CLI it calls).
**Success Criteria** (what must be TRUE):

  1. `ailsa case scan/setup/check/edit/solve/rank/report` run a dataset end to end; all state is in
     `analysis/problem.json` with the source peak of every correlation and the reason for every
     edit; the LSD input is generated, never hand-written.

  2. `ailsa skill install ailsa-lite --target opencode|claude` installs the skill matching the
     installed CLI; the skill passes the format, size, hygiene and command-contract tests.

  3. The commands alone (no model) put the true structure at rank 1 on the development datasets
     where the atom table is right; failures are listed with their cause.

  4. A small model (proxy: a small Claude model) follows the skill to a report without help.
  5. The partner lab has an install and run guide (`docs/AILSA-LITE.md`).

**Status 2026-10-31**: v0.1 built. Without a model, rank 1 = truth on 4 of 9 development
datasets; with a small Claude model 2 of 2 tried. Open: wider evaluation on blind datasets,
heteroatom-hybridisation and multiplicity variants, carbons seen only in 2D spectra.

#### Phase 106: Freeze, rename and restructure the skill

**Goal**: The CASE skill and its agents carry the AILSA name and follow Anthropic's skill-authoring best practices in form, while the exact skill states that produced the published benchmark figures stay recoverable.
**Depends on**: Phase 105 (docs already use the final names). Not gated any more.
**Requirements**: FREEZE-01, SKILL-01, SKILL-02, SKILL-03, SKILL-04, SKILL-05, SKILL-06
**Note (D-17, 2026-10-14)**: skill files that describe the reference DB (`lucy-ng.md`, `dereplicate.md`, `predict.md` today) get the same shift-source credit as the docs: "COCONUT 13C shifts: from J.-M. Nuzillard, Zenodo, doi:10.5281/zenodo.6561449, CC BY 4.0".
**Note**: content-preserving restructuring only — renaming, splitting into references, removing dead references/history/benchmark compounds/model IDs, consistent terms, rationale instead of capital-letter emphasis. Changes to *how* the agents coordinate or which tools they use wait for Phases 107–109. Restructuring is not guaranteed to be behaviour-neutral for a language model; Phase 110 measures the end result.
**Success Criteria** (what must be TRUE):

  1. Git tags mark the two skill states the benchmark ran on — state 1 = `f9aa7b3` (45 runs, 2026-08-11..14) and state 2 = `6d2d126`, containing `d62d833` (211 runs, from 2026-08-14) — and `docs/BENCHMARK.md` records them together with the compute host's environment (Claude Code 2.1.205, LSD 3.5.3, reference DB schema 3, no fragment DB).
  2. A user runs `/ailsa:case`, `/ailsa:dereplicate`, `/ailsa:predict`, `/ailsa:sanitise` and `/ailsa:status`; the `/lucy-ng:*` commands are gone and the `~/.claude/commands` symlinks point at the new directory.
  3. The agents are named `ailsa-nmr-chemist`, `ailsa-lsd-engineer`, `ailsa-solution-analyst`, `ailsa-devils-advocate` and `ailsa-diagnostic`; the unused supervisor agent is gone; the SHA-256 guard references the new files; the `~/.claude/agents` symlinks are updated.
  4. Every skill file body is under 500 lines with details in one-level reference files (one shared LSD reference instead of two copies), files over 100 lines have a table of contents, and the skill contains no dead references, no project history or defect numbers, no dataset numbers, no fixed model IDs, and one term per role.
  5. An automated skill-lint check enforces criterion 4 on every commit; a local check (answer key never in the repository) finds no benchmark compound by name or structure in any skill file.
  6. One blind CASE run on the compute host through the renamed command completes and grades, and the blind runner and watchdog scripts use the new command and paths; the watchdog runs on vitus in a herdr pane instead of a LaunchAgent.

**Plans**: 15 plans in 15 waves (planned 2026-11-27; strictly sequential on one checkout)

Plans:

- [x] 106-01-PLAN.md — local baseline tag; `ailsa skill install` installs the command skill by copy or link, removes only old symlinks
- [x] 106-02-PLAN.md — rule-inventory tool (private output) with positive and negative controls
- [x] 106-03-PLAN.md — one mechanical commit moves the skill into `src/ailsa/skills/ailsa/` as `/ailsa:*` and `ailsa-*`, supervisor removed, tests repointed; link install on vitus
- [x] 106-04-PLAN.md — frontier skill lint with a PENDING set; local answer scan and teaching-set name check
- [x] 106-05-PLAN.md — NMR chemist and solution analyst restructured; shared multiplicity-ambiguity reference
- [x] 106-06-PLAN.md — shared LSD reference merged from two copies; LSD engineer restructured; constraint-inventory reference
- [x] 106-07-PLAN.md — diagnostic agent split into a core and three references; dead pointers removed
- [x] 106-08-PLAN.md — devil's advocate split and rewritten; benchmark example removed; gates kept
- [x] 106-09-PLAN.md — coordinator split into a core and five references; model reported, not compared; both workflows kept
- [x] 106-10-PLAN.md — remaining commands and references; PENDING empty; lint fully enforced; answer scan clean
- [x] 106-11-PLAN.md — rule-inventory meaning review by a fresh executor; D-06 counts
- [x] 106-12-PLAN.md — runner and watchdog call `/ailsa:case` with Claude Code 2.1.332 and Opus 5.5; LaunchAgent retired for a herdr pane; bootstrap; SKILL-04 and criterion 6 reworded
- [x] 106-13-PLAN.md — FREEZE-01 in BENCHMARK.md and SKILLS.md; docs point at the packaged skill; database help credit; todo closed
- [x] 106-14-PLAN.md — full gate and wheel check on Sheldon; main Sheldon checkout fast-forwarded and skill linked; headless `/ailsa:status`
- [x] 106-15-PLAN.md — blind acceptance run on Sheldon, graded on vitus; 106-HUMAN-UAT.md with the evidence and open verdicts

#### Phase 106.1: Run record core (INSERTED 2026-11-24)

**Goal**: Every new run writes a structured run record in its own workspace folder outside the
dataset, so that the web interface and the comparison run read recorded facts instead of guessing
from prose.
**Requirements**: release R0a of the web-interface specification (draft 2.3, §4; local research
folder): REC-01 to REC-07, REC-09 to REC-20, REC-22 to REC-25, REC-27 to REC-29, REC-31, REC-33.
**Depends on**: nothing (split 2026-11-24, `106.1-CONTEXT.md` D-01/D-02: the package part does not
depend on the skill name, so it starts now; the frontier skill is wired in Phase 106.2 after the
rename). Must land before Phase 109 (the reworked workflow writes into the record) and Phase 110
(the comparison must measure the skill that records).
**Scope after the split**: the `ailsa` package (recording commands, launcher, hooks, remote
solves, spectra view products, renderer) and the lean skill. The frontier skill and the old web
view stay untouched here.
**Owner decisions behind it** (2026-11-24): structured record, strict for the final result (D1);
one workspace folder per run outside the data (D4); tool steps and the final declaration first,
full decision recording only after measuring its effect on accuracy (D15).
**Success criteria** (the R0a exit of the specification):

  1. A lean run (α-terpineol, small Claude model in Claude Code) leaves a valid record: manifest,
     append-only event log with hash chain, typed results and an explicitly declared result, in a
     workspace folder outside the dataset. (Team and headless runs: Phase 106.2.)

  2. A run whose agent hand-formats its ranking ends "stopped before a result (inferred)", never as
     a success.

  3. Hooks record prompt submissions, permission waits, subagent starts and stops, messages between
     agents, compaction and a heartbeat, independent of model compliance; harnesses without hooks
     show these items as "not recorded".

  4. `ailsa run render` turns a record into its Markdown view.
  5. A solver run on another host, if any, is recorded with host and LSD version.

**Plans**: 20 plans in 8 waves (planned 2026-11-24)

Plans:

- [x] 106.1-01-PLAN.md — lazy CLI startup (REC-04 prerequisite) and the four new command groups
- [x] 106.1-02-PLAN.md — hook payload spike on Sheldon; scrubbed real fixtures; open hook questions answered
- [x] 106.1-03-PLAN.md — public example dataset: processing and BMRB download scripts, credit (D-15)
- [x] 106.1-04-PLAN.md — record core: event vocabulary, workspace and run ids, hash-chained append-only log
- [x] 106.1-05-PLAN.md — active-run lookup, warning gate, artefact registration, tool calls record themselves
- [x] 106.1-06-PLAN.md — typed models and committed JSON Schemas for events, artefacts, declaration, manifest
- [x] 106.1-07-PLAN.md — manifest reducer and Markdown renderings (state, staleness, "not recorded", break marking)
- [x] 106.1-08-PLAN.md — dataset fingerprint and prior-run scan, environment probe, experiment inventory
- [x] 106.1-09-PLAN.md — Claude Code hook, hook settings install, transcript copy, model reports
- [x] 106.1-10-PLAN.md — spectra view products (`ailsa spectra export`)
- [x] 106.1-11-PLAN.md — peak-pick and identity artefacts; NUS/JCAMP outputs out of the dataset
- [x] 106.1-12-PLAN.md — batch recording commands (`ailsa peaks decide`, `ailsa model import`)
- [x] 106.1-13-PLAN.md — solver outcome enum, iteration registration, `ailsa lsd import`
- [x] 106.1-14-PLAN.md — `ailsa run init|note|status|verify|render|index`
- [x] 106.1-15-PLAN.md — ranking artefact with atom map and prediction basis; correlation analysis with ELIM drops
- [x] 106.1-16-PLAN.md — remote solves (`ailsa lsd run --host`) and the real vitus-to-Sheldon check (D-14)
- [x] 106.1-17-PLAN.md — `ailsa run finalize|close|start|hooks` (strict declaration, launcher)
- [x] 106.1-18-PLAN.md — lean skill 0.3.0 wired to the record; docs/RUN-RECORD.md
- [x] 106.1-19-PLAN.md — full suite, mypy and ruff on Sheldon in a separate checkout, compared with the baseline
- [x] 106.1-20-PLAN.md — acceptance: one lean α-terpineol run with a small Claude model on Sheldon (D-12, owner checkpoint)

#### Phase 106.2: Frontier skill writes the run record (INSERTED 2026-11-24)

**Goal**: The renamed frontier skill writes the run record of Phase 106.1, so team and headless runs
leave the same record as lean runs.
**Depends on**: Phases 106 and 106.1. Must land before Phase 109 and Phase 110.
**Requirements**: the frontier-skill side of release R0a (REC-03 for both skills, REC-25 per agent);
decisions in `106.1-CONTEXT.md`.
**Success Criteria** (what must be TRUE):

  1. A team run and a headless run each leave a valid record (manifest, hash-chained event log,
     typed results, declared result) in a workspace folder outside the dataset.

  2. The skill creates the record as its first step when started by slash command, uses the note
     command for prose, and ends with `ailsa run finalize`; `CASE-PROGRESS.md` and
     `final_results.md` are renderings.

  3. The old web view (`ailsa webview`, its package code and the skill's auto-launch) is removed.

**Plans**: 12 plans in 9 waves (planned 2026-11-27; executed one after another on one checkout)

Plans:

- [x] 106.2-01-PLAN.md — package: model reports joined per agent, teammate names recorded, frontier skill version and installed files in the environment record
- [x] 106.2-02-PLAN.md — coordinator creates the record first, notes every message, declares or closes every run; run-record reference; web-view launch, timing and dataset manifest removed from the skill
- [x] 106.2-03-PLAN.md — launcher starts the frontier skill (`--skill ailsa`) and resumes a headless run inside one record (`--resume-attempts`, `--deadline`)
- [x] 106.2-04-PLAN.md — the five agents work in the run's work folder; analyst reports the ranking id instead of writing a report; name gate before the declaration
- [x] 106.2-05-PLAN.md — old web view removed (code, command, tests, extra, docs) with a structural test
- [x] 106.2-06-PLAN.md — references on notes, phases and the generated progress log; work-folder paths
- [x] 106.2-07-PLAN.md — whole-skill contract, both skills share the record commands, docs, independent chemistry-neutrality review
- [x] 106.2-08-PLAN.md — benchmark runner on the launcher; graders read the rendered results (separable, OD-6)
- [x] 106.2-09-PLAN.md — full gate and wheel on Sheldon; main Sheldon checkout fast-forwarded and skill linked
- [x] 106.2-10-PLAN.md — headless proof run on the public example dataset
- [x] 106.2-11-PLAN.md — interactive team proof run in tmux; owner checkpoint on the record and on teammate recording
- [x] 106.2-12-PLAN.md — document what the proof runs showed; owner acceptance file

#### Phase 107: Evaluation bench and team-mode spike

**Goal**: Every later change to the skill can be measured against the old configuration, every run reports how it actually executed, and there is a decided, working way to run the agent team unattended.
**Depends on**: Phase 106
**Requirements**: EVAL-01, EVAL-02, EVAL-03, TEAM-01
**Success Criteria** (what must be TRUE):

  1. A fixed evaluation sample of about 25 blind datasets, stratified by heavy-atom count and mixing solved and unsolved cases, is recorded privately together with the old configuration's results for each.
  2. Every evaluation run produces a mechanics report: team formed or not, messages between specialists, tool outputs usable or not, runtime, tokens.
  3. A parity check compares the Mac and the compute host (reference DB schema, fragment DB, LSD version, Claude Code version) and fails loudly on any difference.
  4. A spike on two or three small datasets decides the route for unattended team runs — named subagents messaging each other in `claude -p`, or a remotely driven interactive session — and its mechanics report shows real messages between specialists in an unattended run.

**Plans**: 10 plans in 6 waves (planned 2026-11-28; executed on one checkout)

Plans:
**Wave 1**

- [x] 107-01-PLAN.md — tool events carry the agent id (PreToolUse hook passes it to the ailsa tools)
- [x] 107-02-PLAN.md — mechanics report from the run record (`ailsa run mechanics`, table, unattended-run gate)
- [x] 107-03-PLAN.md — parity check Mac vs compute host (`ailsa parity`, explicit waivers, loud failure)
- [x] 107-04-PLAN.md — seeded stratified draw of the private evaluation sample and the spike datasets

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 107-05-PLAN.md — interactive team runner, launcher `--result-file`, tmux driver for unattended team runs
- [x] 107-06-PLAN.md — watchdog drives and stops interactive runs, parity preflight; headless named-helper variant

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 107-07-PLAN.md — Sheldon gate, first real parity check, Claude Code version check, smoke runs of both routes

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 107-08-PLAN.md — gating runs: three per route on the spike datasets with the benchmark model

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 107-09-PLAN.md — route decision from the gate results; owner decision only if no route passed

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 107-10-PLAN.md — docs (run record, benchmark, runner and watchdog READMEs), todo closed, final gate

#### Phase 108: Foundation

**Goal**: Every tool the skill relies on works on every host it runs on, and failures are loud.
**Depends on**: Phase 106 (can run in parallel with Phase 107)
**Requirements**: FOUND-01, FOUND-02, FOUND-03, FOUND-04, FOUND-05, FOUND-06
**Success Criteria** (what must be TRUE):

  1. The compute host has the full reference DB (current schema; `detect hybridisation`/`neighbours`/`hhb` return data), and it is known whether the public figshare file is the outdated schema; a re-upload follows open decision 3.
  2. `detect hhb` reports no data when its table is missing instead of `has_data: true` with empty lists.
  3. The fragment DB is installed on the compute host and used, or fragment search is removed from the workflow (open decision 4).
  4. The prerequisite check (`/ailsa:status` and the coordinator's first step) verifies every capability the skill relies on and stops with a clear message if one is missing.
  5. The devil's-advocate structural checks run as a CLI command instead of shell snippets in the prompt.
  6. Sanitisation runs as a script whose final check fails loudly if a known compound name remains anywhere in the dataset, directory names included.

**Plans**: 11 plans in 6 waves (planned 2026-11-29)

Plans:
**Wave 1**

- [x] 108-01-PLAN.md — `detect hhb` reports no data on a missing/empty table; `ailsa database generate-bond-pairs`
- [x] 108-02-PLAN.md — fragment guard (fragments always smaller than the molecule, mandatory `--formula`), `LUCY_FRAGMENTS_DATABASE`, watchdog wiring
- [x] 108-03-PLAN.md — `ailsa lsd validate` for the devil's-advocate's mechanical checks; `lsd check` fails without outlsd
- [x] 108-04-PLAN.md — `ailsa sanitise run|check` with a loud final check (contents, archives, encodings, paths)
- [x] 108-05-PLAN.md — folded todos: empty 2D pick reports zero peaks; hosegen tests skip cleanly

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 108-06-PLAN.md — `ailsa check`: every capability the skill relies on, exit 1 with fix lines

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 108-07-PLAN.md — skill text uses `ailsa check`, `--formula`, `ailsa lsd validate`, `ailsa sanitise`; manifest regenerated; status todo closed

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 108-08-PLAN.md — Sheldon: code by bundle, bond-pair build on a copy and swap, fragment DB installed; rows copied to vitus; `ailsa check` green on both

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 108-09-PLAN.md — vitus follows Sheldon: LSD 3.5.3, pinned environment, skill installs, parity without waivers
- [x] 108-10-PLAN.md — figshare: evidence the public file is outdated, upload package, owner uploads the new version (human action)

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 108-11-PLAN.md — download via figshare API with md5 check, docs, final Sheldon gate, parity without waivers

### Phase 108.1: Licence-clean 13C shifts with shiftpred (INSERTED)

**Goal:** AILSA's 13C prediction no longer rests on commercially predicted values: candidate ranking uses shiftpred (the owner's licence-clean predictor, `~/Dropbox/develop/shiftprediction`, hand-over `docs/HANDOVER_AILSA.md`), and the reference DB's COCONUT shifts and HOSE statistics are rebuilt from shiftpred predictions recomputed over all COCONUT structures on Draco (shiftpred 1.2.0, accurate tier, with per-carbon uncertainty; the earlier faulon-ng file `draco:/work/jo35caz/faulon-ng/srcdata/shiftpred_coconut.sdf.gz` serves only as a cross-check — CONTEXT D-08) — each step measured against the current values on AILSA's own data (ranking, dereplication), including the known weaknesses (E/Z, diastereomers, environments 5–15 ppm off); then figshare version 5 with the version paragraph that v4 lacks. Inserted 2026-12-02 on the owner's decision.
**Requirements**: SHIFT-01, SHIFT-02, SHIFT-03, SHIFT-04, SHIFT-05
**Depends on:** Phase 108
**Success Criteria** (what must be TRUE):

  1. `ailsa lsd rank` and `ailsa predict c13` use shiftpred 1.2.0 by default (fast tier; accurate tier and the HOSE path by option); without shiftpred they stop with a clear message, and `ailsa check` and the parity check report it.
  2. The ranking output orders by shiftpred's posterior, keeps the MAE, shows per-carbon sigma and status, and the skill text says so; the MAE distribution with shiftpred is recorded for Phase 109.
  3. The reference DB on the compute host carries shiftpred COCONUT shifts with sigma, status and recorded provenance, and detection statistics rebuilt from them (variant chosen by measurement).
  4. A measurement report compares old and new on the benchmark candidate sets, the 142-set cross-check and dereplication, including stereo ties and the known weaknesses; regressions have follow-up todos.
  5. Upload packages with record texts are ready for figshare version 5 and the standalone Zenodo shift dataset; docs and source credits are updated; only the owner's uploads and the push remain.
**Plans:** 18/18 plans complete

Plans:
**Wave 1**

- [x] 108.1-01-PLAN.md — shiftpred 1.2.0 installed on both hosts and pinned; backend module; resolver default shiftpred fast, HOSE only by option, no fallback; `--backend`/`--solvent` on predict c13 and lsd rank
- [x] 108.1-02-PLAN.md — Draco: merge script and Slurm jobs; env from tag v1.2.0; smoke run with cross-check; full accurate-tier COCONUT array + merge submitted
- [x] 108.1-03-PLAN.md — dereplication: deterministic stereo ties, tie groups, compounds without shifts counted; run inventory helper and dereplication measurement script

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 108.1-04-PLAN.md — derived-SDF consumers: shift import with sigma/status/support and provenance on a DB copy, hose_stats variants (all / well-supported), Zenodo export script
- [x] 108.1-05-PLAN.md — ranking ordered by shiftpred's posterior (assigned, nearest-line, case rank); MAE and old fields kept
- [x] 108.1-06-PLAN.md — `ailsa check` and parity report shiftpred (version, tier, model checksums)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 108.1-07-PLAN.md — Sheldon: Draco output transferred, new shifts on a DB copy, both hose_stats builds and the dataset export started
- [x] 108.1-08-PLAN.md — ranking CLI output (posterior, sigma, status, order basis) and run-record schema
- [x] 108.1-09-PLAN.md — measurement harness: re-rank driver (compute host), local grader with statistics and MAE distribution, 142-set anonymiser, DB measurement script
- [x] 108.1-12-PLAN.md — docs and metadata: new source credit, shiftpred install and readiness docs, benchmark statement, deck, outside-face check

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 108.1-10-PLAN.md — re-ranking of all 256 benchmark runs (old, fast, accurate, solvent arm) and the 142-set cross-check on Sheldon, after a positive control
- [x] 108.1-11-PLAN.md — skill text: posterior order and new fields (thresholds untouched), credit, manifest

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 108.1-13-PLAN.md — DB-dependent measurements on Sheldon: detection variants, moved environments, HOSE error, stereo families, dereplication old vs new, new-HOSE ranking arms

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 108.1-14-PLAN.md — local grading, measurement report, variant decision, Phase 109 MAE artefact, regression todos, BENCHMARK.md section, paper-lane file

**Wave 7** *(blocked on Wave 6 completion)*

- [x] 108.1-15-PLAN.md — version-5 DB live on Sheldon (old kept) and on vitus; figshare zip staged

**Wave 8** *(blocked on Wave 7 completion)*

- [x] 108.1-16-PLAN.md — Zenodo and figshare packages with record texts, md5 pin, DB numbers in the docs

**Wave 9** *(blocked on Wave 8 completion)*

- [x] 108.1-17-PLAN.md — phase gate: suite/ruff/mypy, hosegen- and shiftpred-blocked sweeps, `ailsa check` both hosts, parity without waivers, push-range dry run

**Wave 10** *(final: owner actions)*

- [x] 108.1-18-PLAN.md — owner uploads Zenodo dataset and figshare version 5 (human action); API checks, download pin, DOI into docs, real download, final gate and parity, push range ready

### Phase 108.2: Fresh COCONUT export as structure source (INSERTED)

**Goal:** The reference DB's COCONUT part is rebuilt from a fresh export of the current COCONUT instead of the old COCONUT v5 structures (read so far from the file distributed with the shift dataset doi:10.5281/zenodo.6561449; v5 had many structure problems): the export's format, licence and identifiers (`CNP…`) are clarified; **before prediction the export is cleaned: every structure flagged as not a natural product in the existing COCONUT GitHub issues (Steinbeck-Lab/coconut, e.g. the `curation`/`data curation` issues on synthetic compounds, pesticides, biocides, industrial chemicals, SCHEMBL-annotated entries, revocations — open and closed) is removed, with the removal list (CNP id, issue number, reason) kept as a documented artefact** (owner, 2026-12-06); shiftpred 1.2.0 predictions are recomputed on Draco with the existing pipeline, the DB is rebuilt (compounds, shifts, HOSE and bond-pair statistics), the measurements that depend on the DB (dereplication, detection statistics) are redone, and figshare version 6 and version 2.0 of the Zenodo shift dataset are published (owner uploads last). Inserted 2026-12-06 on the owner's proposal.
**Requirements**: COCO-01, COCO-02, COCO-03, COCO-04, COCO-05
**Depends on:** Phase 108.1
**Plans:** 20/20 plans complete

Plans:
**Wave 1**

- [x] 108.2-01-PLAN.md — cleaning script part 1: SQL-dump reader (all statuses, whole-file sha256), damaged-structure check, aligned .smi/SDF source writer
- [x] 108.2-02-PLAN.md — merge carries the dump SMILES/InChIKey and takes the structure-source line; SMILES-route job files; local per-part prediction driver
- [x] 108.2-03-PLAN.md — DB code: `coconut_removed` table, COCONUT compound replacement on a copy, `ailsa database import-coconut`, provenance keys, identity lookup order
- [x] 108.2-04-PLAN.md — host tooling: hose part run checks, local hose-part driver, tracked full-DB check script

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 108.2-05-PLAN.md — cleaning script part 2: issue snapshot, locked removal lists, constitution expansion, dispositions, issue inventory, `build` subcommand

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 108.2-06-PLAN.md — Sheldon: issue snapshot frozen, removal list and structure check on the December 2026 dump, counts verified, source files, Ponder copies; public method and count table

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 108.2-07-PLAN.md — Sheldon: accurate-tier env check, smoke prediction and merge, SMILES-route positive control, full prediction and merge started

**Wave 5** *(runs while the prediction computes)*

- [x] 108.2-08-PLAN.md — removal list in the Zenodo export; local lost-answer audit

**Wave 6**

- [x] 108.2-09-PLAN.md — Sheldon: v6 build stage on a copy (compounds, removal table, shifts, bond pairs, checks); both hose_stats variants started

**Wave 7** *(runs while the hose parts compute)*

- [x] 108.2-10-PLAN.md — credit module with check and one-command licence switch; new credit and history in docs, deck and record metadata; outside-face check extended

**Wave 8**

- [x] 108.2-11-PLAN.md — Sheldon: hose merge and install, detection statistics, pre-stated variant decision, final v6 file and backup; HOSE ranking arms started (day-long, holds nothing up)

**Wave 9**

- [x] 108.2-12-PLAN.md — Sheldon: dereplication v5 vs v6, moved environments, HOSE error, stereo families, compound lists; copies to vitus

**Wave 10**

- [x] 108.2-13-PLAN.md — local grading, lost-answer audit, removal hits, measurement report, regression todos
- [x] 108.2-14-PLAN.md — version-6 DB live on Sheldon (by copy) and vitus; figshare zip staged; parity DB fields

**Wave 11**

- [x] 108.2-15-PLAN.md — Zenodo 2.0 package and figshare version-6 texts in both licence wordings; md5 pin; record metadata

**Wave 12**

- [x] 108.2-16-PLAN.md — DB numbers in docs and deck; skill credit and counts (hash list regenerated); download help

**Wave 13**

- [x] 108.2-17-PLAN.md — phase gate: suite/ruff/mypy, blocked-module sweeps, checks on both hosts, parity without waivers, artefact-DB consistency, push-range dry run

**Wave 14** *(108.2-20 runs while 108.2-18 waits on the HOSE arm)*

- [x] 108.2-18-PLAN.md — HOSE ranking arms graded locally; measurement report and BENCHMARK.md completed
- [x] 108.2-20-PLAN.md — gap closure after the code review: removal list for both sibling policies, rebuild with the owner's choice (D-17), dereplication/detection/audit re-measured, live swap, packages, pin and counts regenerated

**Wave 15** *(final: owner actions)*

- [x] 108.2-19-PLAN.md — owner: licence wording, Zenodo 2.0 and figshare version 6 uploads, push decision; then licence switch if needed, API checks, download pointer, DOI, real download, final gate and parity, push range ready

#### Phase 109: Rework the CASE workflow

**Goal**: The skill describes and runs the designed team workflow on the route chosen in Phase 107, using the toolchain as repaired in Phase 108.
**Depends on**: Phases 107 and 108
**Requirements**: FLOW-01, FLOW-02, FLOW-03
**Success Criteria** (what must be TRUE):

  1. The coordinator and the specialists coordinate along the Phase 107 route, with the direct channels (LSD engineer ↔ devil's advocate review loop, requests to the NMR chemist) as a described, logged part of the workflow, and gates that can be enforced technically are enforced by hooks or scripts.
  2. The skill's use of statistical detection and fragment search matches what Phase 108 delivered.
  3. Every rule kept from the old skill states the failure it prevents in one sentence; rules without evidence are removed or marked for measurement.

**Plans**: 35 plans (21 + 14 gap closure)

Plans:
**Wave 1**

- [x] 109-01-PLAN.md — gate core (`gates.py`: frontier switch, caller role, approval and verdict lookups, fail open, exit 3); coordinator gate and alternate solver entries at the dispatcher; gate lines in the progress log
- [x] 109-02-PLAN.md — rank-1/rank-2 margin in both ranking outputs and the recorded ranking
- [x] 109-03-PLAN.md — `ailsa check --require-accurate`, parity proves the accurate tier loads; torch 2.15.0 on vitus and Sheldon; cross-host agreement; BENCHMARK.md
- [x] 109-04-PLAN.md — COCONUT atom-index base converted at read time (invariant test); fragment DB measured with a positive control; rebuild started on Sheldon if damaged
- [x] 109-05-PLAN.md — team driver findings WR-01..WR-06 and stop wait, test first; runner fence names gate refusals
- [x] 109-06-PLAN.md — private, seeded test-set draw outside the evaluation sample (3 spike, 1 small, 4 large, 1 smoke)
- [x] 109-07-PLAN.md — rule inventory method and tooling; diagnostic file group through the evidence rule; skill 0.3.0

**Wave 2**

- [x] 109-08-PLAN.md — solver gate in `ailsa lsd run`; `ailsa lsd validate --approve` records the devil's advocate's content-bound approval
- [x] 109-09-PLAN.md — final-checks gate in `ailsa run finalize`; `ailsa run gate identity|coverage`; silent-DA rule with evidence and caveat
- [x] 109-10-PLAN.md — LSD references: fragment search as delivered (failure branch), accurate-tier ranking, review step; evidence rule

**Wave 3**

- [x] 109-11-PLAN.md — mechanics: channels, gate decisions, `--flow` criteria; gates in docs/RUN-RECORD.md
- [x] 109-12-PLAN.md — coordinator command on the Phase 107 route: named spawns, two direct channels, gates, accurate-tier prerequisite, Margin field; evidence rule

**Wave 4**

- [x] 109-13-PLAN.md — coordinator gates, loop patterns and record notes: verdict recording, silent DA, 4-ppm trigger removed, review-loop pattern; evidence rule

**Wave 5**

- [x] 109-14-PLAN.md — run loop without task tools or verdict relay; accurate-tier ranking directive; review-loop advisory; evidence rule

**Wave 6**

- [x] 109-15-PLAN.md — LSD engineer and devil's advocate: direct review loop with recorded approval, G-IDENT recording, re-analysis channel; evidence rule

**Wave 7**

- [x] 109-16-PLAN.md — devil's advocate check references end in a recorded approval; evidence rule

**Wave 8**

- [x] 109-17-PLAN.md — analyst judges by posterior, margin and support on the accurate tier (MAE tiers removed, near ties reported); chemist follows delivered detection; evidence rule

**Wave 9**

- [x] 109-18-PLAN.md — remaining commands; loss audit clean; rule inventory complete; skill-wide sweep; docs/SKILLS.md

**Wave 10**

- [x] 109-19-PLAN.md — Sheldon: code and skill, full suite; fragment DB finished, backed up and installed on both hosts; accurate check and parity without waivers

**Wave 11**

- [x] 109-20-PLAN.md — smoke run and the single test round (8 runs, team route, 50 % ceiling, Opus), judged by `--gate --flow`; mechanics report

**Gap closure after the first test round (4 of 8 passed; D-13, D-14, D-15, code review)**

**Wave 12**

- [x] 109-22-PLAN.md — gate readers fixed test-first (CR-01 refused attempts never count, CR-02 approval survives a run, WR-01, WR-02, WR-03 argued with a guard test)
- [x] 109-23-PLAN.md — `da_results_copied` redefined on recorded review results (D-14), test first
- [x] 109-24-PLAN.md — driver nudge text without "do the step yourself"; WR-04, IN-01, IN-02

**Wave 13**

- [x] 109-25-PLAN.md — `ailsa lsd wait` (bounded, read-only), pid in `solver.started`, start line on stderr

**Wave 14**

- [x] 109-26-PLAN.md — every review recorded (role, unreadable verdict); RUN-RECORD.md gate semantics and wait command

**Wave 15**

- [x] 109-27-PLAN.md — D-14 skill texts: recurring objections read from the record; skill 0.3.1

**Wave 16**

- [x] 109-28-PLAN.md — D-13 skill texts: engineer stays in its turn until its solver finished (wait command), stall recovery by message

**Wave 17**

- [x] 109-29-PLAN.md — Sheldon: bundle, skill, full suite, ruff, mypy; replay of the new copy criterion on round 1 as positive control

**Wave 18**

- [x] 109-30-PLAN.md — smoke run and the second test round on the same 8 datasets (4-hour limit, D-15), `--gate --flow`; 109-TEST-ROUND-2.md

**Gap closure after the second test round (6 of 8; D-16 time budget)**

**Wave 19**

- [x] 109-31-PLAN.md — time-budget reader, test first: `ailsa run budget` and the budget line in `ailsa run status` (limit from the launcher's record, reserve 1260 s and closing time 720 s from measured closing tails)

**Wave 20**

- [x] 109-32-PLAN.md — skill 0.3.2: coordinator reads the budget on every wake, starts no iteration in the reserve, declares the best result or closes the run before the limit; engineer keeps solver rounds inside the budget; rule rows
- [x] 109-33-PLAN.md — mechanics reports the termination reason and the time-budget position (no new gate criterion; inconclusive closes decided); RUN-RECORD.md

**Wave 21**

- [x] 109-34-PLAN.md — Sheldon: bundle, skill, touched tests, full suite, ruff, mypy; positive controls on the round-2 records (budget readout, gate replay unchanged, reserve basis re-measured)

**Wave 22**

- [x] 109-35-PLAN.md — proof run: one large dataset of round 2 with a 30-minute limit, team route, `--gate --flow`; 109-PROOF-RUN.md

**Wave 23** *(final: owner actions)*

- [x] 109-21-PLAN.md — folded todos closed; push-range scans; owner decision on the push (both rounds plus the proof run, acceptance per D-16)

#### Phase 110: Comparison run

**Goal**: It is known, with data, whether the reworked skill (full system) is good, meaning not worse than the old configuration on the evaluation sample within run-to-run noise.
**Depends on**: Phase 109
**Requirements**: MEAS-01, MEAS-02
**Success Criteria** (what must be TRUE):

  1. The new skill, full system, has run twice on the 25-dataset evaluation sample (50 runs, team route, 3-hour limit per run) and is compared per dataset at rank 1 and top 10 with the old configuration's results on the same datasets, with run-to-run variation stated from the two passes. It counts as good if it is not worse than the old configuration within run-to-run noise: at least 20 rank-1 hits in the 50 runs (a mean of at least 10 of 25, against 12 of 25 for the old configuration; noise margin 2 to 3 datasets).
  2. Ablation arms (no team, no statistics): not chosen (owner decision 2026-12-09). Whether the paper needs them is decided after the result; they would run as their own phase.
  3. Every dataset lost against the old result and every run without a result is analysed, the removal list of Phase 109 first; aggregate results without dataset names are in docs/BENCHMARK.md; the push of the public repository waits for the owner's yes.

**Plans**: 8 plans

Plans:
**Wave 1**

- [x] 110-01-PLAN.md — roadmap and MEAS-02 wording; report skeleton with conditions and decision rules fixed before the runs; private orders, labels, leak check, infrastructure classifier and statistics script (self-tested)

**Wave 2**

- [x] 110-02-PLAN.md — pre-flight (measured commit, skill checksum, datasets, parity) and one smoke run outside the sample under the full conditions, gated and grader-checked (inline)

**Wave 3**

- [x] 110-03-PLAN.md — pass 1: 25 runs, team route, 10 800 s, 50 % ceiling; infrastructure re-runs once; gate, cleanup, Ponder backup (inline)

**Wave 4**

- [x] 110-04-PLAN.md — pass 2 under identical conditions, own order; same close-out (inline)

**Wave 5**

- [x] 110-05-PLAN.md — grading of both passes on vitus; bar, pairs, sign tests, strata, mechanics aggregates; private per-dataset table

**Wave 6**

- [x] 110-06-PLAN.md — analysis of every lost dataset and every run without a result, removed rules of Phase 109 first (private; aggregate reasons)

**Wave 7**

- [x] 110-07-PLAN.md — 110-COMPARISON.md, docs/BENCHMARK.md section (aggregates only), paper-lane note

**Wave 8** *(final: owner action)*

- [x] 110-08-PLAN.md — independent push-range scan; owner decision on the push

#### Phase 111: Repository and hosts

**Goal**: Every place the project physically lives — GitHub, the local Mac folder, the compute host's checkout, the LaunchAgent and the planning documents — carries the new name, with the historical record left untouched.
**Depends on**: Phase 110 (host paths must not move while comparison runs read from them).
**Requirements**: REPO-01, REPO-02, REPO-03, REPO-04, PKG-01 (PyPI half)
**Success Criteria** (what must be TRUE):

  1. The GitHub repository is `steinbeck/ailsa`; the old `steinbeck/lucy-ng` URL redirects; the remotes of the local clone and of the compute host's checkout point at the new name. *(GitHub rename and local remote done early on 2026-10-14 during Phase 105; the compute host's remote remains.)*
  2. The local working copy lives at `~/Dropbox/develop/ailsa`; the auto-memory directory is moved with it so the next session starts with its memory; every absolute path on the Mac (LaunchAgent, symlinks, scripts) is updated.
  3. `.planning/PROJECT.md`, `STATE.md`, `ROADMAP.md`, `MEMORY.md` and the CASE identity/UAT files speak the new name; `.planning/phases/` history, `milestones/`, git history and the compute host's result directories are untouched.
  4. A release tag `v11.0` marks the first release under the new name, with a changelog entry; the deferred PyPI upload of 0.1.0 follows.

**Plans**: 11 plans in 11 waves (planned 2026-12-15, revised the same day: strictly one plan at a time, because all plans share one worktree and the editable install makes every source edit live; owner actions in waves 9-10, the folder move last)

Plans:
**Wave 1**

- [x] 111-01-PLAN.md — watchdog on the new compute-host checkout, `--remote-repo` fallback option, halt instead of relaunching a case a third time (test-first)

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 111-02-PLAN.md — formula file found in any capitalisation by the batch check and both runners (test-first)

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 111-03-PLAN.md — `lucy` command removed, project URLs added, trial build passes `twine check --strict` (test-first)

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 111-04-PLAN.md — planning documents and local identity/UAT files speak the new name; REPO-04 wording per D-08; quick command extended; todo closed

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 111-05-PLAN.md — first the request to the shiftprediction lane to put shiftpred 1.2.0 on PyPI; then compute host: fresh clone at `/mnt/raid_drive/chris/ailsa`, staging branch at the SHA recorded just before the push, replayed venv, DB links, full gate (inline)

**Wave 6** *(blocked on Wave 5 completion)*

- [x] 111-06-PLAN.md — switch the compute host's run chain with written rollback, parity without waivers, DEMO1 proof run graded on vitus, private demo README updated (inline)

**Wave 7** *(blocked on Wave 6's last commit)*

- [x] 111-07-PLAN.md — deck to the corrected figures and the current test count; root CHANGELOG.md, release-page text, CLAUDE.md build/changelog paths

**Wave 8** *(blocked on Wave 7 completion)*

- [x] 111-08-PLAN.md — release commit fixed; wheel and sdist built from its export, inspected, scanned, README checked, clean install on the compute host; offline-equivalent checks instead of TestPyPI (inline)

**Wave 9** *(owner action)*

- [x] 111-09-PLAN.md — independent push-range scan; one owner message (publish with tags and release page; PyPI, with a paste-ready text for the shiftprediction lane if shiftpred is not yet on PyPI); on yes: push, tags v11.0 + v0.1.0, release page, compute host onto origin/master (inline)

**Wave 10** *(owner action)*

- [x] 111-10-PLAN.md — PyPI upload behind a precondition gate (shiftpred 1.2.0 on PyPI, PyPI-only install), or a recorded deferral (inline)

**Wave 11** *(final: the lane moves itself)*

- [x] 111-11-PLAN.md — LaunchAgent removed, other lanes informed, memory and handover carried over, then folder rename with bridge, re-install, re-link, checks, final message prepared; phase verification, close and the orchestrator's post-steps follow in the same session (inline)

### Progress

| Phase | Plans Complete | Status | Completed |
|-------|-----------------|--------|-----------|
| 104. Package and CLI | 6/6 | Complete    | 2026-10-03 |
| 105. Documentation and outside face | 10/10 | Complete   | 2026-10-14 |
| 106. Freeze, rename and restructure the skill | 15/15 | Complete | 2026-11-27 |
| 106.2. Frontier skill writes the run record | 12/12 | Complete | 2026-11-28 |
| 107. Evaluation bench and team-mode spike | 10/10 | Complete    | 2026-11-29 |
| 108. Foundation | 11/11 | Complete    | 2026-12-01 |
| 109. Rework the CASE workflow | 35/35 | Complete    | 2026-12-09 |
| 110. Comparison run | 8/8 | Complete    | 2026-12-15 |
| 111. Repository and hosts | 11/11 | Complete    | 2026-12-15 |
