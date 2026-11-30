---
phase: 108-foundation
verified: 2026-11-30T12:00:00Z
status: gaps_found
score: 5/6 requirements fully verified pre-upload (FOUND-01 partly blocked on upload; FOUND-04 and FOUND-06 each carry one small residual gap)
overrides_applied: 0
gaps:
  - truth: "FOUND-06: sanitisation fails loudly if a known compound name remains anywhere in the dataset"
    status: partial
    reason: "Review item IN-08 is untouched. No Unicode normalisation: a name typed in NFC does not match NFD file names or text (macOS file names are NFD, vitus and the laptop are Macs). UTF-32 is not scanned. On Linux shutil.copy2 copies user xattrs into the sanitised copy and the scanner never reads them. Each of these is a silent pass, which is the failure FOUND-06 exists to prevent."
    artifacts:
      - path: "src/ailsa/sanitise/tokens.py"
        issue: "no NFC/NFD normalisation of tokens, decoded text or path names"
      - path: "src/ailsa/sanitise/redact.py"
        issue: "copy2 carries xattrs into the copy; xattrs never scanned"
    missing:
      - "NFC-normalise tokens, decoded text and path names before matching (names with diacritics only)"
      - "Use copyfile plus utime instead of copy2, or scan xattrs"
      - "Or state the limits explicitly in the skill text / report as 'not checked' so the check is not silent"
  - truth: "FOUND-04: the prerequisite check stops with a clear message if a capability is missing"
    status: partial
    reason: "Review item IN-02 is untouched. status.md prints <stderr> for exit 2, but after a probe failure the detail is on stdout in the JSON and stderr is empty. Neither status.md nor case.md covers 'ailsa not found' (shell exit 127), the first thing that goes wrong on a host without the CLI. Text mode of ailsa check prints fix lines only for fail, not warn."
    artifacts:
      - path: "src/ailsa/skills/ailsa/commands/status.md"
        issue: "line ~38: wrong source for the message on exit 2; no exit-127 line"
      - path: "src/ailsa/skills/ailsa/commands/case.md"
        issue: "lines ~116-120: no exit-127 branch"
    missing:
      - "Say 'the detail of the failed checks (or stderr if there is no JSON)'"
      - "Add a line for exit 127 (CLI not installed / not on PATH) in both files; regenerate tests/skill_files.sha256 and add a CHANGELOG line"
deferred: []
human_verification:
  - test: "Publish version 4 of figshare item 31073554 (zip from ~/Dropbox/AILSA-figshare-v4-2026-11-29/, text from VERSION-TEXT.md)"
    expected: "Item shows version 4 with ailsa-derep.db.zip, md5 3761196282634119922ac6790dc6556c"
    why_human: "No token stored; browser upload by the owner (D-03)"
---

# Phase 108: Foundation, pre-upload verification

**Goal:** Every tool the skill relies on works on every host it runs on, and failures are loud.
**Pass:** pre-upload. SUMMARY claims were not taken as evidence; code, tests and host JSON were re-read and re-run.

## What I verified myself

| Check | Result |
|-------|--------|
| HEAD `eb6e143`/`3f0d6a6`, working tree clean except an unrelated untracked research folder | ok |
| `tests/test_sanitise.py`, `test_lsd_validate.py`, `test_cli_check.py` | 177 passed |
| `tests/test_detection_hhb.py`, `test_cli_database.py`, `test_fragment_searcher.py`, `test_cli_bond_pairs.py` | 85 passed |
| Sheldon checkout head | `eb6e143`, clean |
| Sheldon DB (`~/.lucy/ailsa-derep.db` -> raid, via symlink) | 928,443 compounds, `bond_pair_stats` 37,506 rows |
| Sheldon fragment DB (`~/.local/share/ailsa/...` symlink) | present, readable |
| Live on Sheldon from `/tmp`: `detect hhb C10H14O2`, `detect hybridisation 130.5`, `detect neighbours 170` | all `has_data: true`, real counts (276 compounds; 836,244 observations) |
| `ailsa check` JSON, Sheldon no-env, Sheldon with env vars, vitus | all exit 0, every check ok, only warn is nmrpipe; LSD 3.5.3 on both, outlsd executed |
| Parity (no waive) `parity-108-pregate2.json` | `fail: []`, `waived: []`, `probe_error: null`, rc 0; only WARN is empty `operation_checkpoint` |
| `case.md` first step and `status.md` call `ailsa check --format json` | yes |
| Upload package: zip md5 matches CHECKSUMS.txt and `DATABASE_MD5` in `cli/database.py` | `3761196282634119922ac6790dc6556c` on all three |
| Public item before upload | version 3, only `lucy-ng-derep.db.zip` (evidence file `figshare-api-before.json`) |
| No TBD/FIXME/XXX debt markers in files touched by the phase | only an `XXXX` InChIKey format example, false positive |

## Requirements

| ID | Status | Evidence |
|----|--------|----------|
| FOUND-01 | Satisfied except the publication step (blocked) | Sheldon DB current schema with populated detection table, detection commands return data live; public file proven version 3 / outdated; package prepared. Re-upload pending (see below). |
| FOUND-02 | Satisfied | `detect hhb` reports no data on a missing/empty table (`tests/test_detection_hhb.py`, passes). |
| FOUND-03 | Satisfied | Fragment DB on Sheldon, used by `fragment search`; guarded by heavy-atom bound, formula parsed strictly (CR-04). |
| FOUND-04 | Satisfied with one residual gap | Probe covers LSD (executed), outlsd (executed), RDKit, DB schema and data, fragment DB, skill install; exit codes 0/1/2. Residual: IN-02 above. |
| FOUND-05 | Satisfied | `ailsa lsd validate` replaces the shell snippets; no snippet commands left in the devil's-advocate agent; review fixes CR-03, WR-03, WR-04, IN-01 in with tests. |
| FOUND-06 | Satisfied with one residual gap | `ailsa sanitise run/check`; decodes zip/PDF/PNG, directory names, ancestors, symlinked roots, structure files; undecodable content fails as `not checkable`. Residual: IN-08 above. |

All six IDs appear in plan frontmatter (01: 01,02; 02: 03; 03: 05; 04: 06; 05/06: 04; 08/09: 01,03; 10: 01) and in REQUIREMENTS.md. No orphans. Note: REQUIREMENTS.md already shows FOUND-01 as `[x]`; it is not true until version 4 is published. Reset or leave to the finishing executor.

## Gates

Pre-gate 2 on Sheldon at `eb6e143`: pytest 2920 passed / 27 skipped / 0 failed, ruff 267 (limit 268), mypy 121 in 33 files (limit 121), finding lists identical to the previous run. Whole-suite sweep with hosegen blocked: 0 failed. I did not re-run these (too long for this machine); I read the pre-gate record and the host JSON only.

## Warnings (not counted as gaps)

- **WR-01 skipped on purpose (owner decision D-02):** a fragment of n-1 heavy atoms is still returned; `heavy_atom_fraction` is shown, nothing limits it. The owner decided a cap will come from Phase 110 data. Blind-run validity until then rests on the agents reading the fraction.
- **Plain non-interactive `ssh sheldon` has no LSD on PATH** (export sits in `.bashrc`, interactive only; `which LSD` printed nothing). `ailsa check` fails loudly there, by design and recorded in 108-08. Real runs set PATH. Any driver script that does not must set it.
- **IN-03, IN-04, IN-06, IN-07 open (low):** the data probe scans all `hose_stats` rows in exactly the failure case (all counts zero; docstring promises bounded probes); a failed md5 leaves the ~830 MB archive and the GET has no timeout; small inconsistencies; `lsd validate` reads the file twice.
- **mypy** per file cannot run in the pinned vitus venv; counts rely on Sheldon (121 = limit, no headroom).
- Skill-text changes need a fresh Claude Code session to load; the installed skill on all three hosts matches the package (check says ok on both hosts tested; the laptop is not tested).

## Blocked on owner upload (not gaps)

1. Publish version 4 of the figshare item (human action).
2. Set `DATABASE_URL` and `DATABASE_SIZE_MB` in `src/ailsa/cli/database.py` (now `files/61078393`, 830) to the new file; until then `ailsa database download` fails loudly on the md5 mismatch, as intended.
3. Real download on Sheldon (or vitus) verifying md5 and that detection data come with it.
4. Final gate and parity run (`parity-108-final.json`) on the final commit.
5. Plan 10 SUMMARY, plan 11 SUMMARY, STATE/ROADMAP updates, and the `[x]` for FOUND-01 made true.

## Gaps summary

Two small residual gaps, both unfixed review items that touch the phase's "failures are loud" wording: IN-08 (sanitise check silently passes names in NFD form, UTF-32 text and xattrs) and IN-02 (no message for a missing `ailsa` CLI, wrong stream named for exit 2). Everything else claimed in plans 01-09 and the pre-gates holds up against code and host evidence.

---

_Verified: 2026-11-30_
_Verifier: Claude (gsd-verifier)_
