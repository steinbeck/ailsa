"""Draw a dataset's HSQC and HMBC on one map, with its 1H and 13C spectra along the axes.

For the README and the project page (docs/site/images/). Reads Bruker processed data (pdata/1)
as deposited; nothing is re-phased or re-referenced. Writes OUT-light.svg and OUT-dark.svg with
text as paths (so GitHub shows them without the fonts); --png adds PNG previews.

    python docs/site/spectra_figure.py DATASET OUT --h1 1 --c13 2 --hsqc 4 --hmbc 5 \
        --smiles "Cn1c(=O)c2c(ncn2C)n(C)c1=O" --name caffeine --h-range 8.2 3.0 \
        --c-range 165 20 --font /path/to/IBMPlexSans-VF.ttf

The caffeine figure uses the CASE2 development dataset (nmrXiv P42, study S1328).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import nmrglue as ng  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402

# Palette of the project page and the benchmark explorer.
THEMES = {
    "light": {"ink": "#17212d", "muted": "#586474", "line": "#d8dde4", "hsqc": "#1c5cab",
              "hmbc": "#eb6834", "n": "#1c5cab", "o": "#c0392b", "bg": "white"},
    "dark": {"ink": "#e5eaf0", "muted": "#9ba8b6", "line": "#2a3542", "hsqc": "#79aef0",
             "hmbc": "#f08a5d", "n": "#79aef0", "o": "#f07a6a", "bg": "#0e141b"},
}


def read(dataset: Path, expno: int) -> tuple[np.ndarray, list[np.ndarray]]:
    dic, data = ng.bruker.read_pdata(str(dataset / str(expno) / "pdata" / "1"), scale_data=True)
    udic = ng.bruker.guess_udic(dic, data)
    axes = [ng.fileiobase.uc_from_udic(udic, dim=k).ppm_scale() for k in range(data.ndim)]
    return data, axes


def window(
    data: np.ndarray, ppm: np.ndarray, hi: float, lo: float
) -> tuple[np.ndarray, np.ndarray]:
    keep = (ppm <= hi) & (ppm >= lo)
    return data[keep], ppm[keep]


def pooled(data: np.ndarray, ppm: np.ndarray, bins: int = 2500) -> tuple[np.ndarray, np.ndarray]:
    """Keep the largest absolute value per bin, so peaks survive the smaller file."""
    if data.size <= bins:
        return data, ppm
    edges = np.linspace(0, data.size, bins + 1).astype(int)
    pairs = zip(edges[:-1], edges[1:], strict=True)
    idx = [a + int(np.argmax(np.abs(data[a:b]))) for a, b in pairs if b > a]
    return data[idx], ppm[idx]


def scaled(data: np.ndarray, ppm: np.ndarray, exclude: list[float] | None) -> np.ndarray:
    """Scale a 1D trace to its largest peak outside the excluded ppm range (the solvent),
    and cap what lies above (the solvent signal) at a little over full height."""
    keep = np.ones_like(ppm, dtype=bool)
    if exclude:
        hi, lo = max(exclude), min(exclude)
        keep = (ppm > hi) | (ppm < lo)
    return np.clip(data / data[keep].max(), None, 1.06)


def noise(data: np.ndarray) -> float:
    """Robust noise level: median absolute deviation of the whole spectrum."""
    flat = data.ravel()
    return float(1.4826 * np.median(np.abs(flat - np.median(flat))))


def contour_levels(data: np.ndarray, floor: float, n: int = 9) -> np.ndarray:
    top = float(data.max())
    base = max(floor * noise(data), top * 0.02)
    return base * (top / base) ** (np.arange(n) / (n - 1))


def draw_molecule(ax, smiles: str, colours: dict[str, str]) -> None:
    """A plain 2D drawing: bonds as lines, N and O as coloured letters."""
    from rdkit import Chem
    from rdkit.Chem import AllChem

    mol = Chem.MolFromSmiles(smiles)
    Chem.Kekulize(mol, clearAromaticFlags=True)
    AllChem.Compute2DCoords(mol)
    pos = mol.GetConformer().GetPositions()[:, :2]
    labelled = {a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() != "C"}
    centre = pos.mean(axis=0)
    for b in mol.GetBonds():
        i, j = b.GetBeginAtomIdx(), b.GetEndAtomIdx()
        p, q = pos[i].copy(), pos[j].copy()
        d = q - p
        length = float(np.hypot(*d))
        u = d / length
        # leave room for atom letters
        if i in labelled:
            p = p + u * 0.28
        if j in labelled:
            q = q - u * 0.28
        lines = [(p, q)]
        if b.GetBondTypeAsDouble() == 2:
            nrm = np.array([-u[1], u[0]])
            mid = (pos[i] + pos[j]) / 2
            side = 1.0 if np.dot(centre - mid, nrm) > 0 else -1.0
            if b.IsInRing():
                off = nrm * side * 0.16
                lines.append((p + off + u * 0.12, q + off - u * 0.12))
            else:
                off = nrm * 0.08
                lines = [(p + off, q + off), (p - off, q - off)]
        for a, c in lines:
            ax.plot([a[0], c[0]], [a[1], c[1]], color=colours["ink"], lw=1.4,
                    solid_capstyle="round")
    for a in mol.GetAtoms():
        sym = a.GetSymbol()
        if sym == "C":
            continue
        colour = colours["n"] if sym == "N" else colours["o"] if sym == "O" else colours["ink"]
        ax.text(*pos[a.GetIdx()], sym, ha="center", va="center", fontsize=12, color=colour)
    ax.set_aspect("equal")
    ax.axis("off")
    pad = 0.6
    ax.set_xlim(pos[:, 0].min() - pad, pos[:, 0].max() + pad)
    ax.set_ylim(pos[:, 1].min() - pad, pos[:, 1].max() + pad)


def figure(args: argparse.Namespace, theme: str) -> plt.Figure:
    c = THEMES[theme]
    ds = Path(args.dataset)
    h_hi, h_lo = args.h_range
    c_hi, c_lo = args.c_range

    h1, (h1_ppm,) = read(ds, args.h1)
    c13, (c13_ppm,) = read(ds, args.c13)
    h1, h1_ppm = pooled(*window(h1, h1_ppm, h_hi, h_lo))
    c13, c13_ppm = pooled(*window(c13, c13_ppm, c_hi, c_lo))

    fig = plt.figure(figsize=(7.2, 6.4))
    grid = fig.add_gridspec(2, 2, width_ratios=[1, 4.2], height_ratios=[1, 4.2],
                            wspace=0.03, hspace=0.03)
    ax_mol = fig.add_subplot(grid[0, 0])
    ax_h = fig.add_subplot(grid[0, 1])
    ax_c = fig.add_subplot(grid[1, 0])
    ax_2d = fig.add_subplot(grid[1, 1], sharex=ax_h, sharey=ax_c)
    fig.patch.set_alpha(0)
    for ax in (ax_mol, ax_h, ax_c, ax_2d):
        ax.set_facecolor("none")

    for kind, expno, colour in (("HSQC", args.hsqc, c["hsqc"]), ("HMBC", args.hmbc, c["hmbc"])):
        data, (f1, f2) = read(ds, expno)
        rows = (f1 <= c_hi) & (f1 >= c_lo)
        cols = (f2 <= h_hi) & (f2 >= h_lo)
        sub = data[np.ix_(rows, cols)]
        ax_2d.contour(f2[cols], f1[rows], sub, levels=contour_levels(sub, args.floor),
                      colors=colour, linewidths=0.7)
        reach = "one bond" if kind == "HSQC" else "two or three bonds"
        ax_2d.plot([], [], color=colour, lw=2, label=f"{kind}  ({reach})")

    ax_h.plot(h1_ppm, scaled(h1, h1_ppm, args.h_solvent), color=c["ink"], lw=0.8)
    ax_c.plot(-scaled(c13, c13_ppm, args.c_solvent), c13_ppm, color=c["ink"], lw=0.8)

    ax_2d.set_xlim(h_hi, h_lo)
    ax_2d.set_ylim(c_lo, c_hi)
    ax_2d.invert_yaxis()
    ax_2d.set_xlabel("¹H (ppm)", color=c["muted"], fontsize=10)
    ax_2d.yaxis.set_label_position("right")
    ax_2d.yaxis.tick_right()
    ax_2d.set_ylabel("¹³C (ppm)", color=c["muted"], fontsize=10, rotation=270, labelpad=14)
    for spine in ax_2d.spines.values():
        spine.set_color(c["line"])
    ax_2d.tick_params(colors=c["muted"], labelsize=9)
    ax_2d.grid(color=c["line"], lw=0.5, alpha=0.7)
    leg = ax_2d.legend(loc="center", frameon=False, fontsize=9.5)
    for text in leg.get_texts():
        text.set_color(c["ink"])

    for ax in (ax_h, ax_c):
        ax.axis("off")
    ax_h.set_ylim(-0.03, 1.08)
    ax_c.set_xlim(-1.08, 0.03)
    ax_h.text(0.0, 1.0, "¹H", transform=ax_h.transAxes, ha="left", va="top", fontsize=10,
              color=c["muted"])
    ax_c.text(0.0, 0.0, "¹³C", transform=ax_c.transAxes, ha="left", va="bottom", fontsize=10,
              color=c["muted"])

    if args.smiles:
        draw_molecule(ax_mol, args.smiles, c)
        if args.name:
            ax_mol.text(0.5, -0.02, args.name, transform=ax_mol.transAxes, ha="center", va="top",
                        fontsize=10, color=c["muted"])
    else:
        ax_mol.axis("off")
    return fig


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dataset")
    ap.add_argument("out", help="output prefix, e.g. docs/site/images/caffeine-spectra")
    ap.add_argument("--h1", type=int, required=True)
    ap.add_argument("--c13", type=int, required=True)
    ap.add_argument("--hsqc", type=int, required=True)
    ap.add_argument("--hmbc", type=int, required=True)
    ap.add_argument("--h-range", type=float, nargs=2, default=(10.0, 0.0), metavar=("HI", "LO"))
    ap.add_argument("--c-range", type=float, nargs=2, default=(200.0, 0.0), metavar=("HI", "LO"))
    ap.add_argument("--h-solvent", type=float, nargs=2, metavar=("HI", "LO"),
                    help="1H range left out when scaling the trace (solvent, water)")
    ap.add_argument("--c-solvent", type=float, nargs=2, metavar=("HI", "LO"),
                    help="13C range left out when scaling the trace (solvent)")
    ap.add_argument("--floor", type=float, default=12.0,
                    help="lowest contour in multiples of the noise level")
    ap.add_argument("--smiles")
    ap.add_argument("--name")
    ap.add_argument("--font", help="TTF file for the labels (drawn as paths)")
    ap.add_argument("--png", action="store_true", help="also write PNG previews")
    args = ap.parse_args()

    if args.font:
        font_manager.fontManager.addfont(args.font)
        family = font_manager.FontProperties(fname=args.font).get_name()
        matplotlib.rcParams["font.family"] = family
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        fig = figure(args, theme)
        # fixed hash salt and no date, so an unchanged figure gives an unchanged file
        with matplotlib.rc_context({"svg.fonttype": "path", "svg.hashsalt": "ailsa"}):
            fig.savefig(f"{out}-{theme}.svg", transparent=True, bbox_inches="tight",
                        pad_inches=0.05, metadata={"Date": None})
        if args.png:
            fig.savefig(f"{out}-{theme}.png", dpi=110, facecolor=THEMES[theme]["bg"],
                        bbox_inches="tight", pad_inches=0.1)
        plt.close(fig)
    print(f"wrote {out}-light.svg and {out}-dark.svg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
