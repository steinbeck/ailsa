---
phase: 111-repository-and-hosts
plan: 11
subsystem: hosts
tags: [mac, folder-move, memory, launchagent, lanes]
requires: [111-10]
provides:
  - working copy at ~/Dropbox/develop/ailsa with the bridge link lucy-ng -> ailsa
  - auto-memory under the new key, editable install and skill links on the new path
  - obsolete LaunchAgent removed; other lanes informed
affects: []
key-files:
  created:
    - .planning/phases/111-repository-and-hosts/111-11-SUMMARY.md
  modified:
    - .planning/STATE.md
decisions:
  - "Lane messages by SendMessage (faulon-ng, shiftprediction) and by file (paper lane); the laptop's admin lane is not reachable from vitus, so its note goes into the final message to the owner"
metrics:
  tasks: 3
  completed: 2026-12-15
---

# Phase 111 Plan 11: The lane moves

## Task 1: LaunchAgent, Mac paths, other lanes

- LaunchAgent `de.doktor-steinbeck.lucyng-uat-watchdog`: confirmed not loaded and no process of it running, then its
  plist deleted (D-04, owner's yes in the discussion); its log stays.
- Mac path audit (private record): no live reference to the old folder in LaunchAgents, crontab, Claude settings
  and hooks, shell profiles, `~/opt/ailsa-bin` or the `~/case-eval` scripts. herdr's session file names the old
  folder as this pane's working directory (kept valid by the bridge). The owner's `~/.claude/settings.json` holds a
  `Bash(lucy *)` permission rule that is now unnecessary; not edited (his file).
- Messages (D-03), each with old and new path, the bridge, and that lane's own list of affected files:
  - paper lane: file `~/Dropbox/develop/ailsa-paper/.planning/answers-from-lucy-ng-2026-12-15-folder-move.md`
    (ends with `END`; 12 files there name the old path, the live ones listed with line numbers);
  - faulon-ng: SendMessage (three live places: the reranker default table path, its test, an export script's
    usage line; spike and research scratch files are history);
  - shiftprediction: SendMessage (one note file);
  - Herdr admin lane on the laptop: not reachable from vitus (the laptop is not a saved herdr machine); its only
    reference is a historical table row in the lane-move guide, so the note goes into the final message.

## Task 2: memory index, memory copy, handover

- `MEMORY.md`: title `# AILSA Project Memory`, the overview names `/Users/steinbeck/Dropbox/develop/ailsa` and the
  bridge, one dated bullet for Phase 111.
- Memory copied to `~/.claude/projects/-Users-steinbeck-Dropbox-develop-ailsa/memory/`; both copies identical. The old
  key stays as backup.
- STATE.md: new German block "Phase 111 (Repository und Rechner): Ausführung erledigt; …" with what moved where,
  the release, the first checks for the restarted lane, seven open decisions written out, small tasks and pitfalls.
- Handover note (draft) at the hook's path for this pane; the restarted lane gets a pasted first prompt, because
  the hook only fires after `/clear` or `/compact`.

## Task 3: the move

- Preconditions: no watchdog, target free, clean tree; final memory sync.
- `mv ~/Dropbox/develop/lucy-ng ~/Dropbox/develop/ailsa`; bridge `~/Dropbox/develop/lucy-ng -> ailsa` (relative).
- Editable re-install: `_editable_impl_ailsa.pth` = `/Users/steinbeck/Dropbox/develop/ailsa/src`.
- Skill re-link: all eight links resolve into `/Users/steinbeck/Dropbox/develop/ailsa/src/ailsa/skills/`.
- Memory re-synced (identical).
- Checks from the new path: `ailsa --version` 0.1.0; `ailsa lsd check` LSD and outlsd available; no `bin/lucy`;
  `origin` = `git@github.com:steinbeck/ailsa.git`; clean tree; entry-point, skill-CLI and skill-file tests pass.

**Still open after this plan (orchestrator post-steps after phase verification and phase.complete):**
1. STATE line "Phase 111 abgeschlossen", local commit.
2. Memory bullet to "abgeschlossen" (the last memory write).
3. Final memory re-sync to the new key, `diff -rq` empty.
4. Handover note finalised.
5. German message to Christoph with the restart instructions and the first prompt.

## Self-Check: PASSED
