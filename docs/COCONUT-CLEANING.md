# How the COCONUT part of the reference database is cleaned

The reference database holds natural products from COCONUT. Before any 13C shift is predicted, the
COCONUT structure set is cleaned in two steps: entries that COCONUT's own issue tracker flags as not
natural products are removed, and structurally damaged entries are removed. Every removal is kept in
a list with its reason. This page states the source, the rules in plain words, the counts, and how to
rebuild the list.

## Source

The structures come from the COCONUT 2.0 December 2026 release, read from its full SQL dump:

- URL: https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql
- size 37,876,916,409 bytes, sha256 `0eca8a2248bbfe56d076ff3d8bfabe0f5d31486682733490b937062b767e0fba`
- 1,101,261 approved entries, 38,869 revoked, 3 draft. Revoked and draft entries are never imported.

The SQL dump is used and not the CSV or SDF export of the same month, because the exports hold only
738,793 entries: they lack the 362,468 parent entries without stereochemistry. The dump holds every
approved entry. All approved entries enter the database as COCONUT holds them, stereoisomers and flat
parents included, minus the removals below. Dereplication keeps counting at constitution level.

## Removed as not natural products

Removal applies to entries flagged in the issues of https://github.com/Steinbeck-Lab/coconut, open and
closed, in the state they had when the list was frozen (snapshot of 2026-12-06, 16:15 UTC: 580 issues,
309 comments; text hashes and attachment checksums are stored with the list). When an issue flags one
entry, every entry with the same constitution (the first block of the InChIKey, i.e. its stereoisomers
and flat parent) is removed with it.

- **Pesticides, biocides and industrial chemicals** ([issue 878](https://github.com/Steinbeck-Lab/coconut/issues/878)):
  every listed entry. **One synthetic flavour modifier**
  ([issue 880](https://github.com/Steinbeck-Lab/coconut/issues/880)): the listed entry.
- **Synthetic drugs** ([issue 428](https://github.com/Steinbeck-Lab/coconut/issues/428), a discussion):
  every id mentioned in the text and comments. Most of them are already revoked in the December dump.
  **Synthetic drugs** ([issue 759](https://github.com/Steinbeck-Lab/coconut/issues/759)): the entries
  listed in the two comments of 2026-12-06. Cases the curators held back are not listed there and are
  not counted.
- **SCHEMBL triage** ([issue 881](https://github.com/Steinbeck-Lab/coconut/issues/881)): the attachments
  of the comment of 2026-12-06. Tier 1 (high-confidence synthetic) and tier 2a (probably synthetic) are
  removed. Tier 2b, the unclear group and the keep group stay. The earlier blanket proposal to revoke
  every SCHEMBL-annotated entry ([issue 345](https://github.com/Steinbeck-Lab/coconut/issues/345)) is
  not applied.
- **Lichen Database collection** ([issue 882](https://github.com/Steinbeck-Lab/coconut/issues/882)):
  entries that are in COCONUT only through this collection, are not Lichen Database metabolites and
  have no natural-origin evidence are removed. The 12 entries with natural-origin evidence from other
  sources are listed as "checked and kept"; 11 stay, one is removed by the structure check (its row
  says so).
- **Closed issues** are inventoried. Entries a closed issue names explicitly are removed if they are
  still approved in the dump (all were already revoked). Closed issues that state only a criterion
  (for example "remove all fluorinated compounds") are checked for whether COCONUT carried them out;
  what still matches is counted below and not removed.

Ids named in an issue but missing from the dump are listed as "not in dump". If lists overlap, the
removal wins and the overlap is counted.

An entry that joins a list only through the constitution rule is not itself on that list (for issue
882, for example, it may also come from other collections). It has its own row in the removal list,
with its own reason and the disposition "removed by constitution, conflicts with list criterion",
and it is counted per list. The build option `--sibling-policy keep-evidenced` keeps such an entry
instead when COCONUT itself links one of its organisms to a citation (disposition "kept: own
natural-origin evidence (sibling of a flagged entry)"); the default, `remove-all`, removes it. The
reference database and the shift dataset use `remove-all` (decision of the maintainer, 2026-12-07;
the policy is recorded in the database as `coconut_removal_sibling_policy`). The counts below hold
for `remove-all`.

## Removed as damaged

Every approved structure is checked with RDKit. An entry is removed, with its reason, when it:

- does not parse or sanitise (`unparseable`),
- has no COCONUT identifier (`no identifier`),
- is not a single molecule: `counter-ion` when every fragment except the largest has at most six heavy
  atoms, `multi-component` otherwise,
- has unpaired electrons (`radical`),
- has a recomputed InChIKey that differs from the stored one, in the constitution block or only in the
  stereo layer.

A damaged entry is removed on its own; its stereoisomers stay unless an issue list flags them.
Entries with more than 120 heavy atoms are not damaged: they stay in the database without predicted
shifts, as the shift predictor does not handle them.

## Counts

Rebuilt from the frozen issue data and the dump with RDKit 2026.03.3.

| list | listed | approved in dump | entries after constitution expansion | of these, siblings that conflict with the list criterion | constitutions |
|---|---:|---:|---:|---:|---:|
| issue 878 | 271 | 271 | 292 | 21 | 258 |
| issue 880 | 1 | 1 | 2 | 1 | 1 |
| issue 428 (revoked in dump: 22) | 24 | 2 | 5 | 3 | 2 |
| issue 759 | 647 | 647 | 806 | 159 | 508 |
| issue 881 tier 1 | 4,512 | 4,512 | 4,926 | 414 | 3,100 |
| issue 881 tier 2a | 7,234 | 7,234 | 7,561 | 327 | 5,579 |
| issue 882 (removed part) | 1,520 | 1,520 | 1,538 | 18 | 1,083 |
| closed issue 354 (revoked in dump: 3) | 3 | 0 | 0 | 0 | 0 |
| **union of all lists** | | | **14,143** | **939** (distinct entries) | **9,734** |
| issue 882, checked and kept | 12 | 12 | 42 (not removed by a list; one of the 12 is removed by the structure check) | | |

No sibling is kept for its own evidence under `remove-all`.

| damaged, entry level | entries |
|---|---:|
| unparseable | 5 |
| no identifier | 2 |
| counter-ion | 3,952 |
| multi-component | 545 |
| radical | 2,758 |
| InChIKey mismatch (constitution) | 28 |
| InChIKey mismatch (stereo layer) | 2 |
| **union** | **7,058** (123 of them are also on an issue list) |

| totals | entries |
|---|---:|
| approved in the dump | 1,101,261 |
| removed: flagged by issues | 14,143 |
| removed: damaged only | 6,935 |
| removed in total | 21,078 |
| **clean entries that go into the database** | **1,080,183** |
| of these, over 120 heavy atoms (stored without shifts) | 4,764 |

Counted and not applied: 1,321 approved entries contain fluorine (1,278 of them remain clean) and 22
contain the fluoranthene core (21 remain), the criteria of two closed issues. Open issues about
single structures (valences, odd bonding) name 57 entries present in the dump, 34 of which the
damage rules already remove; COCONUT curation owns the rest.

## Where the full list is

The full removal list (COCONUT id, InChIKey, issue, tier or reason, source list, disposition) is a
file in the Zenodo shift dataset (version 2.0, in preparation) and a table of the reference database,
`coconut_removed`, so everyone who uses the database can see why an entry is missing. This
repository holds only the script and the count table above.

## Rebuild

`scripts/build_coconut_removal_list.py` has three subcommands. It reads no benchmark data and writes
nothing to GitHub.

```bash
# 1. freeze the issue data (GitHub API, read only)
python scripts/build_coconut_removal_list.py snapshot --out-dir DIR/snapshot

# 2. build the removal list, the clean table and the counts from the dump
python scripts/build_coconut_removal_list.py build --dump coconut-dump-12-2026.sql \
    --snapshot-dir DIR/snapshot --out-dir DIR/removal --sibling-policy remove-all \
    --expect-dump-sha256 0eca8a2248bbfe56d076ff3d8bfabe0f5d31486682733490b937062b767e0fba --workers 8

# 3. write the aligned structure files that feed the shift prediction
python scripts/build_coconut_removal_list.py source --clean DIR/removal/coconut-clean.tsv.gz \
    --out-smi coconut_source.smi --out-sdf coconut_source.sdf --report source-report.json --workers 8
```

Issues change over time. A rebuild with a newer snapshot can give slightly different counts than the
table above; the snapshot hashes in the manifest identify the state used here.

## Credit

COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured.

Database versions 1–5 used the COCONUT v5 structures (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9); versions 1–4 used the predicted 13C shifts published by J.-M. Nuzillard (doi:10.5281/zenodo.6561449).
