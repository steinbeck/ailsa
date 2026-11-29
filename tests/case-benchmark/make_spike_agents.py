#!/usr/bin/env python3
"""Build the `--agents` JSON and the fence text for the named-helpers spike route.

The four specialists of the packaged CASE skill keep their real instructions and tools; each
gets SendMessage in addition, so that a headless run can let them message each other by name.
This script only READS the skill files (src/ailsa/skills is guarded by a hash test and is
never edited); the outputs go to files the caller names, which must lie outside the skill
folder and outside any git work tree.

Usage:
    make_spike_agents.py --out-agents agents.json --out-fence fence.txt [--skill-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SPECIALISTS = (
    "ailsa-nmr-chemist",
    "ailsa-lsd-engineer",
    "ailsa-solution-analyst",
    "ailsa-devils-advocate",
)

NAMED_HELPERS_FENCE = """\
NAMED-HELPERS EXECUTION: this is a non-interactive run. Spawn each specialist with the Agent \
tool as a named background agent, with the names nmr-chemist, lsd-engineer, solution-analyst \
and devils-advocate, and keep all four for the whole run. The specialists message each other \
directly by name with SendMessage: the LSD engineer sends each solver round to the devil's \
advocate, who answers the LSD engineer directly; anyone may ask the NMR chemist. Background \
agents finish before the session exits, so waiting for their messages is allowed. The run must \
be settled before you stop: `ailsa run finalize` with an outcome the evidence justifies, then \
`ailsa run close --reason "result declared"`, or `ailsa run close --reason ...` without a \
result when none can be declared. Never delete files."""


def default_skill_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "src" / "ailsa" / "skills" / "ailsa" / "agents"


def parse_agent(text: str) -> dict:
    """Split a specialist file into frontmatter fields and body (known shape only)."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError("no frontmatter")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise ValueError("frontmatter is not closed") from None
    fields: dict = {}
    key = None
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line.startswith((" ", "\t")):
            chunk = line.strip()
            if chunk.startswith("- ") and isinstance(fields.get(key), list):
                fields[key].append(chunk[2:].strip())
            elif isinstance(fields.get(key), str):
                fields[key] = (fields[key] + " " + chunk).strip()
            continue
        name, _, value = line.partition(":")
        key = name.strip()
        value = value.strip()
        if value in (">", "|"):
            fields[key] = ""
        elif value == "":
            fields[key] = []
        else:
            fields[key] = value
    body = "\n".join(lines[end + 1:])
    return {"fields": fields, "body": body}


def build_agents(skill_dir: Path) -> dict:
    agents = {}
    for name in SPECIALISTS:
        parsed = parse_agent((skill_dir / f"{name}.md").read_text(encoding="utf-8"))
        fields, body = parsed["fields"], parsed["body"]
        if not body.strip():
            raise ValueError(f"{name}: empty instructions")
        raw = fields.get("tools") or []
        # `tools: Read, Bash` is a scalar line: split it, never list() its characters.
        tools = [t.strip() for t in raw.split(",") if t.strip()] if isinstance(raw, str) \
            else list(raw)
        if "SendMessage" not in tools:
            tools.append("SendMessage")
        entry = {"description": " ".join(str(fields["description"]).split()),
                 "prompt": body, "tools": tools}
        if fields.get("model"):
            entry["model"] = fields["model"]
        agents[name] = entry
    return agents


def _in_git_worktree(path: Path) -> bool:
    folder = path.parent if not path.is_dir() else path
    try:
        out = subprocess.run(["git", "-C", str(folder), "rev-parse", "--is-inside-work-tree"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return out.stdout.strip() == "true"


def _refuse_target(target: Path, skill_dir: Path) -> None:
    resolved = target.resolve()
    root = skill_dir.resolve()
    if resolved == root or root in resolved.parents:
        raise SystemExit(f"refusing to write inside the skill folder: {target}")
    if _in_git_worktree(resolved):
        raise SystemExit(f"refusing to write into a git work tree: {target}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--skill-dir", type=Path, default=default_skill_dir(),
                   help="the packaged specialist files (read only)")
    p.add_argument("--out-agents", type=Path, required=True)
    p.add_argument("--out-fence", type=Path, required=True)
    args = p.parse_args(argv)
    for target in (args.out_agents, args.out_fence):
        _refuse_target(target, args.skill_dir)
    agents = build_agents(args.skill_dir)
    args.out_agents.write_text(json.dumps(agents, indent=2) + "\n", encoding="utf-8")
    args.out_fence.write_text(NAMED_HELPERS_FENCE + "\n", encoding="utf-8")
    print(f"wrote {args.out_agents} ({len(agents)} agents) and {args.out_fence}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
