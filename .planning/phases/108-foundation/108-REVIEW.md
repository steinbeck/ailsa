---
phase: 108-foundation
reviewed: 2026-11-30T09:12:19Z
depth: standard
files_reviewed: 27
files_reviewed_list:
  - src/ailsa/cli/check.py
  - src/ailsa/readiness.py
  - src/ailsa/cli/database.py
  - src/ailsa/cli/fragment.py
  - src/ailsa/fragments/searcher.py
  - src/ailsa/fragments/models.py
  - src/ailsa/database/finder.py
  - src/ailsa/detection/detector.py
  - src/ailsa/cli/lsd.py
  - src/ailsa/lsd/validate.py
  - src/ailsa/cli/sanitise.py
  - src/ailsa/sanitise/__init__.py
  - src/ailsa/sanitise/scan.py
  - src/ailsa/sanitise/redact.py
  - src/ailsa/sanitise/tokens.py
  - src/ailsa/cli/pick.py
  - src/ailsa/processing/peak_picker_2d.py
  - src/ailsa/cli/main.py
  - src/ailsa/record/toolrec.py
  - scripts/uat_watchdog.py
  - src/ailsa/skills/ailsa/commands/case.md
  - src/ailsa/skills/ailsa/commands/status.md
  - src/ailsa/skills/ailsa/commands/sanitise.md
  - src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md
  - src/ailsa/skills/ailsa/references/lsd-search.md
  - src/ailsa/skills/ailsa/references/validation-checks.md
  - src/ailsa/skills/ailsa-lite/references/lsd-input.md
findings:
  critical: 4
  warning: 13
  info: 9
  total: 26
status: issues_found
---

# Phase 108: Code Review Report

**Reviewed:** 2026-11-30T09:12:19Z
**Depth:** standard (diff `30e930d..HEAD`, with called helpers read where a finding depends on them)
**Files Reviewed:** 27
**Status:** issues_found

## Summary

The phase adds the readiness check (`ailsa check`), the fragment size guard, `lsd validate`, the
sanitise copy-and-check, md5-verified download, `generate-bond-pairs`, the HHB "no data" path and
the empty-2D-spectrum guard, and rewires the skill text to them. The 2D picker guard, the HHB
no-data path, the toolrec exclusions and the `LUCY_FRAGMENTS_DATABASE` no-fall-through logic are
sound. The skill invocations of `fragment search`, `lsd validate`, `sanitise run/check` and
`ailsa check` match the real CLI (subcommands, required `--formula`, exit codes), with one
option omission (WR-09).

The serious problems sit in the three "proof" mechanisms the phase exists to deliver:

- the sanitise check reports exit 0 for a name inside a Flate-compressed PDF stream (reproduced),
  and the redactor corrupts numeric acquisition parameters when a CAS number is listed
  (reproduced);
- `lsd validate`'s G-PROP-EVIDENCE listing can never detect a valid LSD heteroatom PROP and reports
  "no hard heteroatom constraint" (reproduced); the DA is now told that an empty listing passes
  the gate;
- the fragment guard is only as strong as the caller-supplied `--formula`, which is neither
  validated nor cross-checked against the run's recorded formula.

Several checks also embed chemistry judgements (carbonyl by shift range, mandatory exclusion of 3-
and 4-membered rings) at CRITICAL severity, contrary to the owner rule that tools report
mechanically and agents judge.

No structural (fallow) findings were supplied for this review.

## Narrative Findings (AI reviewer)

All reproductions below were run as short in-process calls against the working tree (no source
file modified); throwaway inputs lived in the session scratchpad.

## Critical Issues

### CR-01: Sanitise check passes names hidden in compressed content it does not decode

**File:** `src/ailsa/sanitise/scan.py:252-263` (also the promise in `:3-6` and the fall-through at `:165-167`)
**Issue:** `_archive_type` recognises only zip, gzip, bzip2, xz and ustar by leading magic.
Every other file is scanned as raw bytes and, if the name is not visible in them, counts as clean.
PDF `FlateDecode` streams, PNG `zTXt`/`iTXt` chunks, 7z, rar, zstd, Unix `compress` (`.Z`) and
compressed proprietary documents (e.g. `.mnova`) can all carry the compound name while
`ailsa sanitise check` exits 0. Reproduced: a dataset whose `1/pdata/1/plot.pdf` holds one Flate
stream with `BT (<name> in CDCl3) Tj ET` gives `exit 0, findings 0, errors 0`. The skill makes
this worse: `commands/sanitise.md:71` tells the agent explicitly not to read images and PDFs, and
`:129` says only the check's exit code counts. The module docstring's guarantee "Anything that
cannot be read is an error, never a clean result" does not hold: content the scanner cannot see
through is reported as clean. TopSpin plot PDFs carry the title line, which very often names the
compound.
**Fix:** Never let opaque compressed content count as clean. Detect it and either decode it or
raise a ScanError so the run exits 2 and the agent must decide with the user:
```python
_OPAQUE = (
    (b"%PDF-", "pdf"), (b"\x89PNG\r\n\x1a\n", "png"), (b"7z\xbc\xaf\x27\x1c", "7z"),
    (b"Rar!\x1a\x07", "rar"), (b"\x28\xb5\x2f\xfd", "zstd"), (b"\x1f\x9d", "compress"),
)

def _opaque_type(head: bytes) -> str | None:
    return next((t for magic, t in _OPAQUE if head.startswith(magic)), None)

# in scan_source, after the raw scan:
opaque = _opaque_type(head)
if opaque == "pdf":
    self._scan_pdf_streams(opener, label)      # zlib.decompressobj() on every stream..endstream
elif opaque == "png":
    self._scan_png_text_chunks(opener, label)  # zTXt / iTXt via zlib
elif opaque is not None:
    self.error(label, f"{opaque} content not inspected")
```
Add a regression test with a Flate-compressed PDF title and a PNG `zTXt` chunk.

### CR-02: Numeric tokens match inside numbers; redaction corrupts acquisition parameters

**File:** `src/ailsa/sanitise/tokens.py:74-83` (consumed by `src/ailsa/sanitise/redact.py:74-85`)
**Issue:** Separators between the parts of a token are optional (`[ _\-]?`) and patterns have no
boundaries. `sanitise.md:85` instructs the agent to list CAS numbers and database ids. For a CAS
token `12-34-5` the pattern becomes `12[ _\-]?34[ _\-]?5`, which matches the digit run `12345`
inside any number. Reproduced with a real 5-digit CAS token:
`redact('##$SFO1= 400.13<digits>100')` returns `##$SFO1= 400.13[REDACTED]100`. acqus/procs files
hold hundreds of long floats (SFO1, BF1, O1, SW, OFFSET, the P/D/PL arrays), so a 5-6 digit CAS
number lands somewhere in a multi-experiment dataset with real probability. `sanitise run` then
writes a corrupted parameter into the sanitised copy (`BrukerReader` does `float(frequency)` on
SFO1; arrays end up holding strings), and `check` exits 0 because the token is gone. The skill's
promise "spectroscopic data untouched" (`sanitise.md:12`) is broken silently. In binary files
(fid/ser/1r) the same pattern also produces spurious findings.
**Fix:** Keep digit groups apart and anchor digit edges:
```python
def _text_pattern(text: str) -> str:
    parts = _parts(text)
    out = re.escape(parts[0])
    for prev, cur in zip(parts, parts[1:]):
        sep = "[ _\\-]" if prev[-1].isdigit() and cur[0].isdigit() else "[ _\\-]?"
        out += sep + re.escape(cur)
    lead = r"(?<![0-9])" if text.strip()[0].isdigit() else ""
    trail = r"(?![0-9])" if text.strip()[-1].isdigit() else ""
    return lead + out + trail
```
Apply the same rule in `_bytes_pattern` (for utf-16, the lookarounds must test the two-byte
digit forms). Add a test that redacting with a CAS-shaped token leaves every numeric line of the
bundled test datasets' acqus/procs files unchanged.

### CR-03: `prop-evidence` can never detect a hard heteroatom PROP and reports a pass

**File:** `src/ailsa/lsd/validate.py:722-724`
**Issue:** The regex `PROP\s+\d+\s+(O|N)\b` expects an element symbol as the third field. LSD's
syntax is `PROP list1 count list2` (`references/lsd-reference.md:157-159`): a hard oxygen
constraint is written `ELEM L2 O` plus `PROP 12 1 L2`. No valid PROP line can match the regex.
Reproduced: a file with `ELEM L1 O` / `PROP 4 1 L1` gives
`prop-evidence pass "no hard heteroatom constraint"`. `references/inventory-validation.md:172-175`
now says "If it lists none, the gate passes", and the DA's step 4e
(`agents/ailsa-devils-advocate.md`) only reads "the constraints the `prop-evidence` check lists".
The PROP half of the CRITICAL G-PROP-EVIDENCE gate is therefore off, and the tool states the
opposite. The pattern was carried over from the old `grep -E "^PROP [0-9]+ (O|N)"`, but this
command now issues it as a tool verdict.
**Fix:** Resolve list names before classifying:
```python
elem_lists = {}   # from "ELEM Ln X" lines: name -> element
atom_lists = {}   # from "LIST Ln a b c" lines: name -> set(atom numbers)
# (store ELEM/LIST tokens in parse_lsd; f.soft already holds the normalised text)

def _hetero_target(name: str) -> bool | None:
    if name in elem_lists:
        return elem_lists[name] in ("O", "N")
    if name in atom_lists:
        return all(elements.get(a) and elements[a].element in ("O", "N") for a in atom_lists[name])
    return None  # undefined list name

for ln, t in f.prop:
    toks = t.split()
    if len(toks) < 4:
        unresolved.append((ln, t)); continue
    target = _hetero_target(toks[3])
    if target is None:
        unresolved.append((ln, t))
    elif target:
        hard.append((ln, t))
```
Report any unresolvable PROP as `fail` (not `pass`), and add a test with the `ELEM`/`PROP` form.

### CR-04: The fragment guard trusts whatever `--formula` the caller passes

**File:** `src/ailsa/cli/fragment.py:232-241` (with `src/ailsa/case/model.py:211-224`, `parse_formula`)
**Issue:** The guard's only input is `--formula`, and it is not validated as a molecular formula:
`parse_formula` accepts any `[A-Z][a-z]?` token, so `D`, `Q` or `Xx` count as heavy atoms
(`C10H14O2Xx40` raises the bound to 52). Any formula with more heavy atoms than the true molecule
lets whole-molecule fragments through. That can happen through a typo, or when an agent tries an
alternative formula after LSD returns 0 solutions. The run record already holds the run's
formula (`src/ailsa/record/runinit.py:387-418`), but the command does not consult it. D-02
requires that a fragment can *never* amount to the whole molecule. With a caller-controlled
bound, the code does not guarantee that, and the brief classes any path around the guard as
critical. Also, `dropped_too_large` in the agent-facing JSON tells the caller that a
too-large match exists, so together with a variable formula it works as an oracle.
**Fix:**
```python
counts = parse_formula(formula)
unknown = sorted(set(counts) - PERIODIC_TABLE_SYMBOLS - {"H"})
if unknown or "D" in counts or "T" in counts:
    raise click.BadParameter(f"unknown element symbol(s): {unknown}", param_hint="--formula")
molecule_heavy = sum(n for el, n in counts.items() if el != "H")

run = current_run_for_tool()              # ailsa.record.resolve
recorded = run.formula if run else None   # whatever accessor the record exposes
if recorded:
    rec_heavy = sum(n for el, n in parse_formula(recorded).items() if el != "H")
    if molecule_heavy > rec_heavy:
        raise click.ClickException(
            "--formula has more heavy atoms than the run's recorded formula; refusing"
        )
    molecule_heavy = min(molecule_heavy, rec_heavy)
```
Report `dropped_too_large` only in the run record, or only as a boolean.

## Warnings

### WR-01: A strict "below n" bound still admits the whole molecule minus one atom

**File:** `src/ailsa/fragments/searcher.py:184`
**Issue:** `heavy >= max_heavy_atoms` drops only fragments of size n. A fragment of n-1 heavy atoms
(the full skeleton without one methyl or OH) is returned. For a monoterpene alcohol with 11 heavy
atoms, a 10-atom fragment is the complete carbon skeleton: in effect the database lookup D-02 set
out to exclude. `heavy_atom_fraction` makes the size visible but limits nothing.
**Fix:** Owner decision on the margin. Mechanically: a constant margin
(`heavy > max_heavy_atoms - MARGIN`, e.g. 3) or a fraction cap (`heavy / n > MAX_FRACTION`, e.g.
0.7) applied in `search()` and in the CLI's second guard, with the active limit echoed in the JSON.

### WR-02: Ranking and `--min-atoms` still use the unreliable stored `atom_count`

**File:** `src/ailsa/fragments/searcher.py:173,201`; `src/ailsa/cli/fragment.py:176-182,340-345`
**Issue:** `searcher.py:32-33` documents that `atom_count` holds the SMILES length for
unsanitisable fragments, yet the sort key is `-m.atom_count`, and `--min-atoms` (help text:
"Minimum fragment heavy atom count") filters on `record.atom_count`. Every skill call uses
`--top 1`, so the winner is the entry with the largest stored value; for unsanitisable entries
that is simply the longest SMILES, which `fragment to-lsd` may then fail to convert. The text
output prints `heavy_atoms` in the "Atoms" column next to ranks computed from a different number.
**Fix:** Compute `heavy` before the `min_atom_count` filter, filter on it, and sort by
`(-m.heavy_atoms, m.avg_deviation)`.

### WR-03: The carbonyl exemption in `prop-evidence` is a chemistry judgement inside the tool

**File:** `src/ailsa/lsd/validate.py:734-742`
**Issue:** A BOND from any carbon with 0 H and a comment shift of 160-220 ppm to a heteroatom is
classed as "carbonyl" and left out of the gate listing. The reference's exception requires
converging evidence (Cq, the shift, C=O context and O in the formula). The shift alone is an
interpretation, and a wrong one for oxygenated aromatic carbons at 155-165 ppm (phenolic,
coumarin and flavone C-O) and for imine, amidine and guanidine carbons. Because the DA is told
that an empty listing passes the gate, these BONDs skip it entirely. This conflicts with the
owner rule (tools report mechanically, agents judge).
**Fix:** List every BOND to a heteroatom and attach the mechanical facts, e.g.
`{"line": 12, "text": "BOND 1 3", "carbon_h": 0, "shift": 161.2, "in_160_220": true}`. Leave the
carbonyl exemption to the DA, which can check the C=O context.

### WR-04: Exclusion of 3- and 4-membered rings is enforced as a CRITICAL blocker

**File:** `src/ailsa/lsd/validate.py:255-283`; `src/ailsa/skills/ailsa/references/validation-checks.md:42-47,181-184`
**Issue:** A file without `DEFF F1`/`DEFF F2` gets `ring-exclusion` CRITICAL (exit 1). A file
with no filters at all also gets `filter-expression` CRITICAL ("the defined filters are
inactive", line 277, though nothing is defined). The DA turns every failed CRITICAL into
`[VALIDATION-BLOCKED]`. Excluding small rings is a chemistry policy: pinane, carane, thujane and
caryophyllane skeletons contain 3- or 4-membered rings, so a correct LSD file for those classes
can never pass validation. The reference still lists "Badlist completeness (`WARNING`)" and maps
it to the same CRITICAL id, which contradicts itself.
**Fix:** Keep the real syntax errors CRITICAL (`DEFF NOT` = error 150, more than one FEXP = error
402). Report absent ring filters as a WARNING, "ring exclusion not active", and leave the
decision to the DA. Require an FEXP only when at least one DEFF exists. Align
`validation-checks.md`.

### WR-05: With overlapping names, part of a listed name survives redaction and is printed by the mask

**File:** `src/ailsa/sanitise/tokens.py:129-141`
**Issue:** `_spans` drops any match that starts inside the previous one instead of merging them.
Tokens `abcdef` and `defghij` on the text `abcdefghij` give `[token 1]ghij` from `mask` and
`[REDACTED]ghij` from `redact` (reproduced with two overlapping name tokens). After redaction
neither token matches, so `check` exits 0 while part of a listed name stays in the copy. The
run/check output also prints that remainder, against "never print a found name". This is
realistic when a truncated directory form and the full name are both listed.
**Fix:**
```python
merged: list[tuple[int, int, int]] = []
for s, e, n in found:
    if merged and s < merged[-1][1]:
        ps, pe, pn = merged[-1]
        merged[-1] = (ps, max(pe, e), pn)
        continue
    merged.append((s, e, n))
```

### WR-06: Separator tolerance misses common variants of multi-word names

**File:** `src/ailsa/sanitise/tokens.py:13-14,74-83`
**Issue:** At most one space, `_` or `-` is allowed between parts. Verified: for the token
`ethyl acetate`, the forms `ethyl  acetate`, `ethyl\tacetate`, `ethyl.acetate` and
`ethyl\r\nacetate` (bytes) all go undetected. Double spaces and CRLF line breaks are common in
hand-typed title files written on Windows, and the final check is the proof the skill relies on.
**Fix:** Allow a short run of separators: text `(?:[\s_.,\-]{1,4})?`, and the same per encoding in
`_bytes_pattern` (the two-byte forms for UTF-16). Raise `max_pattern_bytes` to match.

### WR-07: The root's ancestors are not checked, and a symlinked root loses its own name

**File:** `src/ailsa/sanitise/scan.py:279-286`
**Issue:** Only `top.name` after `resolve()` is examined. A sanitised copy placed under a
directory that names the compound (`…/<name>/blind/`) passes, and the blind session is then
started with that full path (`sanitise.md:146`). If the root argument is a symlink, its own name
is never checked.
**Fix:** Also run `text_findings` on `Path(root).name` before resolving and on every component of
`Path(root).absolute().parts`, reported as kind `ancestor-path` (masked as usual).

### WR-08: Only four structure-file suffixes are left out of the copy

**File:** `src/ailsa/sanitise/redact.py:20`
**Issue:** `.sd`, `.mol2`, `.cdxml`, `.mrv`, `.smi`, `.inchi`, `.xyz`, `.pdb`, `.rxn`, `.cif` and
`.mnova` are copied unchanged. A structure in the copy is the answer itself, and the name check
cannot see it.
**Fix:** Extend `STRUCTURE_SUFFIXES`. Also have `check` report files with structure suffixes or
molfile signatures (`V2000`, `V3000`, `$$$$`, `@<TRIPOS>MOLECULE`) as findings of kind
`structure-file`, so they fail loudly.

### WR-09: The documented `check` does not pass on `run`'s `--min-prefix`

**File:** `src/ailsa/skills/ailsa/commands/sanitise.md:111,124`
**Issue:** Suppose `run` used `--min-prefix N` and flagged a truncated form in a binary file. The
documented re-check `ailsa sanitise check <new_folder> --names-file <names_file> --format json`
leaves out `--min-prefix`, so it can exit 0 with the truncated form still present. The skill then
declares the dataset sanitised.
**Fix:** In `resolve_findings`, pass the same `--min-prefix N` to `check` whenever `run` used it
(or have `run` report the effective options in its JSON and tell the agent to repeat them).

### WR-10: Download skips verification silently on the fallback, picks an arbitrary archive, and extracts over the existing DB

**File:** `src/ailsa/cli/database.py:45-88,322,348-373`
**Issue:** (a) Any API failure returns `(DATABASE_URL, None, None)`: HTTP != 200, a proxy (Draco
and Ara go through one), a rate limit or bad JSON. The archive is then extracted unverified, with
only a stderr note. (b) If no file is named `ailsa-derep.db.zip`, `files[0]` is taken. After a
new-version upload under another file name, or with several zips in the item, the md5 check then
validates whichever archive happens to come first. (c) `open(output, "wb")` truncates the
existing DB before the member is read, so a CRC error mid-copy under `--force` destroys a working
DB. (The fixed URL and size constants were excluded from this review, as instructed.)
**Fix:** Exit 1 when no checksum can be obtained, unless an explicit `--no-verify` is given.
Require exactly one archive by name (or exactly one `.zip`), and otherwise fail and list the
names. Extract to `output.with_suffix(".db.part")` and `os.replace()` only after success.

### WR-11: `generate-bond-pairs --replace` empties the table before the rebuild

**File:** `src/ailsa/cli/database.py:676-687`
**Issue:** `DELETE FROM bond_pair_stats` is committed before `populate_database` starts. If the
build fails (RDKit error, kill, full disk), the shared DB on the compute host is left with an
empty table, and HHB detection returns no data for every run until it is rebuilt.
`insert_bond_pair_stats_batch` also commits per batch, so a failure part-way leaves a partial
table.
**Fix:** Build into `bond_pair_stats_new`. Then, in one transaction, drop the old table and run
`ALTER TABLE bond_pair_stats_new RENAME TO bond_pair_stats`, recreating the index. Alternatively,
add a no-commit mode to the batch insert and commit once after `rows > 0`.

### WR-12: The LSD probe passes when the binary cannot run; outlsd is never executed

**File:** `src/ailsa/readiness.py:113-124` (via `src/ailsa/record/env.py:58-66`)
**Issue:** `probe_binary` swallows the OSError from running LSD and returns `version: None`;
`_probe_lsd` still reports ok with "version unknown". A wrong-architecture binary, or one missing
a dylib, passes the readiness check. outlsd is only tested for existence. This violates "no probe
may silently pass".
**Fix:** In `_probe_lsd`, fail when `info["version"]` is None ("LSD found but did not run or
printed no banner"). For outlsd, run it once with empty stdin and a timeout, and fail on OSError
or a non-zero signal exit.

### WR-13: Missing RDKit yields exit 2 instead of 1

**File:** `src/ailsa/readiness.py:135-146`
**Issue:** `from ailsa.prediction.hose import HOSEGEN_AVAILABLE` imports the `ailsa.prediction`
package (predictor, db_lookup, …), and `hose.py` imports `rdkit.Chem` at module level. Without
RDKit the hosegen probe raises `ModuleNotFoundError`, which sets `probe_failed` and gives exit 2
("the check itself failed") with no fix line. The spec says a missing capability is exit 1.
**Fix:**
```python
try:
    from ailsa.prediction.hose import HOSEGEN_AVAILABLE
except ImportError as exc:
    return _fail("hosegen", True, f"HOSE module not importable: {exc}",
                 "install rdkit and hosegen, see docs/INSTALLATION.md")
```

## Info

### IN-01: The `filter-expression` substring test accepts `NOT F10` for `NOT F1`

**File:** `src/ailsa/lsd/validate.py:292`
**Issue:** `"NOT F1" in upper` is satisfied by `NOT F10` or `NOT F12` (verified:
`FEXP "NOT F10 AND NOT F2"` passes as "naming every defined filter"). A parenthesised, equivalent
`NOT (F1 OR F2)` is reported CRITICAL.
**Fix:** Use `re.search(rf"\bNOT\s+{fixed}\b", upper)` and either accept the De Morgan form or
downgrade "not recognised" to WARNING.

### IN-02: Skill text on exit 2 and on a missing CLI

**File:** `src/ailsa/skills/ailsa/commands/status.md:38`; `src/ailsa/cli/check.py:42-45`; `src/ailsa/skills/ailsa/commands/case.md:116-120`
**Issue:** status.md prints `<stderr>` for exit 2, but after a probe failure the detail is in the
JSON `detail` on stdout and stderr is empty. Text mode of `ailsa check` prints fix lines only for
`fail`, not `warn`. With the `pip install ailsa` step removed, neither file covers "`ailsa` not
found" (shell exit 127).
**Fix:** Say "the `detail` of the failed checks (or stderr if no JSON)"; add a line for exit 127.

### IN-03: The data probes are unbounded in exactly the failure case

**File:** `src/ailsa/readiness.py:203-204`
**Issue:** `SELECT 1 FROM hose_stats WHERE sp3_count > 0 OR … LIMIT 1` has no supporting index.
When all counts are zero (the case the probe exists to catch), it scans all ~7.9 M rows. The
module docstring promises bounded probes.
**Fix:** Check a bounded sample (`… FROM (SELECT … FROM hose_stats LIMIT 100000) WHERE …`) or
correct the docstring.

### IN-04: Download leftovers

**File:** `src/ailsa/cli/database.py:322,354-358`
**Issue:** On an md5 mismatch the ~830 MB archive stays on disk. The streaming GET has no timeout,
so a stalled connection hangs indefinitely.
**Fix:** Unlink the archive before raising; pass `timeout=(30, 300)`.

### IN-05: An empty `LUCY_FRAGMENTS_DATABASE` counts as unset

**File:** `src/ailsa/database/finder.py:152-158`; `src/ailsa/readiness.py:94-101`; `src/ailsa/cli/fragment.py:54-58`
**Issue:** `LUCY_FRAGMENTS_DATABASE=""` falls through to the tier search silently. The team driver
forwards every `*_DATABASE` key, so an empty value can arrive this way.
**Fix:** Test `env_var in os.environ` and treat an empty value as set but wrong.

### IN-06: Small inconsistencies

**File:** `src/ailsa/fragments/__init__.py:24`; `src/ailsa/lsd/validate.py:322,653`; `src/ailsa/readiness.py:25,77-80`
**Issue:** The package docstring example calls `search()` without the now-required
`max_heavy_atoms` (TypeError if copied). `inventory-accuracy` counts fragment filters F3-F9
while `fragment-files` counts F3 and up. readiness imports the private `parity._connect_ro`.
`FRAGMENTS_ENV_VAR` is defined twice (finder.py and readiness.py).
**Fix:** Update the example, use one fragment-filter predicate, and expose a public read-only
connect helper and a single constant.

### IN-07: `lsd validate` reads the file twice

**File:** `src/ailsa/cli/lsd.py:1386`; `src/ailsa/lsd/validate.py:851-852`
**Issue:** The inventory is parsed from a first read and the md5 for G7 is computed from a second
one. If the file changes in between, the relayed md5 does not belong to the validated content. A
`--previous` file without MULT lines yields "not an LSD input file" without saying which file.
**Fix:** Read once and pass the bytes to `run_checks`; prefix the error with the file role.

### IN-08: Lower-likelihood sanitise coverage gaps

**File:** `src/ailsa/sanitise/tokens.py:86-121`; `src/ailsa/sanitise/redact.py:166-168`
**Issue:** There is no Unicode normalisation, so a token typed in NFC does not match NFD file
names or text. UTF-32 is not scanned. On Linux `shutil.copy2` copies user xattrs into the copy,
and the scanner never reads them.
**Fix:** NFC-normalise both the tokens and the decoded text and path names; use `shutil.copyfile`
plus `os.utime` instead of `copy2`.

### IN-09: `--top` accepts 0 and negative values

**File:** `src/ailsa/cli/fragment.py:167-174`
**Issue:** `matches[:max_results]` with `--top -5` silently drops the last five results.
**Fix:** `type=click.IntRange(min=1)`.

---

_Reviewed: 2026-11-30T09:12:19Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
