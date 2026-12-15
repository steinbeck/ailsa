# Phase 111: Repository and hosts - Research

**Researched:** 2026-12-15
**Domain:** repository/host rename operations, release mechanics (git tags, GitHub release, PyPI), watchdog hardening
**Confidence:** HIGH for everything inspected on vitus and Sheldon (read-only, 2026-12-15); MEDIUM for Claude Code's key derivation and Dropbox symlink behaviour (documented only by web sources)

All paths below were inspected read-only on vitus and (via `ssh sheldon`) on the compute host. Claims without a tag were observed directly in this session `[VERIFIED: local inspection]`.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Temporary bridge. After the move, `~/Dropbox/develop/lucy-ng` stays as a symlink to `~/Dropbox/develop/ailsa`, so the ~60 references in other lanes (paper, faulon-ng, shiftprediction, Session-Manager lane definitions) and the skill symlinks on the laptop keep working. The bridge is removed later, only with the owner's yes (deferred, not in this phase).
- **D-02:** The lane moves itself, last. Before the move the lane copies its auto-memory (`~/.claude/projects/-Users-steinbeck-Dropbox-develop-lucy-ng/memory/`) to the key the new folder will get (`-Users-steinbeck-Dropbox-develop-ailsa`), re-points the skill/agent symlinks (`ailsa skill install ailsa --target claude --link` from the new path), re-installs the editable package in `~/.venvs/ailsa-pinned` from the new path, and writes a handover (STATE.md block + `/uebergabe`-style note). The folder rename (plus creating the D-01 symlink) is the lane's very last action of the phase; Christoph then restarts the lane in `~/Dropbox/develop/ailsa`. The old auto-memory directory is copied, not moved, and stays as a backup until the owner agrees to delete it.
- **D-03:** Other lanes update their own files. The lane sends each affected lane (paper, faulon-ng, shiftprediction, the Herdr admin lane for the Session-Manager lane definitions) a message with the old and new path and the list of its affected files. No edits inside other lanes' folders. Paper lane gets its message as a file in `~/Dropbox/develop/ailsa-paper/.planning/` ending with the line `END` (established convention).
- **D-04:** Delete the obsolete LaunchAgent `~/Library/LaunchAgents/de.doktor-steinbeck.lucyng-uat-watchdog.plist` on vitus (not loaded; it starts the September Opus-5 re-run script). Owner gave the yes in the discussion; check it is still unloaded before deleting. Its log `~/Library/Logs/lucyng-uat-watchdog.log` may stay.
- **D-05:** Fresh clone at `/mnt/raid_drive/chris/ailsa` with remote `https://github.com/steinbeck/ailsa.git`, a new `.venv` built from the same pinned package list as vitus, `data/reference/` pointing at the shared database directory (the old checkout's `ailsa-derep.db` is already a symlink into `/mnt/raid_drive/chris/ailsa-db/`), and the fragment DB wherever the current run chain finds it. The old checkout `/mnt/raid_drive/chris/lucy-ng` stays untouched as a fallback until the owner agrees to delete it. The stale `lucy_ng` remnant in the old checkout's venv retires with the old checkout.
- **D-06:** Switch immediately, not after the group-meeting demo (Wed 2026-12-16). The old checkout stays intact as the demo fallback; the demo's run instructions (private README in the demo data folder) are updated to the new paths once the proof run (D-07) passes.
- **D-07:** Proof = parity check + one short real CASE run. `ailsa parity check` vitus vs. the new checkout (no waivers), then one real run through the watchdog with the new remote path (~15 min, ~1 % quota), graded on vitus, using the group-meeting demo dataset (DEMO1, blind copy already on the compute host). Answer keys stay on vitus.
- **D-08:** Neutral release note, no old name. "First release under the name AILSA" and what it contains. The old name `lucy-ng` and the Lucy lineage appear in no outward-facing text. The entry marks the first release under the name, without explaining the old one.
- **D-09:** Two annotated tags on the same commit: `v11.0` and `v0.1.0`.
- **D-10:** GitHub release page + new root `CHANGELOG.md` (0.1.0 / v11.0). The skill keeps its own changelog.
- **D-11:** No Zenodo software DOI now.
- **D-12:** PyPI upload in this phase, as the last step. First TestPyPI and check the rendered page and a clean install; the real upload only after the owner's explicit yes. Every command and link in README must work on PyPI.
- **D-13:** The lane uploads, after the yes, with the PyPI credential already on vitus. First check the credential is still valid and scoped for `ailsa`; if not, ask the owner for a new token. Upload with explicit file names (no globs), then verify `pip install ailsa` gives 0.1.0 in a fresh environment on a compute host.
- **D-14:** Remove the deprecated `lucy` console script before the upload: `pyproject.toml` entry point, `lucy_deprecated` / `LUCY_DEPRECATION_MESSAGE` in `src/ailsa/cli/main.py`, and replace `tests/test_cli_deprecated_alias.py` with a test that no `lucy` entry point is registered. Silent legacy database fallbacks stay.
- **D-15:** Everything needing the owner comes in the final wave: push of all unpushed commits, push of the two tags, the GitHub release page, the real PyPI upload. The folder rename (D-02) comes after these, as the lane's last action. Deleting the old compute-host checkout, the old auto-memory directory and the bridge symlink is not part of this phase.

### Claude's Discretion
- Exact wording of the release note and `CHANGELOG.md` (within D-08).
- Renaming inside planning files (REPO-03): titles and project name in `.planning/PROJECT.md`, `STATE.md`, `ROADMAP.md`, `.planning/config.json` (`"project": "lucy-ng"`), the memory index `MEMORY.md`, and the local, git-ignored CASE identity/UAT files. Historical statements stay as written; only current-state names change.
- Whether the fresh compute-host checkout is built with `scripts/bootstrap_case_host.sh` / `docs/SERVER_BOOTSTRAP.md` (preferred if they fit) or by hand.
- How unpushed local commits reach the compute host's new checkout before the public push. Constraint: no public push before the owner's yes; `origin` must end on `https://github.com/steinbeck/ailsa.git`.
- Which other tracked files still name the old compute-host path and must change: `scripts/uat_watchdog.py:51`, the `_KEEP` patterns in `tests/test_benchmark_scripts.py`, `tests/test_database_finder.py`, `.planning/.continue-here.md`, `.planning/research/ARCHITECTURE.md`.

### Deferred Ideas (OUT OF SCOPE)
- GitHub-Zenodo software DOI (D-11).
- Trusted publishing (GitHub Actions to PyPI) for later releases.
- Removing the `lucy-ng` bridge symlink, the old compute-host checkout and the old auto-memory directory (each only with the owner's yes).
- Remaining silent legacy fallbacks (`~/.lucy`, `LUCY_*` env vars, old DB filename).
- Distributing the updated global CLAUDE.md template to the laptop.
- Folded todos are IN scope: watchdog relaunch loop + case-insensitive formula file name; infographic deck figures.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| REPO-01 | GitHub repo is `steinbeck/ailsa`, old URL redirects; remotes of local clone and compute host point at the new name | Local `origin` already `git@github.com:steinbeck/ailsa.git`. Old Sheldon checkout still has the old HTTPS URL (it stays untouched, D-05); the new checkout is cloned from the new URL. Section "Compute host" |
| REPO-02 | Local working copy at `~/Dropbox/develop/ailsa`; auto-memory moved; every absolute path on the Mac updated | Section "Mac move" (memory key, venv `.pth`, skill links, LaunchAgent, bridge) |
| REPO-03 | Planning docs, MEMORY.md and CASE identity/UAT files speak the new name; history untouched | Section "Planning documents rename" (line inventory) |
| REPO-04 | Tag `v11.0` + changelog entry | Section "Release" (CONTEXT D-08 narrows the changelog to a neutral first-release entry) |
| PKG-01 (PyPI half) | `pip install ailsa` gives the real package | Section "PyPI". **Blocker found: the dependency `shiftpred==1.2.0` is not on PyPI**, so `pip install ailsa` would fail to resolve |
</phase_requirements>

## Summary

The phase is mostly operational, and the existing machinery fits well. Three findings change the plan:

1. **`pip install ailsa` cannot work as the package is declared today.** `pyproject.toml` pins `shiftpred==1.2.0`; PyPI returns 404 for `shiftpred` (checked 2026-12-15). Uploading would "succeed" but produce an uninstallable package, and TestPyPI would show the same failure. The owner has to decide how to handle this before any upload (see Open Questions, item 1). Also: `pyproject.toml` has **no `[project.urls]`**, and the existing `dist/` (built 2026-10-03) is stale (old README, no shiftpred dependency, no `skills/`, `record/`, `spectra/` packages) and must be rebuilt into a fresh folder.
2. **The `/uebergabe` hook does not fire on a restarted lane.** It only matches `clear` and `compact` and keys the note on `$HERDR_PANE_ID`. A lane restarted in the same pane will not auto-load the note; the handover must be found through the STATE.md block (or the first prompt names the note path).
3. **`scripts/bootstrap_case_host.sh` cannot be used as-is for a side-by-side checkout.** It downloads the 4.6 GB database when `data/reference/ailsa-derep.db` is missing, and it re-points user-global state (`~/.local/bin/ailsa`, `~/.lucy/ailsa-derep.db`, the `~/.claude` skill links) at the new checkout. Both are acceptable only if sequenced deliberately: pre-create the DB symlink, and treat the global re-pointing as the actual "switch" step after the proof preconditions hold. A by-hand sequence built from the same steps is safer and is spelled out below.

The rest (watchdog fix, `lucy` removal, tags, release page, deck) is straightforward and test-first-able. Everything needing the owner (push, tags, release page, PyPI) goes in the final wave; the unpushed commits can reach Sheldon before that via a `git push` over ssh into a side branch (recommended).

**Primary recommendation:** Do the code/test changes first and commit them locally; clone fresh on Sheldon from GitHub, then push the local commits into a staging branch over `ssh sheldon`; build the venv with `uv sync --frozen` + the documented extra steps; run `ailsa parity check` and the DEMO1 proof run through the watchdog; only then the owner wave (push, tags, release, TestPyPI/PyPI); folder rename last.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Folder rename, memory copy, venv/skill re-pointing | vitus (maintainer workstation) | — | All state is user-level files on the Mac |
| Fresh checkout, venv, proof run | Sheldon (compute host) | vitus (launches watchdog, grades) | Anything over a minute runs on Sheldon; grading on vitus keeps answer keys off Sheldon |
| Watchdog relaunch guard | `scripts/uat_watchdog.py` (vitus side) | `blind_case_batch.has_dataset` (Sheldon side) | Guard is in the loop that decides to relaunch; the file-name fix is in the harness on the compute host, so it must be in the new checkout before the proof run |
| Tags, release page, PyPI | GitHub / PyPI (owner-gated) | vitus (`git`, `gh`, `twine`) | External, irreversible; final wave |
| Clean-install verification | Sheldon (fresh venv) | — | Not on vitus (no long installs) |

## Standard Stack

No new libraries. Tools already present on vitus:

| Tool | Version | Purpose | Note |
|------|---------|---------|------|
| uv | 0.11.19 (`/opt/miniconda3/bin/uv`; also `~/.local/bin/uv`) | editable re-install, `uv build` | `which -a uv` shows both; use `~/.local/bin/uv` or the one first on PATH, results are equivalent |
| twine | 6.2.0 | `twine check`, upload | Present on vitus |
| gh | authenticated as the owner, git protocol ssh | `gh release create` | OK |
| hatch | not installed | — | `uv build` is the build path (hatchling backend is pulled automatically); CLAUDE.md's `hatch build` is not available on vitus |
| Sheldon: uv | 0.9.26 at `~/.local/bin/uv` (not on non-login PATH) | `uv sync`, `uv venv` | Use full path in scripted ssh calls |
| Sheldon: git | 2.53.0, GitHub reachable over HTTPS | clone | `git ls-remote https://github.com/steinbeck/ailsa.git HEAD` answered |

### Package Legitimacy Audit

No new external packages are introduced by this phase. The only package published is the project's own `ailsa` (PyPI currently holds only the owner's `0.0.1` name-reservation placeholder; release list `['0.0.1']`, `0.1.0` is free). `twine`, `uv`, `gh` are already installed tools. slopcheck was not run (nothing new to install); no `[SLOP]`/`[SUS]` items. `shiftpred` is the owner's own public GitHub project (`steinbeck/shiftpred`, public, no GitHub release object); it is **not** on PyPI (HTTP 404).

## Architecture Patterns

### Recommended order of work (waves)

```
W1  code + tests, test-first, local commits only
    - watchdog relaunch guard, has_dataset case-insensitive, REMOTE_REPO -> .../ailsa, _KEEP cleanup
    - remove `lucy` entry point, new "no lucy entry point" test
    - [project.urls] in pyproject, root CHANGELOG.md, deck rebuild (build.py values)
W2  planning documents rename (REPO-03), LaunchAgent plist removal (D-04)
W3  Sheldon: fresh clone, staging push of local commits, venv, links, parity, proof run, demo README update
W4  OWNER WAVE: leak scan, push commits, annotated tags, push tags, release page, TestPyPI, (yes) PyPI, clean-install check on Sheldon
W5  lane move: memory sync, venv re-install, skill re-link, messages to other lanes, handover, folder rename + bridge (last action)
```
D-02 says the folder rename is the lane's last action; D-15 puts owner actions before it. W3 must precede W4 because the proof run needs the code on Sheldon, but not the public push.

### Pattern: committed-tree parity
`ailsa parity check` compares `git rev-parse HEAD:src/ailsa` (committed tree hash, `src/ailsa/record/parity.py:229-235`) between vitus and the remote's `ailsa`. Uncommitted edits only give a `code.dirty` WARN. So: **every code change must be committed on vitus and present in the new Sheldon checkout at the same commit** before parity can pass without waivers. This is why the staging push (below) is required before the proof run.

### Anti-Patterns to Avoid
- **Running the bootstrap script blindly** (downloads 4.6 GB DB if the symlink is missing; rewrites user-global links, see Compute host).
- **Globbing in upload** (`dist/*`): D-13 says explicit file names; also `dist/` currently holds stale 2026-10-03 artefacts.
- **`rm -rf dist`**: subagents never use `rm`. Build into a fresh folder: `uv build --out-dir <fresh-empty-dir>` (e.g. under the scratchpad or `~/Dropbox/.../temp/<name>` subfolder per the owner's rule, not the Dropbox root).
- **Editing other lanes' files** (D-03). Send messages only.

## A. Mac move (D-01, D-02, D-04)

### A1. Claude Code auto-memory key
- Key directories under `~/.claude/projects/` are the absolute working directory with every `/` replaced by `-` (e.g. `/Users/steinbeck/Dropbox/develop/lucy-ng` -> `-Users-steinbeck-Dropbox-develop-lucy-ng`). The new key is `-Users-steinbeck-Dropbox-develop-ailsa` (does not exist yet). `[VERIFIED: ls ~/.claude/projects; 30+ existing keys follow this rule]`
- Official docs and community sources say the memory directory is based on the **git repository root** (worktrees get their own), else the working directory. `[CITED: https://code.claude.com/docs/en/memory]` Since the lane starts at the repo root, both rules give `-Users-steinbeck-Dropbox-develop-ailsa`.
- Symlink handling is not documented. A shell that `cd`s through the bridge keeps a logical `$PWD`, but a process's `getcwd()` returns the physical path, so a lane started from the bridge most likely resolves to the `ailsa` key `[ASSUMED]`. Plan: start the restarted lane in `~/Dropbox/develop/ailsa` directly (not via the bridge) and, after the first start, check that `~/.claude/projects/-Users-steinbeck-Dropbox-develop-ailsa/` is the directory that got a new `.jsonl`.
- There is a setting `autoMemoryDirectory` (since v2.1.74; honoured in user/local settings, not project settings) `[CITED: web sources; official page not located]`. Not needed here; copying to the new key is simpler.
- Sizes of the old key `-Users-steinbeck-Dropbox-develop-lucy-ng`: total 530 MB; `memory/` 404 KB (the whole index plus topic files); the rest are 14 session transcripts (`*.jsonl`, up to 80 MB each, plus per-session folders) and `sessions-index.json`.
- **What must be copied:** only `memory/` (404 KB). Transcripts are not needed for a fresh start; copy the newest `*.jsonl` too only if `claude --resume` in the new folder is wanted. Use `mkdir -p <newkey>` then `cp -R <oldkey>/memory <newkey>/memory` (or `rsync -a`), and **re-sync as the last step before the rename** because the lane writes memory until the end. The REPO-03 edit of `MEMORY.md` (title) must be made in the copy as well as, or instead of, the original; the old directory stays as backup untouched after the final sync.

### A2. Handover hook `~/.claude/hooks/uebergabe-laden.py`
- Note path: `~/.claude/uebergaben/<key>.md`, where key = `$HERDR_PANE_ID` if set, else the cwd; characters outside `[A-Za-z0-9._-]` become `_`. `--pfad` only prints the path and creates the folder `~/.claude/uebergaben/` (harmless, but it is a write; the planner may simply read the script instead of running it). Max age 12 h; the file is renamed to `*.geladen` after loading.
- It is registered as a SessionStart hook with matcher `^(clear|compact)$` (per the script's docstring). **A restarted lane (`startup`/`resume`) does not trigger it.** A restart in the same herdr pane keeps the same pane id key, but the hook still will not fire. So the new lane must be told in its first prompt to read the note (path) and the STATE.md "Hier weitermachen" block. The cwd change does not matter when `HERDR_PANE_ID` is set.
- Plan consequence: the handover = STATE.md block (authoritative, committed) + note file; the closing message to the owner names the first prompt to paste.

### A3. Restarting a herdr lane in a new cwd; Session-Manager references
- `herdr agent start <NAME> --kind claude --pane <ID> [-- <agent args>]` starts an agent "in an existing pane at an interactive shell prompt". So: exit the old lane, `cd ~/Dropbox/develop/ailsa` in that pane, then start with the mandatory arguments `-- --model 'claude-opus-5-5[1m]' --effort xhigh --dangerously-skip-permissions` (global CLAUDE.md rule). `herdr pane run` / `send-text` exist for sending the `cd`. This is the owner's action after the lane's last step; research ran only `--help`.
- `~/.config/herdr/session.json` holds the old path 3 times (workspace cwd) and many snapshots; the bridge keeps these working. No edit.
- Session-Manager (`~/Dropbox/Documents/Projects/Claude-Code Session-Manager`): `grep develop/lucy-ng` finds only 2 files. `LANE-UMZUG-VITUS.md:125` (table row `| lucy-ng | 15.10.2026 | ~/Dropbox/develop/lucy-ng | ~/Dropbox/develop/lucy-ng-umzug/ |`) is the only real reference to the repo folder. `LANE-UMZUG-BRIEFING-VORLAGE.txt:3` matches only because it names `lucy-ng-umzug/HANDOVER.md`, a different folder that is not renamed. Both are historical notes (a table of a past move, a briefing template). Include both in the Herdr-admin message; tell them that line 125 is the only live-looking one.

### A4. Editable install
- `~/.venvs/ailsa-pinned/lib/python3.12/site-packages/_editable_impl_ailsa.pth` contains the single line `/Users/steinbeck/Dropbox/develop/lucy-ng/src`. Also in the venv: `ailsa-0.1.0.dist-info`; console scripts `bin/ailsa`, `bin/ailsa-hook`, `bin/lucy` (all with the venv's own absolute shebang; none embeds the repo path). Only the `.pth` embeds the old path.
- Re-install (run from the **new** path, after the rename, or from the old path before it; the path baked in is the one used at install time):
  `uv pip install --python ~/.venvs/ailsa-pinned/bin/python --no-deps -e ~/Dropbox/develop/ailsa` (use `--no-deps` so the pinned set is not touched; the ordering with D-02 requires doing this before the rename only if the new folder already exists, which it does not. So the realistic order is: rename + bridge first, then immediately re-install from the new path; the bridge keeps the old `.pth` working in between. The lane's last action therefore is "rename + symlink + re-install + re-link", all in one short sequence, then the final check). `[ASSUMED: uv's editable reinstall rewrites the .pth and drops the removed `lucy` script when entry points change; verify with `ls ~/.venvs/ailsa-pinned/bin | grep lucy` afterward and, if the stale script remains, report it (do not `rm`; the owner removes it)]`.
- The skill command must run from the re-installed environment: `ailsa skill install` uses the package path of the installed (editable) package, so the install must precede the link refresh.

### A5. Skill links
- `src/ailsa/cli/skill.py`: `_place` calls `_remove_owned` on an existing symlink or file and relinks; `_preflight` accepts existing links without `--force` when they are "owned", i.e. the target resolves into this package's skill tree **or** matches `/skills/ailsa(?:/|$)` or `/(lucy-ng|ailsa)/.claude/(commands|agents)`. The current links point at `.../develop/lucy-ng/src/ailsa/skills/ailsa/...` and match the regex, so `ailsa skill install ailsa --target claude --link` replaces them without `--force`. `[VERIFIED: skill.py:23-35, 123-160, 175-190]`
- Existing links today (vitus): `~/.claude/commands/ailsa` -> `.../lucy-ng/src/ailsa/skills/ailsa/commands`; `~/.claude/agents/ailsa-{devils-advocate,diagnostic,lsd-engineer,nmr-chemist,solution-analyst}.md` -> `.../agents/<same>.md`; `~/.claude/ailsa/INDEX.md` and `~/.claude/ailsa/references` -> `.../skills/ailsa/{INDEX.md,references}`. 8 links, all created 2026-12-01.
- Because the bridge keeps them valid, the re-link only matters for tidiness and for the laptop-independent future; do it as part of D-02 anyway. Verify with `ls -la ~/.claude/commands/ailsa ~/.claude/ailsa`.

### A6. Other absolute references on vitus
- `~/opt/ailsa-bin`: contains `ailsa`, `LSD`, `outlsd`; no repo path inside (grep found none).
- `~/case-eval`: scripts reference no `develop/lucy-ng` (grep excluding `results.jsonl` and `case-data` found nothing).
- `~/.claude/settings.json`: one line `"Bash(lucy *)"` (permission rule for the old command; harmless, can stay or be dropped by the owner; not repo-related). `~/.claude/hooks`: no references. `~/.claude/skills/synced/...`: a synced third-party copy of an old `lucy-ng` skill (not ours to edit).
- `~/.zshrc:77`: comment mentioning "lucy-ng" above the `case-blind` alias; no path.
- `crontab -l`: only a commented-out line. LaunchAgents: only `de.doktor-steinbeck.lucyng-uat-watchdog.plist` references the repo (ProgramArguments `scripts/uat_run_baseline_opus5.sh --foreground`, WorkingDirectory the old path). `launchctl list | grep -i lucy` returns nothing: **not loaded**, and no uat process is running (`pgrep` empty). D-04: remove the file after re-checking `launchctl list` (a subagent cannot `rm`; the plan should have the lane use `mv` to a non-LaunchAgents folder or ask the owner to delete; per the standing rule "no rm", prefer moving it into the scratchpad/archive and say so).
- Also affected: the owner's global `~/.claude/projects/*` keys for the data folders (`active-lucy-ng-testprojects`) are unrelated and stay.

### A7. Dropbox and the `lucy-ng` symlink
- Dropbox desktop syncs symlinks "as individual symlink files" and does not sync the files they point to when those are outside the Dropbox folder; the symlink target is just the path string. `[CITED: https://help.dropbox.com/en-us/sync/symlinks, community threads disagree on details]`
- Consequence: on the laptop the folder `ailsa` arrives as a rename of the synced folder and a symlink file `lucy-ng` arrives next to it. Create the link with a **relative** target (`cd ~/Dropbox/develop && ln -s ailsa lucy-ng`) so it resolves identically on every machine (an absolute `/Users/steinbeck/...` target would also work only if the laptop user name is the same). It must not point *into* a folder that Dropbox might treat as a duplicate directory.
- Risk to mention to the owner: the repo folder holds ~10 GB (`data/reference` 9.7 GB incl. a 4 GB legacy DB and a zip, a `.venv`) inside Dropbox. A folder rename is normally handled server-side as a move, but watch the Dropbox menu bar after the rename for a re-upload and for conflicted copies; do not run the rename while Dropbox shows "syncing" `[ASSUMED]`.

### A8. Files in other lanes naming `develop/lucy-ng` (for the D-03 messages)
Counts are for `develop/lucy-ng` followed by anything other than `-umzug`/`-data`, excluding `.git`, `.venv`, `node_modules`.
- `ailsa-paper`: 12 files. **Live scripts (13 line hits, mostly docstring usage lines and path constants):** `scripts/explorer/add_similarity.py:12`, `build_case.py:37` (`LUCY` default path), `build_cases.py:11`, `scripts/figures/fig23_data.py:8`, `scripts/numbers/isomer_ranks.py:13,25`, `scripts/numbers/near_misses.py:15,33`, `scripts/blindness/prompt_answer_scan.py:11`; plus READMEs `scripts/explorer/README.md`, `scripts/figures/README.md`, `scripts/numbers/README.md`, `scripts/blindness/README.md`; and `references/verification-record.json` (record, treat as historical). Several call `~/Dropbox/develop/lucy-ng/.venv/bin/python`: **the repo-local `.venv` exists (`/Users/steinbeck/Dropbox/develop/lucy-ng/.venv`) and moves with the folder**, so those keep working via the bridge.
- `faulon-ng`: 36 files; mostly `.planning/phases/**` and `.planning/spikes/**` (historical notes) and `scratchpad/INBOX-from-lucy-ng-2026-08-12.md` (historical). **Live code:** `src/faulon_ng/scoring/hose13c_reranker.py:112` (`_DEFAULT_LUCY_TABLE = "~/Dropbox/develop/lucy-ng/data/reference/hose_nmrshiftdb.json.gz"`), `tests/scoring/test_hose13c_reranker.py:84`, `scripts/hetero_pairs/export_coconut_structures.py:20-21` (also uses the old DB file name `lucy-ng-derep.db` and a `--lucy-ng` flag).
- `shiftprediction`: 1 file, `docs/GOAL-v1.txt:6` (notes).
- `data/lane-map`: 1 file, `ailsa-inventory-2026-12-13.md` (inventory note).
- Everything above keeps working through the bridge; the messages ask the lanes to switch their live files to `~/Dropbox/develop/ailsa` at their convenience, and to tell the lane before the bridge is ever removed.

### A9. Private scripts under `~/Dropbox/develop/data/nmrdata/`
- `phase110-comparison` (`README.md`, `leak_check.sh`, `*.py`, `make_orders.py`) and `nmrxiv-demo-2026-12/README.md` contain **no** `develop/lucy-ng` and no `raid_drive/chris/lucy-ng` string (grepped). The only hits for the old name are inside copied run records (`analysis/records/*/events.jsonl`, historical event logs; leave).
- The demo README names only the data/results paths under `/mnt/raid_drive/chris/ailsa-demo/` and the watchdog by file name; it does not say which checkout the watchdog uses, since the checkout is hard-coded as `REMOTE_REPO` in `scripts/uat_watchdog.py`. D-06's "update the demo README to the new paths" therefore reduces to: add one line stating that the watchdog now launches from `/mnt/raid_drive/chris/ailsa` (and the `skill install` path), plus the formula-file-name note. Do not copy identity details into any tracked file; the README is private and stays private.

## B. Compute host (D-05..D-07)

### B1. How the old checkout is built and found
- `/mnt/raid_drive/chris/lucy-ng`: git remote `origin` = old GitHub URL (HTTPS, redirects), HEAD `fb9dc277` (2026-12-09), clean. `.venv`: uv 0.9.26, CPython 3.12.12 under `~/.local/share/uv/python/`, 1.4 GB, prompt `lucy-ng`. Contains `_editable_impl_ailsa.pth` **and** `_editable_impl_lucy_ng.pth` + `lucy_ng-0.1.0.dist-info` (the stale remnant), `shiftpred-1.2.0` (the pinned tag). `ailsa --version` = 0.1.0. Console scripts in the venv: `ailsa`, `ailsa-hook`, `lucy`.
- Build recipe (documented): `uv sync` from the tracked `uv.lock` (package `ailsa` 0.1.0 editable, shiftpred from `[tool.uv.sources]` git tag v1.2.0), then `uv pip install "git+https://github.com/Ratsemaat/HOSE_code_generator.git" --no-deps`. A `uv.lock` is tracked at the repo root. Use `uv sync --frozen` so the lock is not rewritten `[ASSUMED: flag semantics as in current uv docs; `--locked` would fail instead of rewriting if the lock were stale]`. vitus's `~/.venvs/ailsa-pinned` is described in project memory as "= Sheldon freeze"; parity proved the match in Phase 108/110 (`shiftpred` 1.2.0, LSD 3.5.3, Claude Code 2.1.332 equal).
- LSD on Sheldon: `/home/chris/opt/LSD-3.5.3/{LSD,outlsd}` on PATH; also mirrored in `~/.local/bin` (`lsd`, `genpos`, `mol2ab`). `claude` and `gsd-sdk` also in `~/.local/bin`.
- Databases: `/mnt/raid_drive/chris/ailsa-db/` holds the current `ailsa-derep.db` and `ailsa-fragments.db` (plus older variants). The old checkout's `data/reference/ailsa-derep.db` is a symlink to `/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` (other files there: legacy schema-3 DB, HOSE json etc.; not needed in the new checkout). `~/.lucy/ailsa-derep.db` is a user-level symlink to the same shared file.
- **How the run chain finds the DBs:** not through the checkout. `scripts/uat_watchdog.py` exports `LUCY_DATABASE=/mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` and `LUCY_FRAGMENTS_DATABASE=/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db` (`REMOTE_ENV`, lines ~100-120; `REMOTE_DB`, `REMOTE_FRAGMENTS` lines 56-58) and passes the same paths to the parity check. So the fragment DB needs no per-checkout copy; `data/reference/ailsa-derep.db` in the new checkout is still wanted (symlink) for `ailsa check`/`DatabaseFinder` from the repo CWD.

### B2. `bootstrap_case_host.sh` / `docs/SERVER_BOOTSTRAP.md`
- Script does, in order: `uv sync`; HOSE generator; **`ln -sfn $REPO/.venv/bin/ailsa ~/.local/bin/ailsa`** (user-global); LSD check/mirror into `~/.local/bin`; **downloads the DB to `data/reference/ailsa-derep.db` if the file is missing** (4.6 GB) and then `ln -sfn $REPO/$DB ~/.lucy/ailsa-derep.db` (user-global); **`ailsa skill install ailsa --target claude --link`** (user-global links into the new checkout); appends `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` to `~/.bashrc` if absent (idempotent); a final verification block.
- It does not fit as-is for D-05/D-06: (1) the DB would be downloaded unless the symlink `data/reference/ailsa-derep.db -> /mnt/raid_drive/chris/ailsa-db/ailsa-derep.db` exists before the run; (2) it repoints the user-global `ailsa`, `~/.lucy` and skill links at the new checkout, so the old checkout stops being a drop-in fallback for the demo (its own `.venv/bin/ailsa` still works, but `~/.local/bin/ailsa` and the skill files would point to the new tree); (3) the script and `docs/SERVER_BOOTSTRAP.md` disagree on the DB link (`~/.lucy/` vs `~/.local/share/ailsa/`), and the script still names the env var `LUCY_PY_VERSION`/`LUCY_LSD_URL` (private/legacy names are acceptable, silent fallbacks stay).
- **Recommendation:** build by hand with the documented steps, in this order, so the global re-pointing is one explicit step after the proof preconditions pass:
  1. `git clone https://github.com/steinbeck/ailsa.git /mnt/raid_drive/chris/ailsa`
  2. staging push of the local commits (B5) and `git checkout` of the staging commit
  3. `cd /mnt/raid_drive/chris/ailsa && ~/.local/bin/uv sync --frozen` and the HOSE-generator install; `mkdir -p data/reference && ln -s /mnt/raid_drive/chris/ailsa-db/ailsa-derep.db data/reference/ailsa-derep.db`
  4. `ailsa lsd check`, `ailsa check` using `.venv/bin/ailsa` (does not touch globals)
  5. **the switch:** `ln -sfn /mnt/raid_drive/chris/ailsa/.venv/bin/ailsa ~/.local/bin/ailsa`, `.venv/bin/ailsa skill install ailsa --target claude --link` (the preflight `SKILL_PROBE` in the watchdog checks `~/.claude/commands/ailsa/case.md` and `~/.claude/ailsa/references`). The old checkout can be restored as fallback by running the same two commands from there (`.venv/bin/ailsa skill install ailsa --target claude --link` replaces owned links without `--force`).
  The planner should record the exact rollback commands in the plan, because the demo is the next day.
- Does the bootstrap need a code change? A small follow-up (not required for the proof): align script and doc on the DB link location and make the DB step skip the download when `LUCY_DATABASE` points at an existing file. Treat as optional; do not touch the script just before the demo.
- Because `uv sync` pulls `shiftpred` from the git tag, and the old venv was built with it, versions will match (`parity` checks `shiftpred` and `tools.lsd.version`).

### B3. `ailsa parity check`
- `ailsa parity check --remote <ssh-alias> --remote-ailsa <abs path to remote ailsa> [--database/--fragments/--claude-bin/--lsd/--outlsd] [--remote-database/--remote-fragments/--remote-claude-bin/--remote-lsd/--remote-outlsd] [--deep] [--waive FIELD] [--out PATH] [--format text|json]`. Exit 0 equal, 1 differences, 2 probe failed. `--remote-ailsa` is the path of the remote `ailsa` executable, so the new checkout is addressed with `--remote-ailsa /mnt/raid_drive/chris/ailsa/.venv/bin/ailsa`. `[VERIFIED: --help and parity.py:502-511]`
- Fields that must be equal (FAIL otherwise): `code.tree_hash`, `skill.files`, `tools.lsd.version`, plus database/fragment fingerprints and Claude Code version; WARN lines (empty tables, dirty tree, page count) never change the exit code (`parity.py` docstring).
- Phase 110 run: exit 0, `fail=[]`, `waived=[]`, WARNs `database.empty_tables` and `code.dirty(local)`; first attempt failed on `tools.lsd.version` (3.4.9 vs 3.5.3) because `~/opt/ailsa-bin` was not first on PATH. So: `export PATH="$HOME/opt/ailsa-bin:$PATH"` before any parity or watchdog start (also in the background-process command). Files: `~/Dropbox/develop/data/nmrdata/phase110-comparison/env/{parity-110.json,preflight.txt,parity-fields.txt}`.
- The watchdog runs the same check itself once per start (`parity_preflight`, `uat_watchdog.py:1127-1178`), using `REMOTE_REPO + "/.venv/bin/ailsa"`. Running the standalone check first (D-07 first half) saves a failed proof launch.
- Consequence for the order: after W1 the local `HEAD:src/ailsa` differs from every older checkout; parity is only clean once the new checkout is at the **same commit** as vitus (including tests/scripts changes, which do not enter the tree hash, but `src/` ones do; `skill.files` hashes the skill text).

### B4. Every place that names the Sheldon checkout path (`git grep`)
- `scripts/uat_watchdog.py:51` `REMOTE_REPO = "/mnt/raid_drive/chris/lucy-ng"`; used at line ~1079 (skill-install hint text), ~1115 (`cd {REMOTE_REPO} && source .venv/bin/activate`), ~1137 (`--remote-ailsa REMOTE_REPO + "/.venv/bin/ailsa"`).
- `tests/test_benchmark_scripts.py:19` `_KEEP` pattern `/mnt/raid_drive/chris/lucy-ng` (the allow-list that lets the old path appear in scripts without tripping the "no old name" guard at lines ~24-35). Once `REMOTE_REPO` changes, this pattern is unused and should be **removed**, so the guard also forbids the old path from creeping back. The other two `_KEEP` patterns (`~/.lucy`, `lucy-ng-derep.db`) stay (silent legacy fallbacks).
- `tests/test_database_finder.py`: names only legacy DB file names and `~/Dropbox/develop/lucy-ng/data/reference/...` as test inputs for the finder's legacy lookups (line 190 docstring); these test the retained fallbacks (D-03 of Phase 105). **No change needed.** `src/ailsa/database/finder.py` (`PROJECT_DIR_NAMES = ("ailsa", "lucy-ng")`) already accepts both.
- Tracked docs: `.planning/.continue-here.md:238,333` and `.planning/research/ARCHITECTURE.md:368,370` name the old paths; REPO-03 treatment is "current-state only"; both are historical research/handover notes, so leave `ARCHITECTURE.md` (a dated research file) and update only `.continue-here.md` if it is still the live pointer (check its date before editing; it is tracked).
- Tests that assert on the remote path indirectly: `tests/test_benchmark_scripts.py` ~995-1001 asserts `REMOTE_DB`/`REMOTE_FRAGMENTS` values (unchanged). Add an assertion for the new `REMOTE_REPO`.

### B5. Getting local unpushed commits to the new checkout (no public push)
Local state: `origin/master` = `391a2825`, local `HEAD` `bddbc179`, 5 commits ahead (3 Phase 110 close-out + 2 Phase 111 context commits), plus all W1/W2 commits to come. Working tree: two untracked folders (`.planning/research/skill-rebuild/`, `data/reference/superseded-109/`), which are not part of any commit and must not be added blindly.

| Option | How | Pros | Cons |
|--------|-----|------|------|
| (a) bundle | `git bundle create <fresh>/ailsa.bundle origin/master..HEAD` (or `master --not origin/master`), `scp`, then on Sheldon `git fetch <bundle> master:refs/heads/staging` | No network path needed from Sheldon to vitus; explicit artefact | Three manual steps; temp file to place and keep out of the repo |
| (b) **push over ssh to a side branch** (recommended) | after cloning on Sheldon: from vitus `git push sheldon:/mnt/raid_drive/chris/ailsa HEAD:refs/heads/staging` (the alias `sheldon` is in `~/.ssh/config`; this is plain git-over-ssh, no address in any tracked file) | One command, repeatable after every later commit, same SHAs, non-bare repo accepts pushes to a branch that is not checked out | Needs `git` on Sheldon's non-interactive PATH (it is); the staging name must not equal the checked-out branch |
| (c) clone then fetch the bundle | = (a) after step 1 | Same as (a) | Same as (a) |

**Recommendation: (b).** After the owner's push to GitHub, on Sheldon: `git fetch origin && git checkout master && git reset --hard origin/master` is a fast-forward-equivalent (identical SHAs), then `git branch -D staging`. Before the owner's push the Sheldon `master` is at the old public head; run with `git checkout --detach staging` or `git checkout -B work staging` for the proof (use a throw-away local branch, e.g. `proof`, and delete it afterwards). `origin` stays `https://github.com/steinbeck/ailsa.git` from the clone; later `git pull` works because history is identical (never rewrite local commits after staging them; if W3 needs a fixup, add a new commit and push again; force pushes are forbidden anyway). Tags are created after the owner's yes and are pushed from vitus only.

### B6. DEMO1 proof run (D-07)
- Rehearsal invocation (from the private demo README, log header of `rehearsal2-watchdog.log` and `README.md`): `uat_watchdog.py --route team --cases DEMO1 --case-glob 'DEMO*' --data-dir /mnt/raid_drive/chris/ailsa-demo/data --results-dir /mnt/raid_drive/chris/ailsa-demo/results/<new-folder> --deadline 10800 --chunk 1 -k 1 --seven-day-max 50`; thresholds line showed `7d < 50 %  ·  5h < 70 %`. Check exact flags with `--help` (available: `--seven-day-max`, `--five-hour-max`, `--chunk`, `--poll`, `--limit`, `--cases`, `--deadline`, `--results-dir`, `--route`, `--data-dir`, `--case-glob`, `--parity-waive`, `--dry-run`, `--once`). Use a **fresh results folder** (`.../ailsa-demo/results/proof-111`); an existing result folder's cases are skipped.
- Duration: rehearsal2 ran 08:24-08:40 = 15.6 min, quota 1 % (7d at 1 %), 3 iterations, correct constitution at rank 1. A `--dry-run` first (prints the launch command) and `--once` are cheap checks.
- Background pattern (rule from global instructions, no herdr pane): from the repo root on vitus  
  `PATH="$HOME/opt/ailsa-bin:$PATH" nohup python3 scripts/uat_watchdog.py <flags> < /dev/null >> <log> 2>&1 & echo $! > <pidfile>; disown`  
  (macOS has no `setsid`; log and pid file in the private demo folder `~/Dropbox/develop/data/nmrdata/nmrxiv-demo-2026-12/logs/`, as for rehearsal2). Stop with `kill <pid>` (SIGTERM); the watchdog's own stop semantics are documented in the STATE pitfalls (SIGTERM). After the run, `ps -p $(cat <pidfile>)` and `pgrep -fl uat_watchdog` must show nothing.
- Grading: `tests/case-benchmark/grade_blind.py` looks for `CASE*` folders only, so the rehearsal graded **by hand by InChIKey first block** against the private truth file on vitus (`grading/` folder, `truth-demo.tsv`). Repeat the same manual comparison; copy the result report back with `scp` into the private folder. No identities in any tracked file.
- Prerequisite from the todo: the case-insensitive formula file fix must be in the new checkout (staging commit) **or** a lowercase `molecularformula.txt` must exist in the dataset folder (it does: both spellings are present in `DEMO1`). With the fix committed and pushed to staging, the proof also exercises it; to make the fix visible, one could additionally test with a dataset copy that has only `MolecularFormula.txt` (optional, short, costs no quota because the driver skips before any agent starts, as rehearsal1 showed).

## C. Folded todo: watchdog relaunch loop + case-sensitive formula file

### Locations
- `tests/case-benchmark/blind_case_batch.py:71-73`:
  ```python
  def has_dataset(cdir):
      return any((cdir / f).exists() for f in ("molecular-formula.txt", "molecularformula.txt"))
  ```
  Used at `blind_case_batch.py:127` (headless `run_one` returns `skip(no-dataset)`), `:160` (dataset listing), and `team_driver.py:1076` (`if not NAME_RE.match(case) or not bcb.has_dataset(Path(data) / case): return case, "skip(no-dataset)"`).
- The team driver writes only `<results>/summary.tsv` for a skipped case (`team_driver.py:980`, `:1108`); no `meta.json`, `driver.json` or `postcheck.json`.
- `scripts/uat_watchdog.py`: `_PENDING_PROBE` (lines ~829-880) lists a case as pending when it has a data folder and none of {`final_results.md`, a settled `meta.json`, a terminal marker}. A skipped case therefore stays pending forever; the main loop (`main()` ~1280-1360) launches `batch = pending[: args.chunk]` each poll. `EARLY_FAILURE_HALT` (line 898) only counts cases that left a terminal marker with `no_start`/`error`, so a no-marker skip is invisible to it.
- Existing tests: `tests/test_benchmark_scripts.py` has `test_early_failure_streak` (1213), `test_watchdog_halts_a_series_after_consecutive_early_failures` (1224, the pattern to copy: monkeypatches `log`, `read_snapshot`, `gate`, `chunk_running`, `results_models`, `preflight`, `parity_preflight`, `launch`, `pending_cases`, `time.sleep`, `sys.argv`), `_drive_main` helper (~1022), probe tests for `_PENDING_PROBE` (~1122-1144). `tests/test_team_driver.py:656` asserts the `CASEnoMF: skip(no-dataset)` summary line. No existing test of `has_dataset` directly (formula file creation at `test_benchmark_scripts.py:525,756`, `test_team_driver.py:104,612` uses the lowercase hyphenated name).

### Proposed test-first changes
Watchdog (decision: a **relaunch guard**, simplest, covers every "launched but nothing happened" cause):
1. `test_relaunch_guard_names_the_case_that_comes_back_pending` (in `tests/test_benchmark_scripts.py`): pending probe returns `["c1"]` after every launch (no marker, nothing done); chunk not running; run `main()` for 3 polls; assert `launched == [["c1"]]` (exactly once), a `HALT:` log line containing `c1` and `no result`/`relaunch`, and that `c2` (if pending) is **not** launched afterwards (the halt stops launching, like the early-failure halt). With `--once` semantics returns 1 as for other `Halt`s.
2. `test_relaunch_guard_does_not_trigger_for_a_case_that_finishes` : pending returns `["c1","c2"]` initially, then `["c2"]`; assert both are launched in order, no HALT.
3. `test_relaunch_guard_allows_a_case_that_is_aborted_by_quota` (guards against halting on legitimate aborted/relaunch-in-fresh-folder): pending returns the case only via the `blocked["aborted"]` path, i.e. not pending; assert no relaunch and no HALT.
4. Unit test for a pure helper, e.g. `halt_on_relaunch(launched_cases: list[str], pending: list[str])` raising `Halt` when a pending case appears in `launched_cases` at least `RELAUNCH_HALT` (=1 previous launch, i.e. second launch) times; test the helper directly (like `test_early_failure_streak`) and with a case name that was launched earlier in the **same** watchdog start only (the list is per process, so a restart in a fresh results folder re-allows it).
Implementation shape: in `main()` right after `pending_cases(...)` and `halt_on_early_failures(...)` (both branches), compute `again = [c for c in batch if c in launched_cases]` and raise `Halt` with a message that names the cases, says that the previous launch left no settled result, that the usual causes are a missing dataset file (e.g. formula file name) or a driver skip, and tells the operator to read `<results>/summary.tsv`. Place it after the chunk-running check so a slow running chunk is never mistaken for a relaunch.

Harness (`has_dataset`):
5. `tests/test_blind_case_batch.py` (new, or in `test_benchmark_scripts.py`, which already loads the batch module): `test_has_dataset_accepts_formula_file_in_any_case` parametrised over `molecular-formula.txt`, `molecularformula.txt`, `MolecularFormula.txt`, `Molecular-Formula.TXT`, `molecularFormula.txt` -> True; `test_has_dataset_rejects_folder_without_formula_file` (empty folder, a folder containing only `notes.txt`) -> False; `test_has_dataset_ignores_a_directory_with_a_matching_name` (guard against `is_file`) -> False. Use `tmp_path`; works on case-insensitive vitus because tests create the exact file name and look up independent of the file system by listing `cdir.iterdir()`.
6. Implementation: `names = {p.name.lower() for p in cdir.iterdir() if p.is_file()}` (handle missing dir -> False) and test membership of the two lowercase names. Do **not** just rely on `Path.exists` (case-insensitive on macOS, so a Mac-only test would pass wrongly).
7. Downstream consumers of the formula file name (check that nothing else reads the exact lowercase name): grep `molecularformula` in `tests/case-benchmark/*.sh` and the skill before relying on it `[ASSUMED: only `has_dataset` gates; the runner scripts already pass dataset folders to `ailsa`]. If a script reads the file by exact name, the compute-host fix must also cover that path.

Doc effect: `blind_case_batch.py` is a harness file; `tests/skill_files.sha256` is unaffected.

## D. `lucy` alias removal (D-14)
All places (git grep, 2026-12-15):
- `pyproject.toml:48` `lucy = "ailsa.cli:lucy_deprecated"` (remove; keep `ailsa` and `ailsa-hook`).
- `src/ailsa/cli/main.py:127-146`: `LUCY_DEPRECATION_MESSAGE` and `def lucy_deprecated(...)`. Remove both. Check `Sequence` is still used by other code in the file (import cleanup, ruff `F401`).
- `src/ailsa/cli/__init__.py:3,5`: `from ailsa.cli.main import cli, lucy_deprecated` and `__all__ = ["cli", "lucy_deprecated"]` -> `cli` only.
- `tests/test_cli_deprecated_alias.py`: whole file imports `LUCY_DEPRECATION_MESSAGE, cli, lucy_deprecated`; `git rm` it and add `tests/test_cli_entry_points.py` (name suggestion) with: `test_no_lucy_console_script_registered` (iterate `importlib.metadata.entry_points(group="console_scripts")`, skip when the `ailsa` distribution is not installed, assert `"lucy" not in names` and `names["ailsa"] == "ailsa.cli:cli"` and `ailsa-hook` present), `test_pyproject_declares_no_lucy_script` (parse `pyproject.toml` with `tomllib`/`tomli` fallback for py3.10, assert `"lucy" not in project.scripts`; this works even if the installed metadata is stale), `test_cli_package_exports_no_lucy_symbol` (`not hasattr(ailsa.cli, "lucy_deprecated")`). Note the installed metadata of the editable install in each venv keeps a `lucy` entry until the package is re-installed; hence the pyproject-based test is the dependable one, and the entry-point test should be written to tolerate/skip on stale metadata only if the pyproject test passes (planner's call; the old Sheldon venv already fails the registered-entry-points test for a different reason).
- Skill files: `grep -w lucy src/ailsa/skills` finds nothing, so **no skill text change and no `tests/skill_files.sha256` regeneration**. Docs: `docs/`, `README.md` have no mention of the alias (no hits). `tests/test_benchmark_scripts.py:30` (`"lucy" in line` guard on scripts) and `tests/test_team_driver.py:47,797`, `tests/test_eval_sample.py:278` (`"lucy" not in text.lower()`) already guard scripts/outputs; keep.
- Other: `.planning/ROADMAP.md:221` (Phase 104 line says "`lucy` kept as a depre..."): history, leave. `~/.claude/settings.json` allow-rule `Bash(lucy *)`: owner's file, mention only.
- Runtime side effects: `~/.venvs/ailsa-pinned/bin/lucy` and (old checkout) Sheldon `~/.local/bin/lucy` -> old venv remain until reinstalled/removed; the new Sheldon venv built from the new pyproject has no `lucy`. Nothing of ours calls `lucy` (owner-verified 2026-12-15).
- Files other than `__init__`/`main` that mention PKG-03 in docstrings: none found.

## E. Release (D-08..D-10)

### E1. CHANGELOG convention
- No root `CHANGELOG.md` exists (`git ls-files CHANGELOG.md` empty). Skill changelogs live at `src/ailsa/skills/ailsa/CHANGELOG.md` and `src/ailsa/skills/ailsa-lite/CHANGELOG.md` (format: `## <version>` sections, "Applies to:" line, bullet list, "Basis:" sentence naming the measurement). Note: repo `CLAUDE.md` and this phase's notes say `references/CHANGELOG.md`; the real path has no `references/` segment.
- Proposed root `CHANGELOG.md` (Keep a Changelog 1.1.0 style, `[CITED: https://keepachangelog.com]`): heading, one-line intro, `## [0.1.0] - 2026-12-XX` (date = tag date), subsections `### Added` / `### Changed` / `### Removed`, and a link reference list at the bottom pointing to `https://github.com/steinbeck/ailsa/releases/tag/v0.1.0`. Content outline, all under the new name, nothing about the old name or lineage:
  - Intro line: "First release under the name AILSA (AI + LSD + Agents). Milestone tag `v11.0`, package version `0.1.0`."
  - Added: the `ailsa` Python package and CLI (command groups from `ailsa --help`), the CASE agent-team skill (`/ailsa:*` commands, five `ailsa-*` agents; skill 0.3.2), the lean skill `ailsa-lite`, the run record (workspace, event log, manifest, hooks, `ailsa run ...`), `ailsa parity check`, NUS reconstruction and JCAMP-DX 2D ingestion, the pre-built reference database (DOI from CLAUDE.md, with the COCONUT credit sentence from `scripts/coconut_credit.py`), shiftpred-based 13C prediction and ranking, the benchmark documentation (`docs/BENCHMARK.md`: 182/256 rank 1, 193 in the top 10).
  - Changed: nothing historical; avoid "renamed", "formerly", "replaces". (CONTEXT D-08 supersedes the REPO-04 wording "changelog entry explaining the rename": mark REPO-04 satisfied by the first-release entry, and say so in the summary.)
  - Removed: nothing to list (the `lucy` command never shipped publicly in a PyPI release, so no removal entry; do not mention it).
- Check the text with the same scan used for the push range (no `lucy`, no vendor names, no case numbers or identities, no addresses). `check` in `scripts/coconut_credit.py --group docs` verifies listed files; add `CHANGELOG.md` there only if the credit sentences are repeated in it (not recommended; link to the README section instead).
- The release page body can be a trimmed copy of the 0.1.0 section; keep both in one file (`/tmp`-free: write it into the phase folder or the scratchpad and pass with `--notes-file`).

### E2. Tags and `gh`
- Existing tags (all annotated, `git for-each-ref` shows type `tag`): `v1.1 v1.2 v3.0 v4.0 v5.0 v6.0 v9.0 v9.1 v9.2 v9.3 v10.1` plus `frontier-skill-pre-106`, `paper-skill-v1`, `paper-skill-v2` (frozen, never move). 22 refs on the remote (tags + heads). No GitHub release objects exist (`gh release list` empty).
- Create: `git tag -a v11.0 -m "v11.0 AILSA: first release under the name AILSA" <commit>` and `git tag -a v0.1.0 -m "ailsa 0.1.0" <commit>` on the same commit (the final W1-W3 commit that carries CHANGELOG, deck, docs). Commits made afterwards (planning docs, handover) are not part of the tag; say that in the release note only if needed. Push by explicit names, never `--tags` (that would push `paper-skill-*` etc. if absent on remote; they are already there, but explicit is the rule): `git push origin v11.0 v0.1.0`.
- Release page: `gh release create v0.1.0 --title "AILSA 0.1.0 (milestone v11.0)" --notes-file <file> --verify-tag` (tag must already be on the remote). Attach the release page to `v0.1.0`; the page title and notes mention `v11.0`. Optionally `gh release upload` the wheel/sdist is not necessary (PyPI carries them). `gh` is authenticated (ssh git protocol) but the release step is owner-gated (D-15).

### E3. Pre-push leak scan
- `~/Dropbox/develop/data/nmrdata/phase110-comparison/leak_check.sh [BASE_REF] [--file PATH]`, run from the repo root, read-only, prints counts only, exit 1 on any hit. It takes `git diff <BASE>` added lines and counts: (1) hits of the whole-word evaluation-sample names (list in `~/Dropbox/develop/data/nmrdata/eval-sample-2026-11/cases.txt`), (2) any `CASE<number>` token in added lines, (3) `CASE<number>` tokens in the phase-110 directory, (4) a pattern for vendor/relay names (`vendor_relay_hits`, informational, does not set the exit code). With `--file` it also scans one extra file (use it for `CHANGELOG.md`, the release note and the built wheel's text files).
- Reuse for Phase 111: `bash leak_check.sh origin/master` from the repo root before the owner wave (BASE = the last public head `391a2825`), plus `--file` runs for the release-note file. Adapt rather than overwrite: copy it to `phase111-…` in the private folder if the phase-110 directory counter (3) should not apply (it greps `.planning/phases/110-comparison-run/*`; harmless but irrelevant). Also run it on the **unpacked sdist and wheel text** (see F3) and extend the check with: the strings `lucy` (must be absent in CHANGELOG/release note/README/pyproject; present only in the retained legacy-fallback code and tests), the old Sheldon path, any compound name from the sample list. The scan result (counts) is what goes into the owner's decision question.
- Never write the pattern list or identities into a tracked file or into this research.

## F. PyPI (D-12, D-13)

### F1. Credentials
- `~/.pypirc` has exactly one section: `[pypi]`, username form `__token__` (a token; value never read). **No `[testpypi]` section** `[VERIFIED: grep of section headers]`. TestPyPI is a separate account/token (`https://test.pypi.org`), `https://test.pypi.org/pypi/ailsa/json` returns 404 (the name does not exist there; first upload registers it).
- The plan must ask the owner for a TestPyPI token (or confirm that he has an account) as a precondition checkpoint that does not block anything else, and note that the project-scoped PyPI token cannot be inspected without calling PyPI; D-13's check is operationally: `twine upload --repository pypi --dry-run` does not exist, so the check is the first real upload attempt; therefore verify the token scope by looking at the owner-visible PyPI account page (owner action) or by trusting it and having the real upload be the only irreversible step. Practical: after the owner's yes, upload the **wheel first** to catch an auth error before the sdist (a 403 leaves nothing published).
- Fallback if no TestPyPI token is provided (decision for the owner, default recommended): (1) `twine check` on the new artefacts (wheel and sdist), (2) render the long description locally (`twine check` already runs readme_renderer), (3) in a fresh venv on Sheldon `~/.local/bin/uv venv --python 3.12 <fresh>` then `uv pip install <wheel> "shiftpred[rdkit] @ git+https://github.com/steinbeck/shiftpred@v1.2.0"` and `ailsa --version`, `ailsa check` (proves the wheel is complete: skills, schemas, LSD filters present), (4) list wheel and sdist contents (F3). What this cannot prove: how PyPI renders the page and whether anchors work. State that gap to the owner.
- TestPyPI install needs `--extra-index-url https://pypi.org/simple/` for the dependencies, and fails on `shiftpred` the same way as PyPI until the shiftpred decision is made (F2).

### F2. Current PyPI state, and the blocker
- `https://pypi.org/pypi/ailsa/json`: `info.version` 0.0.1, `releases = ['0.0.1']`; 0.1.0 is free `[VERIFIED: curl 2026-12-15]`.
- **BLOCKER:** `pyproject.toml` lists `"shiftpred==1.2.0"` in `[project].dependencies`; `https://pypi.org/pypi/shiftpred/json` returns 404. PyPI also rejects direct-URL dependencies (comment in pyproject for nmrglue). `[tool.uv.sources]` only affects `uv` and is not part of the published metadata. Result: `pip install ailsa` and `uv pip install ailsa` fail with "No matching distribution found for shiftpred==1.2.0". Everything else resolves (`nmrglue 0.12` is on PyPI; `rdkit`, `click>=8.2`, etc.).
- Options for the owner (explain in plain language in the decision question; recommendation first):
  1. **Publish `shiftpred` 1.2.0 on PyPI first** (own project, public repo, its own lane `~/Dropbox/develop/shiftprediction`, name currently free). `ailsa` stays as is; README's "pip install ailsa" works. Costs: a second release process, outside this phase's folder; the pinned exact version stays valid. Recommended if shiftpred is meant to be public anyway (the README and the DB credit already link it).
  2. Move `shiftpred` out of the hard dependencies into an extra (e.g. `ailsa[shiftpred]` pointing at the PyPI name, or none at all) and document `uv pip install "shiftpred[rdkit] @ git+...@v1.2.0"` as a required second step. Then `pip install ailsa` succeeds but `ailsa check` fails until the second step; README/INSTALLATION need an honest sentence; the runtime check in `prediction/shiftpred_backend.py` already stops with a fix line when missing. Fast, no second package.
  3. Upload anyway: not acceptable (uninstallable release page that cannot be replaced, version number burned).
- Whichever is chosen, rebuild the artefacts afterwards; the 0.1.0 number can only be used once, and a yank does not free it.

### F3. `pyproject.toml` metadata and the artefacts
- Version `0.1.0`; `readme = "README.md"` (513 lines; Markdown content type inferred); `license = "MIT"` (SPDX string; `License :: OSI Approved :: MIT License` classifier also present, which newer packaging tools may flag as redundant, see `twine check`); classifiers: Alpha, Science/Research, Python 3.10-3.12, Topic chemistry; `requires-python >=3.10`; keywords set. **No `[project.urls]` table**: add before building: `Homepage`, `Repository`, `Issues`, `Documentation` (docs folder URL), `Changelog` (raw CHANGELOG link) all under `https://github.com/steinbeck/ailsa`. `[CITED: packaging.python.org/en/latest/specifications/pyproject-toml/#urls]`
- Wheel packages `src/ailsa` with `artifacts` for `data/schemas/*` and `lsd/filters/*`; sdist include list is `/src/ailsa`, `/README.md`, `/LICENSE`, `/pyproject.toml` (the hatch sdist also writes `.gitignore` and `PKG-INFO`; seen in the old sdist).
- The existing `dist/` (2026-10-03: wheel 371 KB with 131 files, packages cli, webview, prediction, nus, lsd, ...; METADATA lacks `shiftpred`, has `extra == 'webview'`) is **stale**: it predates `skills/`, `record/`, `spectra/` and the removal of the web view. Build fresh: `uv build --out-dir <fresh-empty-dir>`. Expected time: seconds (pure-Python hatchling build, no compilation) `[ASSUMED]`; fine on vitus if it finishes in well under a minute; otherwise on Sheldon.
- Before upload: list both artefacts (`unzip -l`, `tar tzf`) and assert nothing from `.planning/`, `data/`, `tests/`, answer keys; scan the **text files inside** (skills references, docs strings, `data/` package data) with the leak check, because the wheel carries the skill text, schemas and `src/ailsa/data`. Expect to find legacy-fallback code with `lucy-ng-derep.db`/`LUCY_*` strings (accepted by Phase 105 D-03; they are in code, not in outward-facing prose, but they will be visible in the wheel; mention to the owner once). Check wheel size: the old one was 0.37 MB; the skills add text only.
- `twine check <wheel> <sdist>` with explicit names (twine 6.2.0 present).

### F4. README links on PyPI
- Relative links/images: none that are file paths. All 17 relative links are in-page anchors (`#built-on-lsd-and-established-tools`, `#the-case-agent-team`, `#running-a-case-elucidation`, `#the-ailsa-cli`, `#evaluation`, `#installation`, `#scientific-background`, `#architecture`, `#supported-data`, `#development`, `#license--citation`; README lines 14, 29-39, 51, 65, 98-99, 173). No relative file links, no local images; the two images are shields.io badges via absolute https URLs (lines 5-6).
- Every repo/doc link is already absolute `https://github.com/steinbeck/ailsa/blob/master/...` or `/tree/master/...` (lines 126, 130, 147, 223, 258, 273, 354, 369, 445, 448, 486), so they work on PyPI once the repo is public (it is) and the files exist on `master` (they do). **No occurrence of `lucy` in README.md or LICENSE** (grepped).
- Risk: whether in-page anchors resolve on PyPI. PyPI renders Markdown with readme_renderer/cmarkgfm; heading ids are generated in recent Warehouse versions but this is not verified `[ASSUMED]`; the TestPyPI page is the check named in D-12, and the no-TestPyPI fallback cannot verify it. Mitigation that costs nothing: none required; if anchors fail on TestPyPI, replace the table-of-contents anchors with plain text before the real upload (a README edit before the build).
- `pip install ailsa` (README:295) is a correct statement only after the upload and after the shiftpred decision; `pip install "ailsa @ git+https://github.com/steinbeck/ailsa.git"` at line 295-ish is the development install and works from GitHub.
- The license anchor `#license--citation` (double hyphen) depends on the heading text; keep as is.

### F5. Build tooling and timing
- `uv build` available (0.11.19); `hatch` is not installed; `twine` 6.2.0; `gh` ok. A pure-Python wheel/sdist build is a seconds-scale operation; if it unexpectedly exceeds a minute, run on Sheldon (`~/.local/bin/uv build` there, then `scp` back).
- Upload command (owner yes, D-13, explicit names, wheel first): `twine upload --repository pypi <fresh>/ailsa-0.1.0-py3-none-any.whl` then `twine upload --repository pypi <fresh>/ailsa-0.1.0.tar.gz`; never print the config; `--verbose` is fine. Verification: `curl -s https://pypi.org/pypi/ailsa/json` (print version/releases only), then on Sheldon `~/.local/bin/uv venv --python 3.12 /mnt/raid_drive/chris/ailsa-pypi-check-111 && ~/.local/bin/uv pip install --python /mnt/raid_drive/chris/ailsa-pypi-check-111/bin/python ailsa==0.1.0 && .../bin/ailsa --version` (use a name/folder outside the checkout, outside `.planning`). PyPI index propagation may need a minute; use `--no-cache`.

## G. Planning documents rename (REPO-03)
Current-state mentions to update (line numbers are today's; history stays):
- `.planning/PROJECT.md`: line 1 title `# lucy-ng` -> `# AILSA`; line 7 description "Lucy-ng is an AI-agent skill..." -> current-state sentence; line 21 ("Repository and hosts" goal text, update to done/present as appropriate at phase end). Lines 15-20, 31, 38, 50, 59, 64, 87 are historical milestone goal/outcome text (v11.0 rename goal at 15-21 describes the rename itself and may keep the old name as the object of the sentence), leave.
- `.planning/STATE.md`: line 16 `# lucy-ng State` -> `# AILSA State`. Lines 38, 75, 104, 110-112, 116, 267, 279, 372, 391, 440 are history or handover details (file names of notes keep their names; Sheldon old path facts stay); the "Hier weitermachen" block gets rewritten at phase end anyway. Frontmatter is auto-managed (`gsd_state_version`, `milestone_name` already "AILSA Rename").
- `.planning/ROADMAP.md`: line 1 `# lucy-ng Roadmap` -> `# AILSA Roadmap`; lines 46, 65, 85, 135, 141, 192, 221, 239-248 are phase text of past milestones (leave).
- `.planning/config.json`: `"project": "lucy-ng"` -> `"ailsa"` (single key; do not change other keys, `milestone_version`/`milestone_name` there are stale v5.0 values: out of scope, mention only).
- `~/.claude/projects/-Users-steinbeck-Dropbox-develop-lucy-ng/memory/MEMORY.md`: line 1 `# Lucy-ng Project Memory` -> `# AILSA Project Memory` (memory index; edit the copy in the new key; the "Current State" bullets that say "lane runs on vitus..." need a path update in the same edit: `~/Dropbox/develop/ailsa`). The Overview line 4 mentions the repo path `/Users/steinbeck/Dropbox/develop/lucy-ng`: update to the new path in the copy.
- `.planning/CASE-DATASET-IDENTITIES.md` (git-ignored): name mention at line 4 only. `.planning/CASE-UAT-LOG.md` (git-ignored): lines 19 and 132. Report only; the edit is a plain title/mention replacement; do not display content. Both files are in `.gitignore` (lines 80-81), so edits never reach git.
- Also tracked: `.planning/.continue-here.md:238,333` (Sheldon path of the old checkout) and `.planning/research/ARCHITECTURE.md:368,370` (absolute Mac paths in a research citation): leave (historical), unless the owner wants them touched.
- `CLAUDE.md` (repo) mentions the skill CHANGELOG at the wrong path (`references/CHANGELOG.md`); one-line fix recommended in the same commit as the root CHANGELOG, together with a pointer line for the root `CHANGELOG.md`.
- No `rm`/`sed -i` for subagents: use the Edit tool for each line.

## H. Infographic deck
- `docs/infographics/build.py` stale values: line 512 (`<h2>Blind on 256 public datasets: 70.3 % solved at rank 1</h2>` -> 71.1 %), line 533 (`180 / 256` and `70.3 %`), line 534 (`191 / 256` and `74.6 %` -> `193 / 256` and `75.4 %`), line 574 (`70.3` and `180 / 256 ·`). Source of truth `docs/BENCHMARK.md` lines 64, 265-266: 182/256 = 71.1 %, 193/256 = 75.4 % (of reported runs 78.8 % and 83.5 %). The blind subset (171/242 = 70.7 %, BENCHMARK.md:287) does not appear on the slides; no change needed there. The slide-8 test count `1372` (line 573) should be refreshed to the real count; get it from Sheldon (`pytest --collect-only -q | tail -1`, not on vitus) and compare with the value used by the current README/tests to avoid inventing a number. `docs/infographics/README.md` slide 6 text says "69.1 % rank 1 on 256 public datasets": also stale text in the README itself (not generated), update to 71.1 %. Check slide 8's other numbers (DB size, HOSE count 7,971,325, 1,113,527 compounds) against CLAUDE.md "Database Reference" while there (grep shows no stale `1,113`/`7,971` hits in build.py, so they may be absent or formatted differently: check by reading the slide-8 block).
- Rebuild: `cd docs/infographics && python build.py` (rewrites `deck.html`, needs no RDKit because `structures.json` is cached); PDF export: `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --print-to-pdf="ailsa-infographics.pdf" "file://$PWD/deck.html"`. Chrome is installed on vitus. Expected time: build.py instantaneous; headless print a few seconds `[ASSUMED]`; run in one call each and do not leave a Chrome process behind (`pgrep -fl "Google Chrome"` after). Commit `build.py`, `deck.html`, `ailsa-infographics.pdf` together, before the tags. Never edit `deck.html` by hand. No compound identities on the slides: CASE1-9 slide 7 is existing content (nmrXiv IDs and names are already public there per earlier phases); do not add anything new.

## I. Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (project venv `~/.venvs/ailsa-pinned`), `pytest.ini_options` in `pyproject.toml` (`testpaths = ["tests"]`, `addopts = "-v --tb=short"`, `pythonpath = ["src"]`) |
| Config file | `pyproject.toml`; GSD test command in `.planning/config.json` `workflow.test_command` |
| Quick run command | `$HOME/.venvs/ailsa-pinned/bin/python -m pytest tests/test_skill_lite.py tests/test_skill_frontier.py tests/test_skill_files_unchanged.py tests/test_cli_skill.py tests/test_skill_frontier_record.py tests/test_freeze.py tests/test_benchmark_scripts.py tests/test_cli_database_help.py -q` (the configured command; run with `PATH="$HOME/opt/ailsa-bin:$PATH"`) |
| Full suite command | `pytest` **on Sheldon** in the new checkout (`.venv/bin/python -m pytest`), never on vitus (over a minute). Linters: `ruff check src tests`, `mypy src/ailsa` also on Sheldon if they exceed a minute; `ruff` alone is fast. |

The quick command already contains `tests/test_benchmark_scripts.py` (where watchdog tests live) and `test_cli_skill.py`; it does **not** contain the new entry-point test, the `has_dataset` test or `test_team_driver.py`. Add the new test files to the quick list in `.planning/config.json`, or run them explicitly per task.

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| REPO-01 | origin URL points to `steinbeck/ailsa` (local); new Sheldon checkout `origin` | manual check + scripted assertion | `git remote -v` (vitus); `ssh sheldon 'git -C /mnt/raid_drive/chris/ailsa remote -v'` | n/a, evidence in SUMMARY |
| REPO-02 | no live path to the old folder besides the bridge; links/`.pth` re-pointed | manual-scripted | `readlink` of the 8 skill links, `cat _editable_impl_ailsa.pth`, `ls -la ~/Dropbox/develop \| grep -i "lucy-ng\|ailsa"`, `launchctl list \| grep -ci lucy` (= 0), plist moved away | n/a |
| REPO-02 | `ailsa` still importable/working after re-install | smoke | `PATH=... ~/.venvs/ailsa-pinned/bin/ailsa --version && ailsa lsd check` | n/a |
| REPO-03 | planning docs speak the new name; history untouched | grep-based | `grep -n "^# " .planning/PROJECT.md .planning/ROADMAP.md .planning/STATE.md`, `python -c "json..."` for `config.json`; `git diff --stat -- .planning/phases .planning/milestones` empty | n/a |
| REPO-04 | tags exist, annotated, same commit | manual/owner | `git for-each-ref refs/tags/v11.0 refs/tags/v0.1.0 --format='%(objecttype) %(*objectname)'` equal | n/a |
| D-14 | no `lucy` entry point / symbol | unit | `pytest tests/test_cli_entry_points.py -x` (new) | Wave 0 |
| Todo | watchdog relaunch guard | unit | `pytest tests/test_benchmark_scripts.py -k "relaunch" -x` | Wave 0 |
| Todo | `has_dataset` case-insensitive | unit | `pytest tests/test_blind_case_batch.py -x` (new, or `-k has_dataset`) | Wave 0 |
| D-05 | `REMOTE_REPO` is the new path, `_KEEP` cleaned | unit | `pytest tests/test_benchmark_scripts.py -k "remote or old_name" -x` | partly exists (add assertion) |
| D-07 | parity clean + proof run correct at rank 1 | integration (Sheldon) | `ailsa parity check --remote sheldon --remote-ailsa /mnt/raid_drive/chris/ailsa/.venv/bin/ailsa --remote-database ... --remote-fragments ...` exit 0, no waivers; DEMO1 run graded by InChIKey first block | n/a |
| PKG-01 | wheel/sdist clean; `twine check` passes; install works | integration | `twine check <wheel> <sdist>`; fresh venv on Sheldon `uv pip install` + `ailsa --version` | n/a |
| PKG-01 | `pip install ailsa` gives 0.1.0 from PyPI | owner-gated | after the yes, per F5 | n/a |
| Deck | build.py values match BENCHMARK.md | grep | `grep -n "180\|70.3\|191\|74.6" docs/infographics/build.py` returns nothing | n/a |

### Sampling Rate
- **Per task commit:** the quick command above plus the new test files (each well under a minute on vitus; if `test_benchmark_scripts.py` ever exceeds ~1 min, run it on Sheldon).
- **Per wave merge:** quick command plus `ruff check src tests`.
- **Phase gate:** full `pytest` on Sheldon in the new checkout (confirms the new venv, including the formerly red `lucy_ng`-remnant test now green in a clean venv), `mypy src/ailsa` there, then `/gsd:verify-work`.

### Wave 0 Gaps
- [ ] `tests/test_cli_entry_points.py` — D-14 (replaces `tests/test_cli_deprecated_alias.py`, which is removed in the same commit)
- [ ] `tests/test_blind_case_batch.py` (or additions) — `has_dataset` file-name cases; module is loaded via `sys.path` insertion of `tests/case-benchmark` as other tests do (see how `tests/test_team_driver.py` imports `blind_case_batch`)
- [ ] relaunch-guard tests in `tests/test_benchmark_scripts.py`
- [ ] assertion for the new `REMOTE_REPO` and removal of the old `_KEEP` entry
- [ ] quick-command update in `.planning/config.json` if the new files should be in the standard run (note: config.json is also edited for REPO-03; one edit)

### Manual / owner checks (not automatable)
Public push of the commits, the two tag pushes, the GitHub release page, the TestPyPI page review (rendering, anchors), the real PyPI upload, the folder rename and lane restart in the new folder, the Dropbox behaviour on the laptop after the rename. The owner's decisions on the shiftpred dependency and the TestPyPI token precede W4.

## Security Domain

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes (credentials handling) | PyPI token only via `~/.pypirc`, never printed/copied/logged; `twine upload` without `--verbose` leaking nothing; no tokens in tracked files or in the scratchpad |
| V3 Session Management | no | — |
| V4 Access Control | yes (answer keys stay on vitus; private data folders) | grading on vitus; Sheldon holds blind copies only; `chmod`/ownership of the new checkout like the old one |
| V5 Input Validation | limited | unchanged code; watchdog arguments already validated by `_MODEL_RE`/`_GLOB_RE` |
| V6 Cryptography | no | md5/sha256 checks already in the DB download |
| Supply chain (release) | yes | built artefacts inspected before upload; explicit file names; the dependency pin on shiftpred resolved before upload; no postinstall scripts (pure Python, hatchling) |

| Threat pattern | STRIDE | Mitigation |
|----------------|--------|-----------|
| Leaking compound identities, dataset mapping, relay/host details or the old name into the public repo, release page or wheel | Information disclosure | `leak_check.sh` on the push range **and** on release-note/CHANGELOG/wheel text; owner reads the scan result before saying yes; no `--force`, no history rewrite |
| Publishing a broken or wrong artefact (burned version number) | Tampering/Repudiation | TestPyPI or the Sheldon wheel-install fallback first; wheel before sdist; artefact contents listed; the version can never be reused |
| Stale `dist/` uploaded by mistake | Tampering | build into a fresh folder; upload by explicit path |
| Credential in a public tool output | Information disclosure | never `cat ~/.pypirc`; report only section names |
| Global user state repointed on the shared compute host breaks the fallback | Denial of service (demo) | documented rollback commands; switch step after the proof preconditions |

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| uv (vitus) | editable re-install, `uv build` | yes | 0.11.19 | pip |
| twine (vitus) | check/upload | yes | 6.2.0 | — |
| gh (vitus) | release page | yes (authenticated, ssh) | current | web UI by owner |
| hatch | `hatch build` (CLAUDE.md) | no | — | `uv build` |
| Google Chrome (vitus) | deck PDF | yes | installed in `/Applications` | — |
| Sheldon: git, uv | clone, `uv sync` | yes | git 2.53.0, uv 0.9.26 (`~/.local/bin`) | — |
| Sheldon: GitHub HTTPS | clone | yes (`ls-remote` answered) | — | bundle (B5 a) |
| Sheldon: LSD/outlsd 3.5.3 | runs | yes (`/home/chris/opt/LSD-3.5.3`) | 3.5.3 | — |
| Sheldon: Claude Code CLI 2.1.332 pinned copy | runs | yes (existing, watchdog preflight checks) | 2.1.332 | — |
| Sheldon free space | clone + venv (~1.5 GB) | yes | 14 TB free on `/mnt/raid_drive` | — |
| Sheldon load | proof run | busy (load ~32 of 80 threads, 2026-12-15 11:40) | — | check `uptime` before the proof run |
| TestPyPI token | D-12 | **no** (no `[testpypi]` in `~/.pypirc`) | — | local fresh-venv wheel check (F1) |
| `shiftpred` on PyPI | PKG-01 | **no** (404) | — | owner decision, Open Questions 1 |
| Network access of Sheldon to PyPI | clean-install check | not tested (read-only constraint) | — | tested at install time |

**Missing with no fallback:** none blocks the phase except the shiftpred decision (blocks only PKG-01's PyPI step).
**Missing with fallback:** TestPyPI token, `hatch`.

## Common Pitfalls

### Pitfall 1: Uploading an uninstallable package
**What goes wrong:** upload succeeds, `pip install ailsa` fails on `shiftpred==1.2.0`; the version is burned.
**Why:** PyPI does not validate that dependencies exist. **Avoid:** resolve the shiftpred dependency first and verify in a fresh venv that `pip install` of the built wheel plus only PyPI resolves (`uv pip install --no-cache <wheel>` without the git requirement must succeed).
**Warning signs:** "No matching distribution found for shiftpred".

### Pitfall 2: Parity fails on `code.tree_hash` or `tools.lsd.version`
**What:** new checkout at an older commit than vitus, or `~/opt/ailsa-bin` not first on PATH. **Avoid:** staging push after every commit; export PATH in every parity/watchdog command; do not waive.

### Pitfall 3: Global state flips under the old checkout
**What:** bootstrap or manual `skill install` / `~/.local/bin/ailsa` re-pointing makes the "fallback" point at the new tree. **Avoid:** do the switch as one sequence with the rollback commands written down; confirm with `ls -la ~/.claude/commands/ailsa` on Sheldon.

### Pitfall 4: Memory not found after restart
**What:** key mismatch (typo, copy done before the last memory edits, started via the bridge). **Avoid:** re-sync right before the rename; verify the new key gets the new transcript; the first prompt names the STATE block.

### Pitfall 5: Watchdog relaunches a skipped case (the todo)
**What/avoid:** see section C; also remember `summary.tsv` exists for skipped cases and is the first place to look.

### Pitfall 6: Dropbox reacting to the rename and the symlink
**What:** a 10 GB folder renamed under Dropbox, a symlink with an absolute target breaking on the laptop. **Avoid:** relative symlink; check sync status before and after; do the rename as the very last, single sequence.

### Pitfall 7: Leaking the old name or identities in outward text
**What:** CHANGELOG/release note/README mention `lucy-ng`; wheel carries private strings. **Avoid:** D-08, leak scan on text of all outward artefacts, owner reads counts before the push.

### Pitfall 8: `rm`/`sed -i`/stash habits
**What:** subagent rules forbid them. **Avoid:** Edit tool for line changes, `mv` to an archive folder instead of delete (e.g. the LaunchAgent plist), fresh folders instead of cleaning `dist/`.

## Code Examples

### Relaunch guard (shape, to be written test-first)
```python
# scripts/uat_watchdog.py -- next to halt_on_early_failures
def halt_on_relaunch(launched: list[str], batch: list[str]) -> None:
    """Halt when a case this watchdog already launched comes back pending unchanged."""
    again = [c for c in batch if c in launched]
    if again:
        raise Halt(
            f"{', '.join(again)} was launched before and left no result; launching it again "
            "would repeat the same outcome. Look at <results>/summary.tsv (a skip(no-dataset) "
            "line names a missing dataset file) and the chunk log, fix the cause, then restart "
            "the watchdog.")
```
Call it in `main()` after `batch = pending[: args.chunk]` and before `launch(...)`.

### Case-insensitive dataset check
```python
# tests/case-benchmark/blind_case_batch.py
_FORMULA_NAMES = {"molecular-formula.txt", "molecularformula.txt"}

def has_dataset(cdir):
    try:
        return any(p.is_file() and p.name.lower() in _FORMULA_NAMES for p in Path(cdir).iterdir())
    except OSError:
        return False
```

### Staging push and switch on the compute host
```bash
# vitus, after the clone exists on Sheldon
git push sheldon:/mnt/raid_drive/chris/ailsa HEAD:refs/heads/staging
# Sheldon
git -C /mnt/raid_drive/chris/ailsa checkout -B proof staging
```

### Fresh build on vitus
```bash
uv build --out-dir "$SCRATCH/ailsa-0.1.0-dist"      # fresh, empty folder
twine check "$SCRATCH/ailsa-0.1.0-dist/ailsa-0.1.0-py3-none-any.whl" "$SCRATCH/ailsa-0.1.0-dist/ailsa-0.1.0.tar.gz"
```

### Release (owner wave)
```bash
git tag -a v11.0  -m "v11.0 AILSA: first release under the name AILSA" <commit>
git tag -a v0.1.0 -m "ailsa 0.1.0" <commit>
git push origin master v11.0 v0.1.0
gh release create v0.1.0 --title "AILSA 0.1.0 (milestone v11.0)" --notes-file <release-notes.md> --verify-tag
```

## State of the Art

| Old | Current | Impact |
|-----|---------|--------|
| `hatch build` (CLAUDE.md) | `uv build` (hatch not installed) | use `uv build`; correct CLAUDE.md line if touched |
| Upload with API token via `~/.pypirc` | Trusted publishing exists | deferred by the owner |
| `lucy` console alias | removed in this phase | first public release has only `ailsa` and `ailsa-hook` |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | A lane started through the bridge resolves to the new `ailsa` memory key (getcwd is physical) | A1 | Memory looks empty; start in the real path and verify |
| A2 | `uv pip install -e` from the new path rewrites the `.pth` and drops the stale `lucy` script | A4 | A stale `bin/lucy` remains; harmless but must be reported (no `rm` allowed) |
| A3 | `uv sync --frozen` reproduces the old venv exactly | B1 | Parity would show a version diff; compare with `ailsa parity` before the proof run |
| A4 | Dropbox handles the rename of a 10 GB folder as a move and the relative symlink syncs as a link | A7 | Re-upload or a dangling link on the laptop; check Dropbox status |
| A5 | PyPI renders in-page anchors for README headings | F4 | A few broken anchors on the page; replace with plain text before the real upload |
| A6 | Only `has_dataset` gates the formula file name (no shell script reads the exact name) | C | A second case-sensitive reader would keep skipping; grep before closing |
| A7 | `uv build` finishes in seconds; headless Chrome PDF in seconds | F5, H | Run on Sheldon / re-run |
| A8 | The wheel-first upload catches an auth error before anything is published | F1 | Minor; a failed sdist upload after a good wheel is also recoverable (re-upload sdist only) |

## Open Questions (RESOLVED)

All six questions were answered by the owner or settled in CONTEXT.md after research; each answer below says where the
plans implement it.

1. **`pip install ailsa` cannot work yet because the shift-predictor package is not on PyPI.**
   Worth: the PyPI upload is the end of the phase and cannot be undone; the version number 0.1.0 can be used once. Today `pyproject.toml` demands `shiftpred==1.2.0`, and PyPI has no such package (it exists only on GitHub). Anyone running `pip install ailsa` would get an error.
   - Option A: publish shiftpred 1.2.0 on PyPI first (his own project, separate small release; name is free). Then AILSA stays as it is and `pip install ailsa` just works. Costs a second release outside this phase.
   - Option B: take shiftpred out of the required dependencies and tell users in README/INSTALLATION to install it from GitHub as a second step. Fast, nothing else to publish; `pip install ailsa` works but prediction needs the extra step until shiftpred is on PyPI.
   - RESOLVED: Option A, per CONTEXT.md D-16. shiftpred 1.2.0 goes on PyPI first (tag v1.2.0, unchanged), published by the
     shiftprediction lane on request from this lane (request sent at the start of execution, plan 05; paste-ready text
     for that lane in plan 09's owner message). This lane does not edit or upload shiftpred itself. If shiftpred 1.2.0 is
     not resolvable from pypi.org when the PyPI plan runs, the ailsa upload is recorded as deferred with the next step,
     not forced (plans 08 and 10).
2. **TestPyPI token.** `~/.pypirc` holds only the real PyPI section. TestPyPI needs its own account/token (free, a few minutes). Without it the plan falls back to installing the built wheel in a clean environment on Sheldon, which checks that the package is complete but cannot show how the PyPI page and its in-page links render. Ask whether he wants to create the token.
   - RESOLVED: no TestPyPI, per CONTEXT.md D-17. Replaced by the offline-equivalent checks (`twine check --strict`,
     README rendering with `readme_renderer`, a check of every README link and anchor, clean-venv install of the built
     wheel on the compute host with dependencies from the real PyPI) in plan 08. Known gap, recorded in plan 08's
     SUMMARY: the live PyPI page itself is only seen after the real upload. The real upload still needs the owner's yes.
3. **Global side effects on Sheldon at the switch.** To make the proof run real, `~/.local/bin/ailsa` and the skill links on Sheldon must point to the new checkout, so the old checkout is then a fallback only by re-running two commands (written into the plan). Confirm he accepts that from the moment the proof run starts, not after the demo.
   - RESOLVED: immediate switch, per CONTEXT.md D-06. The old checkout `/mnt/raid_drive/chris/lucy-ng` stays untouched
     as the demo fallback; the two commands to fall back are written into the plan and the demo's private README.
4. **Handover after restart.** The `/uebergabe` note will not load automatically in the restarted lane (the hook only fires after `/clear` and `/compact`). The plan prints the first prompt to paste instead; confirm that is fine.
   - RESOLVED: covered by plan 11. The orchestrator's post-steps after phase.complete end with a German message to
     Christoph that carries the exact first prompt for the restarted lane.
5. **`hatch build` in the repo CLAUDE.md** is not installed on vitus; correct the line to `uv build`? (Small; default yes.)
   - RESOLVED: yes (default), covered by plan 07.
6. **Release page attached to which tag?** Recommendation: `v0.1.0` (matches PyPI), title naming `v11.0`.
   - RESOLVED: release page on `v0.1.0` with a title naming `v11.0`, covered by plan 09.

## Sources

### Primary (HIGH confidence)
- Local inspection on vitus and Sheldon, 2026-12-15 (files named inline): `pyproject.toml`, `src/ailsa/cli/{main,skill,__init__}.py`, `src/ailsa/record/parity.py`, `scripts/{uat_watchdog.py,bootstrap_case_host.sh}`, `tests/case-benchmark/{blind_case_batch,team_driver}.py`, `tests/test_benchmark_scripts.py`, `tests/test_cli_deprecated_alias.py`, `docs/{SERVER_BOOTSTRAP,BENCHMARK}.md`, `docs/infographics/{README.md,build.py}`, `~/.claude/hooks/uebergabe-laden.py`, venv and LaunchAgent files.
- PyPI JSON API (`pypi.org/pypi/ailsa/json`, `/shiftpred/json`, `/nmrglue/json`), TestPyPI (`test.pypi.org/pypi/ailsa/json` 404).

### Secondary (MEDIUM confidence)
- https://code.claude.com/docs/en/memory (auto memory location); https://code.claude.com/docs/en/claude-directory
- https://help.dropbox.com/en-us/sync/symlinks (symlink behaviour)
- https://keepachangelog.com (changelog format), https://packaging.python.org/en/latest/specifications/pyproject-toml/

### Tertiary (LOW confidence)
- Community posts on `autoMemoryDirectory` precedence (not the official page).

## Metadata

**Confidence breakdown:**
- Standard stack / tooling: HIGH — versions and availability observed directly.
- Mac move and host build: HIGH for file facts; MEDIUM for Claude Code key resolution through a symlink and Dropbox behaviour (flagged `[ASSUMED]`).
- Watchdog/harness fix: HIGH — code read; test shape copied from an existing test.
- PyPI: HIGH on the blocker (404 observed); MEDIUM on README rendering.

**Research date:** 2026-12-15
**Valid until:** 2026-12-22 for host state (Sheldon load, HEAD hashes change daily); the PyPI facts stay valid until shiftpred is published.
