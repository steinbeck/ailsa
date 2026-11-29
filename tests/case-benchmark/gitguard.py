"""Does a folder lie inside a git work tree? A failed check is "unknown", never "outside".

The benchmark scripts refuse to put blind work folders or private outputs into a repository:
Claude Code loads the CLAUDE.md of every parent folder, and the private sample must stay out of
version control. git can fail for reasons that say nothing about the folder (a repository of
another user with "detected dubious ownership", a broken config, a timeout); reading such a
failure as "not in a work tree" would open exactly the hole the check closes. So:

- a ``.git`` entry in the folder or any parent: ``inside`` (also when git is missing or refuses);
- git answers ``true``: ``inside``; ``false``, or exit 128 with "not a git repository":
  ``outside``; git not installed (and no ``.git`` above): ``outside``;
- any other git failure: ``unknown``; callers refuse it like ``inside``.

git runs with ``LC_ALL=C`` so that its message is the English one on every host.
blind_case_run.sh and blind_case_team.sh carry the same rules in shell (``git_state``).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

INSIDE = "inside"
OUTSIDE = "outside"
UNKNOWN = "unknown"


def _existing_folder(path: Path) -> Path:
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return probe if probe.is_dir() else probe.parent


def git_worktree_state(path: str | os.PathLike[str]) -> str:
    """``inside``, ``outside`` or ``unknown`` for ``path`` (which need not exist yet)."""
    folder = _existing_folder(Path(path).absolute())
    if any((d / ".git").exists() for d in (folder, *folder.parents)):
        return INSIDE
    env = dict(os.environ, LC_ALL="C", LANGUAGE="C")
    try:
        proc = subprocess.run(
            ["git", "-C", str(folder), "rev-parse", "--is-inside-work-tree"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
    except FileNotFoundError:
        return OUTSIDE  # no git on this host, and no .git entry in any parent (checked above)
    except (OSError, subprocess.SubprocessError):
        return UNKNOWN
    if proc.returncode == 0:
        return INSIDE if proc.stdout.strip() == "true" else OUTSIDE
    if proc.returncode == 128 and "not a git repository" in proc.stderr:
        return OUTSIDE
    return UNKNOWN
