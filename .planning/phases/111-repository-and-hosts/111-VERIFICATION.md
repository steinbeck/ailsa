---
phase: 111-repository-and-hosts
verified: 2026-12-15T15:00:00Z
status: passed
score: 5/5 requirements verified
overrides_applied: 0
human_verification:
  - test: "Open https://pypi.org/project/ailsa/0.1.0/ in a browser and click the in-page README anchors (table of contents links)."
    expected: "Anchors jump to their headings (25 heading ids are produced locally by the same renderer)."
    why_human: "PyPI serves a bot-protection page to curl, so live-page anchors cannot be checked automatically (recorded as open in checks/upload.txt)."
---

# Phase 111: Repository and hosts - Verification Report

**Phase goal:** every place the project lives carries the new name, history untouched; tags v11.0 and v0.1.0 with a changelog entry; PyPI upload of 0.1.0.
**Status:** passed (the one browser check was done by the orchestrator in Chrome on 2026-12-15, see "Human verification required" below)
**Re-verification:** No, initial.

## Requirements coverage

All five IDs declared in the 11 PLAN frontmatters (REPO-01..04, PKG-01) appear in REQUIREMENTS.md; no orphaned IDs mapped to Phase 111.

| Req | Status | Evidence (checked directly) |
|---|---|---|
| REPO-01 | SATISFIED | `git remote -v` origin = `git@github.com:steinbeck/ailsa.git`; compute host (`sheldon`) checkout `origin` = `https://github.com/steinbeck/ailsa.git`; remote `HEAD` and host `rev-parse HEAD` are both 7813f59c (host is in sync with the pushed head). `gh release view v0.1.0` works under the new repo. |
| REPO-02 | SATISFIED | Real folder `~/Dropbox/develop/ailsa`; `~/Dropbox/develop/lucy-ng` is a symlink to it (intentional bridge). Editable `.pth` in `~/.venvs/ailsa-pinned` points to `/Users/steinbeck/Dropbox/develop/ailsa/src`. Skill links in `~/.claude/commands/ailsa` and `~/.claude/agents/ailsa-*.md` all target the new path. Old LaunchAgent plist is gone and no lucy-named agent remains. Memory directory `~/.claude/projects/-Users-steinbeck-Dropbox-develop-ailsa/memory/MEMORY.md` exists and carries the new path (old key kept as backup). Host: `~/.local/bin/ailsa` and the skill commands link resolve into `/mnt/raid_drive/chris/ailsa`; old checkout kept as fallback (documented, deliberate). |
| REPO-03 | SATISFIED | PROJECT.md, STATE.md, ROADMAP.md and MEMORY.md use the new name for current state. Remaining "lucy" occurrences in PROJECT.md/ROADMAP.md/STATE.md are historical milestone text (v9/v10 outcomes), the rename rationale and the documented fallback/rollback notes, which is what "history untouched" requires. Phase directories and milestones were not rewritten. Working tree clean apart from two untracked pre-existing folders. |
| REPO-04 | SATISFIED | `v11.0` (annotated) and `v0.1.0` both on origin; v11.0 peels to 9cb97d39, an ancestor of origin/master. GitHub release v0.1.0 is not a draft ("AILSA 0.1.0 (milestone v11.0)"). CHANGELOG.md has a `[0.1.0] - 2026-12-15` entry stating it is the first release under the name AILSA, without explaining the old name (D-08). |
| PKG-01 (PyPI half) | SATISFIED | PyPI JSON lists releases 0.0.1 and 0.1.0; 0.1.0 has exactly the wheel (sha256 24382b72...208c) and sdist (sha256 0fde1422...24b24e9c), which match the locally built `dist/` files byte for byte. Upload log and a clean install from PyPI on the compute host (ailsa 0.1.0, no lucy package) are recorded in private evidence `checks/upload.txt`. |

## Observable truths

| # | Truth | Status |
|---|---|---|
| 1 | GitHub repo named ailsa, local and host remotes point to it | VERIFIED |
| 2 | Local folder, venv, skill links, memory moved; old LaunchAgent removed | VERIFIED |
| 3 | Compute-host checkout and CLI/skill links on the new path, old results untouched | VERIFIED |
| 4 | Planning documents speak new name, history intact | VERIFIED |
| 5 | v11.0 + v0.1.0 tags, release page, changelog entry | VERIFIED |
| 6 | ailsa 0.1.0 on PyPI with the built artefacts | VERIFIED |

## Anti-patterns / notes

- Code-review fixes (commits after the pushed head 7813f59c, through 8297078c) exist locally only; by design pending the owner's yes for a public push. The tags point at the released commit, not these.
- Orchestrator post-steps (final STATE line, memory bullet, handover, owner message) intentionally open; STATE still says "executing" and is not counted.
- Remaining follow-ups recorded in STATE (delete old host checkout, remove the `lucy-ng` bridge symlink) are owner decisions after the demo, not gaps.
- Parity/proof evidence (`parity-111.json`, `proof-111.txt`: rank1_match=yes) exists in the private evidence folders; contents not reproduced here.

## Human verification required

**Resolved 2026-12-15 (orchestrator, real browser):** on https://pypi.org/project/ailsa/0.1.0/ all 11 README in-page anchors exist; PyPI prefixes heading ids with `user-content-` and rewrites the 42 in-page links to the same prefix, so the table-of-contents links work.

1. **PyPI page anchors** - see frontmatter. Low risk; renderer is the same one that passed `twine check` locally.

## Gaps summary

None. The phase goal is achieved; only the browser glance at the live PyPI page remains.

_Verifier: Claude (gsd-verifier)_
