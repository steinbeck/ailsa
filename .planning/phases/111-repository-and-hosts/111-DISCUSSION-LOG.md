# Phase 111: Repository and hosts - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-15
**Phase:** 111-repository-and-hosts
**Areas discussed:** Mac folder move, compute-host checkout, tag and release note, PyPI upload; folded todos

---

## Folded todos

| Option | Description | Selected |
|--------|-------------|----------|
| Watchdog repair | Relaunch loop on a skipped case (122 launches in the rehearsal) and case-sensitive formula file name; the watchdog file changes anyway | ✓ |
| Deck update | Slides still show 180 instead of 182 of 256; done before the tag so v11.0 carries a current deck | ✓ |
| Nothing | Keep the phase to the pure move | |

**User's choice:** both folded.

---

## Mac folder move

| Option | Description | Selected |
|--------|-------------|----------|
| Temporary bridge | Old path stays as a symlink to the new folder; removed later with a yes | ✓ |
| Hard cut | No symlink; other lanes' references break until they update | |
| Permanent bridge | Symlink stays for good | |

| Option | Description | Selected |
|--------|-------------|----------|
| Lane moves last | Lane prepares memory, skill links, venv, handover; renames the folder as its last action; owner restarts the lane | ✓ |
| Owner runs a script | Lane prepares a move script; owner closes the lane, runs it, restarts | |
| Herdr admin lane | The admin lane on the laptop performs the move | |

| Option | Description | Selected |
|--------|-------------|----------|
| Message, they edit | Each lane gets old/new path and its file list, edits its own files | ✓ |
| Edit directly | This lane edits other lanes' files | |

| Option | Description | Selected |
|--------|-------------|----------|
| Delete | Obsolete LaunchAgent for the September re-run removed | ✓ |
| Repoint | Keep it unloaded, pointing at the new path | |

**Notes:** the private test-data folder keeps its old name (stated, not objected to).

---

## Compute-host checkout

| Option | Description | Selected |
|--------|-------------|----------|
| Fresh clone | New checkout under the new name with a new venv and parity check; old one untouched until a yes to delete | ✓ |
| Rename + repair | Rename the old folder and rebuild its venv | |

| Option | Description | Selected |
|--------|-------------|----------|
| After the demo | Only non-disruptive steps before the group meeting on Wed 2026-12-16 | |
| Immediately | Switch everything now; the demo would fall back to the rehearsal report if something breaks | ✓ |

| Option | Description | Selected |
|--------|-------------|----------|
| Parity + short run | Parity check plus one real CASE run through the watchdog (~15 min, ~1 % quota) | ✓ |
| Parity only | No quota, but the watchdog path is first exercised at the next real run | |

**Notes:** after the owner chose "immediately", the lane announced that the proof run will use the demo dataset, so the
chain shown live on Wednesday runs once on the new paths beforehand.

---

## Tag and release note

| Option | Description | Selected |
|--------|-------------|----------|
| Neutral, no old name | "First release under the name AILSA" | ✓ |
| One sentence "formerly lucy-ng" | Helps people who know the old name | |

| Option | Description | Selected |
|--------|-------------|----------|
| Both tags | v11.0 and v0.1.0 on the same commit | ✓ |
| Only v11.0 | Package version named in the note | |
| Only v0.1.0 | Milestone tag series breaks | |

| Option | Description | Selected |
|--------|-------------|----------|
| Release page + CHANGELOG | GitHub release page plus a new root CHANGELOG.md | ✓ |
| Only tag + CHANGELOG | No release page | |

| Option | Description | Selected |
|--------|-------------|----------|
| Later, with the paper | Zenodo DOI for the release that accompanies the paper | ✓ |
| Now with v11.0 | DOI for this release | |

---

## PyPI upload

| Option | Description | Selected |
|--------|-------------|----------|
| In this phase, last | TestPyPI first, real upload after an explicit yes | ✓ |
| Later, separate task | Phase ends with tags and release page | |

| Option | Description | Selected |
|--------|-------------|----------|
| Lane uploads after the yes | Stored credential checked first; new token from the owner if invalid | ✓ |
| Owner uploads | Lane prepares files and command | |
| Automatic via GitHub | Trusted publishing; extra setup, owner enables it on PyPI | |

| Option | Description | Selected |
|--------|-------------|----------|
| Remove before upload | First public package installs no command under the old name | ✓ |
| Keep | One release with a warning, as decided in October | |

---

## Claude's Discretion

- Release note and CHANGELOG wording; renaming inside planning files and the memory index; whether to build the new
  compute-host checkout with the documented bootstrap script; how unpushed commits reach the compute host before the
  public push; which tracked files with the old compute-host path change.

## Deferred Ideas

- Zenodo software DOI with the paper release; trusted publishing; removal of bridge symlink, old checkout and old
  auto-memory directory (each with a yes); remaining silent legacy fallbacks; template distribution to the laptop.
