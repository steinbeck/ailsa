# AILSA run viewer

Turns a finished AILSA run record into one self-contained web page: a chemist view in plain
words and an expert view with the full evidence (result, team and messages, all spectra with an
adjustable contour floor, atoms, constraints, solver runs, candidates, checks, timeline,
provenance), plus a replay of the run. The page opens from disk, works offline, and needs no
server. It is the first working piece of the new web interface (specification release R1,
finished-run viewer); a live view of running runs is not part of it yet.

## Quick use: newest run, one line

```sh
tools/run-viewer/ailsa-view MYDATA        # newest run whose folder name contains MYDATA
tools/run-viewer/ailsa-view               # newest run of all
```

The script finds the run in the AILSA workspace (`AILSA_WORKSPACE`, else `"workspace"` in
`~/.config/ailsa/config.json`, else `~/ailsa-runs`), takes the dataset path the run recorded,
writes the page to `~/Dropbox/develop/data/ailsa/views/<run-id>/index.html` (override with
`AILSA_VIEWS`) and opens it in the browser. It also works through a symlink, for example
`ln -s "$PWD/tools/run-viewer/ailsa-view" ~/.local/bin/ailsa-view`. A run without a declared
result yet is refused with a clear message. Python: `~/.venvs/ailsa-pinned/bin/python`
(override with `AILSA_PYTHON`); it needs the `ailsa` package (RDKit, nmrglue).

## Build a given run

```sh
~/.venvs/ailsa-pinned/bin/python tools/run-viewer/build_record.py <run_dir> [<dataset_dir>] \
    -o <out>/index.html --data-note "public: <source> (<licence>)" --track-record "…"
```

Output: `<out>/index.html` (self-contained, about 3 MB), `<out>/data.json`, and `<out>/artifact/`
(the same page with the data beside it, for hosting where the page must fetch its data). Takes
a few seconds.

## What comes from where

- **Computed from the record:** the chosen structure and the closest alternative (from the
  declared ranking, or from another ranking of the run when the declared one holds only the
  proposal), drawn in LSD atom numbering; the atom table (MULT lines of the final solver input,
  predicted shifts from the ranking); every HMBC/COSY line with the round it entered and its
  path length in both structures; solver runs and rounds (a repeated run of the same input
  counts once, a run stopped at the time limit shows as such); phases; checks and gates; team
  messages and working times; provenance, including whether earlier runs on the same data were
  in the workspace when the run started.
- **From the dataset:** all spectra, downsampled. Processed Bruker data are used as recorded;
  experiments with only raw data are processed with `ailsa.case.rawproc`, the code AILSA uses
  itself. APT is drawn signed like DEPT-135; NOESY and ROESY as homonuclear 2D.
- **Quoted from the agents:** confidence, caveats, open questions and next steps of the
  declaration; the expert line of each message is the start of the real message text, with
  local paths removed.
- **Written by the builder from those facts:** the short plain-language lines.

## Files

| File | Role |
|---|---|
| `build_record.py` | reads the record and the dataset, writes the data and assembles the page |
| `ailsa-view` | one-line wrapper: newest run, build, open |
| `DATA-CONTRACT.md` | every field the page reads |
| `template.html`, `styles.css`, `app.js`, `live.js` | the page (plain HTML, CSS and JavaScript, no dependencies) |
| `fonts/` | Libre Franklin and JetBrains Mono, latin subsets, SIL Open Font License 1.1 (`OFL-*.txt`) |

Design: colours and roles are recorded in `DESIGN.md` at the repository root (cobalt as the one
committed colour since 2026-12-16).

## Privacy

The page embeds the run's spectra, structures and the start of every agent message. Treat a
built page like the run record itself: share it only when the data may be shared. Never commit
built pages or `data.json` files to this repository.
