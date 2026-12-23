# Figures for the README and the project page

`images/` holds the figures used in the repository README and on the project page
(https://steinbeck.github.io/ailsa/, branch `gh-pages`). Each figure comes as `NAME-light.svg`
and `NAME-dark.svg`; the README picks one with `<picture>` and `prefers-color-scheme`, the
project page with its own theme switch. Text is drawn as paths, so the figures look the same
without the fonts installed.

| Figure | Shows | Source |
|---|---|---|
| `caffeine-spectra` | 1H, 13C, HSQC and HMBC of caffeine on one map | `spectra_figure.py` (below) |
| `agent-team` | the coordinator and its specialists | talk figure `team` |
| `agent-loop` | the working loop of chemist, engineer, devil's advocate, LSD and analyst | talk figure `schleife` |
| `example-run` | solutions per LSD run for benchmark dataset CASE108 | talk figure `beispiel_verlauf` |
| `benchmark-by-size` | benchmark outcome by molecule size | talk figure `nach_groesse` |
| `benchmark-funnel` | where the correct structure gets lost in the benchmark | talk figure `trichter_ergebnis` |
| `case-pipeline` | the classic CASE pipeline | talk figure `case_pipeline` |

The talk figures were drawn for the AILSA talk of 16 December 2026 by a separate figure module
(not in this repository) and exported as SVG with text as paths. Their benchmark figures count
against the structures deposited at nmrXiv, as `docs/BENCHMARK.md` does. `recolour.py` puts each
export into the palette of the project page: the talk's red accent becomes the page's blue, and
the dark variant also gets the page's dark ink, grey and rules (the talk draws only a light
palette):

```bash
python docs/site/recolour.py schleife.svg images/agent-loop-light.svg --to light
python docs/site/recolour.py schleife.svg images/agent-loop-dark.svg --to dark
python docs/site/recolour.py nach_groesse.svg images/benchmark-by-size-dark.svg --to dark --keep "#f7f6f3"
python docs/site/recolour.py team.svg images/agent-team-dark.svg --to dark --labels-only
```

The caffeine figure uses the CASE2 development dataset (nmrXiv P42, study S1328), processed
data as deposited:

```bash
python docs/site/spectra_figure.py CASE2 docs/site/images/caffeine-spectra \
    --h1 1 --c13 2 --hsqc 4 --hmbc 5 \
    --smiles "Cn1c(=O)c2c(ncn2C)n(C)c1=O" --name caffeine \
    --h-range 8.45 3.0 --c-range 165 20 --c-solvent 41.5 38.5 --h-solvent 3.36 3.30 \
    --floor 15 --font IBMPlexSans-VF.ttf
```

The HMBC cross peaks either side of H-8 at 143 ppm are the one-bond coupling that leaks through
the HMBC filter, a doublet around the HSQC peak, not a long-range correlation.
