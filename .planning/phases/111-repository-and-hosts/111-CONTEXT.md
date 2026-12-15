# Phase 111: Repository and hosts - Context

**Gathered:** 2026-12-15
**Status:** Ready for planning

<domain>
## Phase Boundary

Every place the project physically lives carries the name `ailsa`, with the historical record left untouched, and the
first release under that name is published:

- **Already done (2026-10-14):** GitHub repository renamed to `steinbeck/ailsa` (old URL redirects); the local clone's
  remote points at it.
- **This phase:** the compute host's checkout (fresh clone under the new name, remote on the new URL); the Mac working
  copy moves to `~/Dropbox/develop/ailsa` with its auto-memory, skill links, Python environment and LaunchAgent
  situation resolved; the planning documents and memory index speak the new name; tags `v11.0` and `v0.1.0`, a GitHub
  release page and a new `CHANGELOG.md`; finally the deferred PyPI upload of `ailsa` 0.1.0.
- **Untouched:** `.planning/phases/` history, `.planning/milestones/`, git history, the compute host's result and run
  directories (`ailsa-106.1` … `ailsa-110`, `ailsa-demo`, `case-uat-results`), backups on the second compute host, and
  the private data folder names (e.g. `active-lucy-ng-testprojects` keeps its name).

Requirements: REPO-01, REPO-02, REPO-03, REPO-04, and the PyPI half of PKG-01.

</domain>

<decisions>
## Implementation Decisions

### Mac working copy and this lane
- **D-01:** **Temporary bridge.** After the move, `~/Dropbox/develop/lucy-ng` stays as a symlink to
  `~/Dropbox/develop/ailsa`, so the ~60 references in other lanes (paper, faulon-ng, shiftprediction, Session-Manager
  lane definitions) and the skill symlinks on the laptop keep working. The bridge is removed later, only with the
  owner's yes (deferred, not in this phase).
- **D-02:** **The lane moves itself, last.** Before the move the lane copies its auto-memory
  (`~/.claude/projects/-Users-steinbeck-Dropbox-develop-lucy-ng/memory/`) to the key the new folder will get
  (`-Users-steinbeck-Dropbox-develop-ailsa`), re-points the skill/agent symlinks (`ailsa skill install ailsa
  --target claude --link` from the new path), re-installs the editable package in `~/.venvs/ailsa-pinned` from the new
  path, and writes a handover (STATE.md block + `/uebergabe`-style note). The folder rename (plus creating the D-01
  symlink) is the lane's very last action of the phase; Christoph then restarts the lane in `~/Dropbox/develop/ailsa`.
  The old auto-memory directory is copied, not moved, and stays as a backup until the owner agrees to delete it.
- **D-03:** **Other lanes update their own files.** The lane sends each affected lane (paper, faulon-ng,
  shiftprediction, the Herdr admin lane for the Session-Manager lane definitions) a message with the old and new path
  and the list of its affected files. No edits inside other lanes' folders. Paper lane gets its message as a file in
  `~/Dropbox/develop/ailsa-paper/.planning/` ending with the line `END` (established convention).
- **D-04:** **Delete the obsolete LaunchAgent** `~/Library/LaunchAgents/de.doktor-steinbeck.lucyng-uat-watchdog.plist`
  on vitus (not loaded; it starts the September Opus-5 re-run script). Owner gave the yes in this discussion; check it
  is still unloaded before deleting. Its log `~/Library/Logs/lucyng-uat-watchdog.log` may stay.

### Compute host checkout
- **D-05:** **Fresh clone** at `/mnt/raid_drive/chris/ailsa` with remote `https://github.com/steinbeck/ailsa.git`, a new
  `.venv` built from the same pinned package list as vitus, `data/reference/` pointing at the shared database
  directory (the old checkout's `ailsa-derep.db` is already a symlink into `/mnt/raid_drive/chris/ailsa-db/`), and
  the fragment DB wherever the current run chain finds it. The old checkout `/mnt/raid_drive/chris/lucy-ng` stays
  untouched as a fallback until the owner agrees to delete it. This also settles the open decision about the stale
  `lucy_ng` package remnant in the old checkout's venv: the remnant retires with the old checkout.
- **D-06:** **Switch immediately, not after the group-meeting demo.** The owner chose not to wait for the live demo on
  Wed 2026-12-16. Consequence for planning: the old checkout stays intact as the demo fallback, and the demo's run
  instructions (private README in the demo data folder) are updated to the new paths once the proof run (D-07) passes.
- **D-07:** **Proof = parity check + one short real CASE run.** `ailsa parity check` vitus vs. the new checkout
  (no waivers), then one real run through the watchdog with the new remote path (~15 min, ~1 % quota), graded on vitus.
  The run uses the group-meeting demo dataset (DEMO1, blind copy already on the compute host), so the exact chain
  shown live on Wednesday has run once on the new paths. Answer keys stay on vitus.

### Release: tags, notes, GitHub
- **D-08:** **Neutral release note, no old name.** "First release under the name AILSA" and what it contains. The old
  name `lucy-ng` and the Lucy lineage appear in no outward-facing text (continues the Phase 105 line: D-01/D-02/D-03
  there). This resolves the Phase 105 deferred note that REPO-04's "changelog entry explaining the rename" conflicted
  with that line: the entry marks the first release under the name, without explaining the old one.
- **D-09:** **Two tags on the same commit:** `v11.0` (continues the milestone tag series v9.0 … v10.1 in the public
  repo) and `v0.1.0` (matches the PyPI version). Annotated tags.
- **D-10:** **GitHub release page + new root `CHANGELOG.md`.** The release page carries the release note; `CHANGELOG.md`
  starts the version history with 0.1.0 / v11.0. (The skill keeps its own `src/ailsa/skills/ailsa/references/CHANGELOG.md`.)
- **D-11:** **No Zenodo software DOI now.** Switch on the GitHub–Zenodo archive with the release that accompanies the
  paper submission (deferred).

### PyPI
- **D-12:** **PyPI upload in this phase, as the last step.** First upload to TestPyPI and check the rendered page and a
  clean install there; the real upload only after the owner's explicit yes. A PyPI version number can never be reused,
  and the page shows the README frozen at upload time, so every command and link in README must work on PyPI
  (Phase 105 D-05).
- **D-13:** **The lane uploads, after the yes,** with the PyPI credential already stored on vitus. First check that the
  credential is still valid and scoped for the project `ailsa`; if not, ask the owner for a new token. Upload with
  explicit file names (no globs), then verify `pip install ailsa` gives 0.1.0 in a fresh environment on a compute host.
- **D-14:** **Remove the deprecated `lucy` console script before the upload.** No script or skill of ours calls it any
  more (checked 2026-12-15); the first public package must not install a command under the old name. Remove the
  `pyproject.toml` entry point, `lucy_deprecated` / `LUCY_DEPRECATION_MESSAGE` in `src/ailsa/cli/main.py`, and
  replace `tests/test_cli_deprecated_alias.py` with a test that no `lucy` entry point is registered. The silent legacy
  database fallbacks (old DB filename, old checkout directory name in `DatabaseFinder`) stay (Phase 105 D-03).

### Order and owner actions
- **D-15:** Everything needing the owner comes in the final wave (standing rule): push of all unpushed commits
  (including the three Phase 110 close-out commits already waiting), push of the two tags, the GitHub release page, the
  real PyPI upload. The folder rename (D-02) comes after these, as the lane's last action. Deleting the old compute-host
  checkout, the old auto-memory directory and the bridge symlink is not part of this phase.

### Owner answers after planning (2026-12-15)
- **D-16 (install route):** **shiftpred 1.2.0 goes on PyPI first, then ailsa 0.1.0.** `shiftpred==1.2.0` is a hard
  dependency that is not on PyPI (installed from the git tag via `[tool.uv.sources]`); uploading ailsa before it would
  produce a package that `pip install ailsa` cannot install. shiftpred belongs to the separate shiftprediction lane:
  this lane asks that lane (message) to publish shiftpred 1.2.0 on PyPI; it does not edit or upload that repository
  itself unless the owner says so. If shiftpred is not resolvable from pypi.org when the PyPI plan runs, the ailsa upload
  is recorded as deferred (with the next step), not forced.
- **D-17 (test instance):** **No TestPyPI.** There is no TestPyPI account or token and the owner chose not to create
  one. D-12's TestPyPI step is replaced by the offline-equivalent checks: `twine check --strict`, README rendering with
  `readme_renderer` (the renderer PyPI uses), a check of every README link and anchor, and a clean-venv install of the
  built wheel on the compute host with dependencies from the real PyPI. The real upload still needs the owner's yes.

### Claude's Discretion
- Exact wording of the release note and `CHANGELOG.md` (within D-08).
- Renaming inside planning files (REPO-03): titles and project name in `.planning/PROJECT.md`, `STATE.md`, `ROADMAP.md`,
  `.planning/config.json` (`"project": "lucy-ng"`), the memory index `MEMORY.md`, and the local, git-ignored CASE
  identity/UAT files (`.planning/CASE-DATASET-IDENTITIES.md`, `.planning/CASE-UAT-LOG.md`). Historical statements stay as
  written; only current-state names change.
- Whether the fresh compute-host checkout is built with `scripts/bootstrap_case_host.sh` / `docs/SERVER_BOOTSTRAP.md`
  (preferred if they fit; it doubles as a test of the documented setup) or by hand.
- How unpushed local commits reach the compute host's new checkout before the public push (e.g. a git bundle or a
  push over ssh to a side branch). Constraint: no public push before the owner's yes, and the checkout's `origin`
  must end on `https://github.com/steinbeck/ailsa.git`.
- Which other tracked files still name the old compute-host path and must change: `scripts/uat_watchdog.py:51`
  (`REMOTE_REPO`), the `_KEEP` patterns in `tests/test_benchmark_scripts.py`, `tests/test_database_finder.py`,
  `.planning/.continue-here.md`, `.planning/research/ARCHITECTURE.md`.

### Folded Todos
- **Watchdog relaunch loop on a skipped case; case-sensitive formula file name**
  (`.planning/todos/pending/2026-12-15-watchdog-relaunch-loop-on-skipped-case.md`). In the demo rehearsal the watchdog
  relaunched a case 122 times because the driver answered `skip(no-dataset)` for `MolecularFormula.txt` on the
  case-sensitive compute host. Fix test-first as the todo describes: watchdog halts with a `HALT:` reason after a
  repeated skip/no-folder; `has_dataset` accepts the formula file name case-insensitively. Fits here because
  `scripts/uat_watchdog.py` changes anyway (new remote path), and the proof run (D-07) exercises it. The driver-side
  fix runs on the compute host, so it must be in the new checkout before the proof run.
- **Infographic deck to the corrected benchmark figures** (STATE.md small tasks). `docs/infographics/build.py` still
  shows 180/256; source of truth `docs/BENCHMARK.md` (182/256 rank 1, 193 top 10, blind 171/242). Rebuild per
  `docs/infographics/README.md` (edit `build.py`, never `deck.html`) before the tags, so `v11.0` carries a current deck.
  No compound identities on the slides.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase scope and requirements
- `.planning/ROADMAP.md` § "Phase 111: Repository and hosts" — goal and the four success criteria
- `.planning/REQUIREMENTS.md` — REPO-01..04 and the PKG-01 note (PyPI half pending)

### Earlier rename decisions that still bind
- `.planning/phases/105-documentation-and-outside-face/105-CONTEXT.md` — D-01..D-05 (AILSA only, no Lucy lineage,
  silent legacy compatibility, final names in docs, PyPI only when every README link works) and its deferred note on
  the changelog wording
- `.planning/phases/104-package-and-cli/104-06-SUMMARY.md` — 0.1.0 artefacts, twine check, upload procedure with
  explicit file names, PyPI state (only 0.0.1 placeholder)
- `.planning/phases/104-package-and-cli/104-HUMAN-UAT.md` — the pending PyPI item

### Current state and standing rules
- `.planning/STATE.md` — "Hier weitermachen (2026-12-15)" block: open owner decisions (push; `lucy_ng` remnant),
  pitfalls (watchdog stop with SIGTERM, `~/opt/ailsa-bin` first on PATH before `ailsa parity check`, formula file name)
- `CLAUDE.md` (repo) — skill location and install command, infographic deck maintenance, database credit sentences
- `.planning/todos/pending/2026-12-15-watchdog-relaunch-loop-on-skipped-case.md` — folded todo

### Release mechanics
- `pyproject.toml` — name `ailsa`, version 0.1.0, `lucy` entry point (to remove), sdist/wheel includes
- `README.md` — PyPI long description; links must work on PyPI
- `docs/infographics/README.md` — deck rebuild procedure

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `ailsa parity check` — compares the two hosts (versions, DB checksums, LSD); proved parity without waivers in
  Phase 108; needs `~/opt/ailsa-bin` first on PATH on vitus.
- `scripts/uat_watchdog.py` — launches runs on the compute host (`--route team --chunk 1 -k 1`), quota ceiling via
  `--seven-day-max`; runs as a background process with log and pid file (no herdr pane).
- `tests/case-benchmark/grade_blind.py` — grading on vitus with `CASE_GROUNDTRUTH`.
- `ailsa skill install ailsa --target claude --link` — creates the `~/.claude/commands/ailsa` and
  `~/.claude/agents/ailsa-*.md` symlinks (currently all pointing into `~/Dropbox/develop/lucy-ng/src/ailsa/skills/`).
- `scripts/bootstrap_case_host.sh`, `docs/SERVER_BOOTSTRAP.md` — documented compute-host setup.
- Phase 110 leak check `~/Dropbox/develop/data/nmrdata/phase110-comparison/leak_check.sh` (private) — reuse its
  pattern for the pre-push scan.

### Established Patterns
- Public repo: no compound identities, no dataset-to-identity mapping, no vendor names, no private access details in
  any tracked file; scan the push range before every push.
- Owner actions last; push, tags, release page and PyPI only with an explicit yes; never `--force`.
- Subagents never push, never use `rm`, `sed -i` or `git stash`, and never tick REQUIREMENTS.md.
- Nothing longer than one minute on vitus; builds/installs that take longer run on a compute host.

### Integration Points
- `~/.venvs/ailsa-pinned/lib/python3.12/site-packages/_editable_impl_ailsa.pth` — editable install bound to the old path.
- `~/.claude/projects/-Users-steinbeck-Dropbox-develop-lucy-ng/memory/` — auto-memory keyed by the working directory.
- `DatabaseFinder` (`src/ailsa/database/finder.py`) — already accepts both checkout names (`ailsa`, `lucy-ng`).
- Old compute-host checkout: `/mnt/raid_drive/chris/lucy-ng` (remote still on the old GitHub URL, HEAD of 2026-12-09,
  `data/reference/ailsa-derep.db` → `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db`).

</code_context>

<specifics>
## Specific Ideas

- Before any upload, list the contents of the built wheel and sdist and confirm nothing from `.planning/`, `data/`,
  tests' private fixtures or answer keys is inside (sdist include list is `src/ailsa`, `README.md`, `LICENSE`,
  `pyproject.toml`).
- README on PyPI: relative links and images do not resolve there; check every link on the TestPyPI page before the
  real upload.
- The demo dataset's private README must name the new watchdog and checkout paths after the proof run.

</specifics>

<deferred>
## Deferred Ideas

- GitHub–Zenodo software DOI, switched on with the release that accompanies the paper submission (D-11).
- Trusted publishing (GitHub Actions → PyPI without a stored credential) for later releases.
- Remove the `~/Dropbox/develop/lucy-ng` bridge symlink, the old compute-host checkout and the old auto-memory directory,
  each with the owner's yes, once nothing uses them.
- Remaining silent legacy fallbacks (`~/.lucy` home directory, `LUCY_*` environment variables, old DB filename) — a
  later package release.
- Distribute the updated global CLAUDE.md template to the laptop (unrelated housekeeping).

### Reviewed Todos (not folded)
- `2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md` — chemistry defect; matched only on keywords.
- `2026-12-10-lsd2sml-seneca-spectrum-types.md` — converter for another program; unrelated to the move.
- `2026-12-13-lane-map-follow-ups.md` — cross-lane decisions pending the owner; only the path-change message (D-03)
  touches the other lanes.

</deferred>

---

*Phase: 111-repository-and-hosts*
*Context gathered: 2026-12-15*
