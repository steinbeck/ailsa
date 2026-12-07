#!/usr/bin/env python3
"""The database credit, stated once, checked in every file, switchable in one command.

The credit sentences below are the single source. `check` verifies that every listed file
carries them (Markdown links, HTML tags and line wraps are normalised away before comparing);
`set-licence cc0|cc-by-4.0` switches only the `licence: ...` segment in every listed source file,
so the licence answer from the COCONUT team is a mechanical change.

    python scripts/coconut_credit.py check --group docs
    python scripts/coconut_credit.py set-licence cc-by-4.0
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

ACTIVE_LICENCE = "cc0"

LICENCE_PHRASES = {
    "cc0": "CC0 as stated on the COCONUT download page",
    "cc-by-4.0": "CC BY 4.0",
}

CURRENT_CREDIT_TEMPLATE = (
    "COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., "
    "Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; "
    "https://coconut.naturalproducts.net, full SQL dump "
    "https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; "
    "licence: {licence}). COCONUT 13C shifts: predicted with shiftpred 1.2.0 "
    "(accurate tier, https://github.com/steinbeck/shiftpred), not measured."
)

HISTORY_SENTENCE = (
    "Versions 1–5 used the structures of an earlier COCONUT release; versions 1–4 used the "
    "predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449)."
)

OLD_CURRENT = "COCONUT structures: COCONUT v5"

# COCONUT is cited only with the NAR paper. The old publications are not cited anywhere.
# The patterns are assembled from pieces so that this file does not match its own search.
REQUIRED_CITATION = "10.1093/nar/gkae1063"
FORBIDDEN_PATTERNS = ("Soro" + "kina", "zenodo.533" + "6220", "s13321-020-" + "00478")

FILE_GROUPS: dict[str, list[str]] = {
    "docs": [
        "README.md",
        "CLAUDE.md",
        "docs/INSTALLATION.md",
        "docs/ARCHITECTURE.md",
        "docs/USER_GUIDE.md",
        "docs/SERVER_BOOTSTRAP.md",
        "docs/BENCHMARK.md",
        "docs/COCONUT-CLEANING.md",
        "rdmo-project-description.txt",
        "docs/infographics/build.py",
        "docs/infographics/deck.html",
        "docs/infographics/README.md",
        "scripts/figshare_upload.py",
        "scripts/zenodo_upload.py",
    ],
    "code": [
        "src/ailsa/cli/database.py",
        "src/ailsa/skills/ailsa/commands/help.md",
        "src/ailsa/skills/ailsa/commands/dereplicate.md",
        "src/ailsa/skills/ailsa/commands/predict.md",
        "src/ailsa/skills/ailsa/agents/ailsa-solution-analyst.md",
    ],
}

GENERATED = {"docs/infographics/deck.html"}
HISTORY_GROUPS = {"docs"}

HASH_COMMAND = (
    "(cd src/ailsa/skills/ailsa && find . -name '*.md' ! -name CHANGELOG.md | LC_ALL=C sort "
    "| xargs shasum -a 256) > tests/skill_files.sha256"
)
DECK_COMMAND = "cd docs/infographics && $HOME/.venvs/ailsa-pinned/bin/python build.py"


def current_credit(licence: str) -> str:
    return CURRENT_CREDIT_TEMPLATE.format(licence=LICENCE_PHRASES[licence])


def normalise(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<(https?://[^>\s]+)>", r"\1", text)
    text = re.sub(r"</?[A-Za-z][^>]*>", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", text)


def check_file(path: Path | str, licence: str, need_history: bool) -> list[str]:
    path = Path(path)
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    flat = normalise(raw)
    if current_credit(licence) not in flat:
        problems.append(f"{path}: current credit missing or different (licence {licence})")
    if need_history and HISTORY_SENTENCE not in flat:
        problems.append(f"{path}: version-history sentence missing or different")
    if OLD_CURRENT in flat.replace(HISTORY_SENTENCE, ""):
        problems.append(f"{path}: still gives COCONUT v5 as the current structure source")
    lowered = raw.lower()
    for pattern in FORBIDDEN_PATTERNS:
        if pattern.lower() in lowered:
            problems.append(f"{path}: cites an old COCONUT publication ({pattern})")
    if REQUIRED_CITATION not in raw:
        problems.append(f"{path}: NAR citation {REQUIRED_CITATION} missing")
    if path.name != "deck.html" and f"licence: {LICENCE_PHRASES[licence]}" not in raw:
        problems.append(f"{path}: licence segment is not on one physical line")
    return problems


def _is_generated(rel: str) -> bool:
    return rel in GENERATED


def set_licence(paths: list[Path | str], licence: str) -> list[str]:
    """Switch the `licence: ...` segment; generated files are skipped. Returns changed paths."""
    new = f"licence: {LICENCE_PHRASES[licence]}"
    changed: list[str] = []
    for p in paths:
        p = Path(p)
        if p.name == "deck.html":
            continue
        text = p.read_text(encoding="utf-8")
        out = text
        for key, phrase in LICENCE_PHRASES.items():
            if key == licence:
                continue
            out = out.replace(f"licence: {phrase}", new)
        if out != text:
            p.write_text(out, encoding="utf-8")
            changed.append(str(p))
    return changed


def _group_paths(root: Path, group: str) -> list[str]:
    if group == "all":
        return FILE_GROUPS["docs"] + FILE_GROUPS["code"]
    if group == "none":
        return []
    return FILE_GROUPS[group]


def _rewrite_active(module: Path, licence: str) -> bool:
    if not module.is_file():
        return False
    text = module.read_text(encoding="utf-8")
    out = re.sub(r'(?m)^ACTIVE_LICENCE = ".*"$', f'ACTIVE_LICENCE = "{licence}"', text)
    if out != text:
        module.write_text(out, encoding="utf-8")
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--group", choices=["docs", "code"], default="docs")
    c.add_argument("--licence", choices=list(LICENCE_PHRASES), default=ACTIVE_LICENCE)
    c.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    s = sub.add_parser("set-licence")
    s.add_argument("licence", choices=list(LICENCE_PHRASES))
    s.add_argument("--group", choices=["docs", "code", "all", "none"], default="all")
    s.add_argument("--also", nargs="*", default=[], type=Path)
    s.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args(argv)

    root: Path = args.root
    if args.cmd == "check":
        problems: list[str] = []
        for rel in FILE_GROUPS[args.group]:
            f = root / rel
            if not f.is_file():
                problems.append(f"{rel}: file missing")
                continue
            problems += check_file(f, args.licence, args.group in HISTORY_GROUPS)
        for line in problems:
            print(line)
        if not problems:
            print(f"OK: {args.group} group carries the credit (licence {args.licence})")
        return 1 if problems else 0

    paths = [root / rel for rel in _group_paths(root, args.group)] + list(args.also)
    changed = set_licence(paths, args.licence)
    for ch in changed:
        print(f"switched: {ch}")
    if args.group != "none":
        if _rewrite_active(root / "scripts" / "coconut_credit.py", args.licence):
            print("ACTIVE_LICENCE rewritten in scripts/coconut_credit.py")
    print("Next steps:")
    print(f"  rebuild the deck:            {DECK_COMMAND}")
    print(f"  regenerate the skill hashes: {HASH_COMMAND}")
    if args.group == "none":
        print(f"  set ACTIVE_LICENCE = \"{args.licence}\" in scripts/coconut_credit.py yourself")
    return 0


if __name__ == "__main__":
    sys.exit(main())
