"""Put an exported talk figure into the palette of the project page, light or dark.

The talk's figure module draws in its own light palette with a red accent; its dark switch
leaves boxes and glyphs dark. This maps the exported SVG (text as paths, from matplotlib) onto
the project page's palette: the red accent becomes the page's blue, and for the dark variant ink,
grey, rules and paper change too.

    python docs/site/recolour.py TALK.svg OUT-light.svg --to light
    python docs/site/recolour.py TALK.svg OUT-dark.svg --to dark [--labels-only] [--keep #f7f6f3]

--labels-only recolours only the text groups and the grey lines (for the agent team, whose
portraits sit on light discs); the accent swap still applies everywhere. --keep leaves a colour
as it is (for example the paper white of percentages printed on coloured bars).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

ACCENT = {  # talk red -> page blue
    "light": {"#c41e1e": "#1c5cab", "#e8a3a3": "#a9c1e3"},
    "dark": {"#c41e1e": "#79aef0", "#e8a3a3": "#3d5f8a"},
}
DARK = {  # talk light palette -> page dark palette
    "#1a1a1a": "#e5eaf0",  # ink
    "#6b6b6b": "#9ba8b6",  # muted
    "#dad8d2": "#3a4654",  # rule
    "#f7f6f3": "#151d27",  # paper (fills of open circles)
}


def swap(text: str, table: dict[str, str], keep: set[str]) -> str:
    def repl(m: re.Match[str]) -> str:
        c = m.group(0).lower()
        return c if c in keep else table.get(c, m.group(0))
    return re.sub(r"#[0-9a-fA-F]{6}", repl, text)


def text_groups(svg: str) -> list[tuple[int, int]]:
    """Spans of matplotlib's text groups, <g id="text_N"> ... </g> (possibly nested)."""
    spans, pos = [], 0
    for m in re.finditer(r'<g id="text_\d+">', svg):
        if m.start() < pos:
            continue
        depth = 0
        for t in re.finditer(r"<g\b|</g>", svg[m.start():]):
            depth += 1 if t.group(0) == "<g" else -1
            if depth == 0:
                pos = m.start() + t.end()
                spans.append((m.start(), pos))
                break
    return spans


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--to", choices=("light", "dark"), required=True)
    ap.add_argument("--labels-only", action="store_true")
    ap.add_argument("--keep", nargs="*", default=[])
    a = ap.parse_args()
    svg = Path(a.src).read_text()
    keep = {k.lower() for k in a.keep}
    svg = swap(svg, ACCENT[a.to], keep)
    if a.to == "dark":
        if a.labels_only:
            parts, last = [], 0
            for start, end in text_groups(svg):
                parts += [svg[last:start], swap(svg[start:end], DARK, keep)]
                last = end
            parts.append(svg[last:])
            svg = "".join(parts)
            svg = swap(svg, {"#6b6b6b": DARK["#6b6b6b"]}, keep)  # connector lines
        else:
            svg = swap(svg, DARK, keep)
    Path(a.dst).write_text(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
