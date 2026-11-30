---
phase: 108-foundation
fixed_at: 2026-11-30T10:05:55Z
review_path: .planning/phases/108-foundation/108-REVIEW.md
iteration: 1
findings_in_scope: 20
fixed: 19
skipped: 1
status: partial
---

# Phase 108: Code Review Fix Report

**Fixed at:** 2026-11-30T10:05:55Z
**Source review:** .planning/phases/108-foundation/108-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 20 (CR-01..CR-04, WR-01..WR-13, IN-01, IN-05, IN-09)
- Fixed: 19
- Skipped: 1 (WR-01, owner decision D-02)
- Not in scope by instruction: IN-02, IN-03, IN-04, IN-06, IN-07, IN-08

Every fix is one `fix(108): <id> ...` commit; two findings got a small follow-up commit.
Nothing was pushed. `status: partial` only reflects the deliberate WR-01 skip.

## How the fixes were verified

- Tests: only the touched test files, with
  `PYTHONDONTWRITEBYTECODE=1 timeout 60 ~/.venvs/ailsa-pinned/bin/python -m pytest -p no:cacheprovider -q <files>`.
  Final run over all touched test files: 708 passed (two batches, 6 s and 22 s).
- Positive controls: for CR-02, CR-03, WR-02, WR-05, WR-06, WR-07, WR-11, IN-01 and IN-05 the
  new tests were also run against the pre-fix source (that one file stashed, then restored) and
  failed there.
- Skill files: every commit that changes a file under `src/ailsa/skills/ailsa/` also carries the
  regenerated `tests/skill_files.sha256` and a CHANGELOG line (section 0.2.1);
  `tests/test_skill_files_unchanged.py` and `tests/test_skill_frontier.py` pass after each one.
- ruff: no new findings. The only findings left in touched files are the pre-existing ones
  (`cli/database.py` 4 × E501, `database/manager.py` 1 × E501, `tests/test_fragment_searcher.py`
  4, `tests/test_bond_pair_generator.py` 1).
- mypy: per-file `mypy <file>` cannot run in the pinned venv on vitus, because its rdkit stubs
  fail to parse and stop the check. I used a scratch config identical to `[tool.mypy]` that skips
  the rdkit stubs, and the same config for every before/after count. So the absolute numbers are
  not Sheldon's package-wide count of 121. What matters for the limit: no file's own error count
  went up.

| File | before | after |
|------|-------:|------:|
| src/ailsa/sanitise/decode.py (new) | – | 0 |
| src/ailsa/sanitise/scan.py | 0 | 0 |
| src/ailsa/sanitise/tokens.py | 0 | 0 |
| src/ailsa/sanitise/redact.py | 0 | 0 |
| src/ailsa/cli/sanitise.py | 0 | 0 |
| src/ailsa/lsd/validate.py | 0 | 0 |
| src/ailsa/case/model.py | 0 | 0 |
| src/ailsa/cli/fragment.py | 0 | 0 |
| src/ailsa/fragments/searcher.py | 0 | 0 |
| src/ailsa/cli/database.py | 3 | 3 |
| src/ailsa/database/manager.py | 2 | 2 |
| src/ailsa/prediction/bond_pair_generator.py | 1 | 1 |
| src/ailsa/readiness.py | 0 | 0 |
| src/ailsa/database/finder.py | 0 | 0 |

  Untouched modules that import a changed API (case/build, case/checks, case/variants, cli/case,
  cli/check, cli/lsd, fragments/__init__, fragments/models) were compared against the pre-fix
  tree (`git archive 812c09e`): unchanged (cli/lsd.py 7 → 7, the others 0 → 0).

## Fixed Issues

### CR-01: Sanitise check passes names hidden in compressed content it does not decode

**Status:** fixed: requires human verification (scope of the PDF decoding, see below)
**Files modified:** `src/ailsa/sanitise/decode.py` (new), `src/ailsa/sanitise/scan.py`, `src/ailsa/sanitise/redact.py`, `src/ailsa/cli/sanitise.py`, `src/ailsa/skills/ailsa/commands/sanitise.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_sanitise.py`
**Commit:** f376ec8
**Applied fix:** New stdlib-only module `ailsa.sanitise.decode` (new file, because it is a
decoder of its own). For PDF it decodes streams with FlateDecode, ASCIIHexDecode and
ASCII85Decode filters (chains too). It takes literal and hex strings from the decoded streams
and from the rest of the file, unescapes them (octal escapes as well) and joins the strings of
a stream, so a name split by kerning (`[(ab) -20 (cd)] TJ`) is whole again. For PNG it inflates
zTXt, compressed iTXt and iCCP chunks. Whatever is recognised but cannot be decoded becomes an
error starting with `not checkable:` (exit 2): 7z, rar, zstd, compress, lz4, cab, `.mnova`, an
encrypted or corrupt zip member, a corrupt archive, the nesting limit, an unknown or indirect PDF
filter, a stream that does not inflate completely, an encrypted PDF, text in Type0/CID or Type3
fonts (glyph codes, not characters), a truncated PNG chunk. `sanitise run` leaves such files out
of the copy and lists them in `left_out_uncheckable` (JSON) and as `LEFT OUT` lines (text). The
gzip and bzip2 magic now also checks the next header field, so a fid or ser that starts with two
matching bytes is not taken for an archive (and not left out). The skill text says what the
check decodes, that the agent lists the left-out files to the user, and that a `not checkable:`
error is never clean.
**For review:** image codecs inside a PDF (DCT, JPX, JBIG2, CCITT) are scanned as raw bytes, like
a standalone image file: pixels cannot be checked either way. Text in simple fonts with a custom
built-in encoding but no Type0/Type3 marker is not detected as glyph-coded (a documented limit of
a stdlib-only decoder). PDFs over 256 MiB are reported as not checkable.
**Tests:** tests/test_sanitise.py (new: Flate title, kerned/octal/hex strings, six undecodable PDF
cases, PNG zTXt/iTXt, PNG chunk that does not inflate, five opaque formats, encrypted zip member,
two-magic-bytes fid/ser, `run` leave-out), test_skill_files_unchanged.py, test_skill_frontier.py,
test_startup_cost.py.

### CR-02: Numeric tokens match inside numbers; redaction corrupts acquisition parameters

**Status:** fixed: requires human verification (whole-number semantics, see below)
**Files modified:** `src/ailsa/sanitise/tokens.py`, `src/ailsa/sanitise/scan.py`, `tests/test_sanitise.py`
**Commits:** 28a2a32, follow-up 3f1184f
**Applied fix:** Between two digit groups a name keeps its own separator (`12-34-5` never matches
`12345`). A name that starts or ends with a digit gets whole-number edges: no digit and no
"digit + decimal mark" on the outer side, so `400.13…` is never touched. This applies in text
and in every byte encoding (two-byte forms for UTF-16). The chunked byte scan now decides a match
near a chunk end in the next round, so the lookarounds always see their context. Tests:
CAS-shaped synthetic tokens against SFO1-style lines, a numeric id inside a decimal part, a `run`
that keeps `##$SFO1` intact, and CAS-shaped tokens built from digit runs of the 101 tracked
Bruker acqus/procs files, which must leave every line unchanged. The follow-up fixes a test flake
caused by the new edges: the binary-token test put a random byte after a token that may end in a
digit.
**For review:** letters next to a number do not block a match (`CID12345` still matches
`12345`). The price of the edges: a name ending in a digit that sits in raw binary data directly
followed by an ASCII digit byte is not matched. The same edges are needed in the byte patterns,
because the check scans text files as bytes too: without them, `run` (which redacts with the
text patterns) could leave a date such as `2026-11-30` that the check then flags forever.
**Tests:** tests/test_sanitise.py.

### CR-03: `prop-evidence` can never detect a hard heteroatom PROP and reports a pass

**Status:** fixed: requires human verification (which PROPs are listed, see below)
**Files modified:** `src/ailsa/lsd/validate.py`, `src/ailsa/skills/ailsa/references/inventory-validation.md`, `src/ailsa/skills/ailsa/references/lsd-reference.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_lsd_validate.py`
**Commit:** 694e62d
**Applied fix:** Checked against the LSD manual (`MANUAL_ENG.html`). The syntax is
`PROP P1 P2 P3 [P4]`, where P3 must be an `Ln` list; a literal element symbol is not allowed.
`lsd validate` now resolves every list command of the manual in file order: LIST, ELEM,
CARB/HETE/SP3/SP2/SP/FULL/QUAT/CH/CH2/CH3/CHAR/CPOS/CNEG, GREQ/LEEQ/GRTH/LETH and
UNIO/INTE/DIFF; redefinitions count by position. MULT now also records its optional charge. It
lists every PROP whose neighbour list holds a non-carbon atom. The resolved facts (atoms, count,
sign, neighbour list, its atoms and elements, definition lines) go into a new optional `details`
array of the check JSON. A PROP that cannot be resolved fails CRITICAL: an undefined list, a list
defined only after the PROP, a literal symbol, a malformed field, an undefined atom. Both
references now describe the real syntax (`ELEM L2 O` with `PROP 12 1 L2`).
**For review:** the listing takes any non-carbon element in the neighbour list, not only O and N
(mechanical; the devil's advocate judges).
**Tests:** tests/test_lsd_validate.py (ELEM/LIST/HETE/UNIO/GREQ forms, carbon-only list, file
order and redefinition, six unresolvable forms, inventory sub-check on a PROP, details in JSON),
tests/test_cli_lsd.py, skill guard tests.

### CR-04: The fragment guard trusts whatever `--formula` the caller passes

**Status:** fixed
**Files modified:** `src/ailsa/case/model.py`, `src/ailsa/cli/fragment.py`, `src/ailsa/skills/ailsa/references/lsd-search.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_cli_database.py`
**Commit:** 96f9dc6
**Applied fix:** New `parse_formula_strict` with the 118 periodic-table symbols. It rejects
unknown symbols, the isotope labels D and T (with a "write H" hint), zero or zero-padded counts
and an empty formula. `fragment search` exits 2 with the reason. The JSON echoes `formula_parsed`
(Hill order) next to `molecule_heavy_atoms`, so the devil's advocate can compare it with the run's
formula; `lsd-search.md` names both fields. As the owner decided, nothing is cross-checked against
the run record in code. `dropped_too_large` stays an honest count (tools report honestly).
**Tests:** tests/test_cli_database.py (7 rejected formulas, echo, parser unit test),
tests/test_case_workflow.py, skill guard tests.

### WR-02: Ranking and `--min-atoms` still use the unreliable stored `atom_count`

**Status:** fixed
**Files modified:** `src/ailsa/fragments/searcher.py`, `src/ailsa/cli/fragment.py`, `tests/test_fragment_searcher.py`
**Commit:** 3532f99
**Applied fix:** The heavy-atom count from the SMILES is computed first. It is used for the size
guard, the `--min-atoms` filter and the ranking `(-heavy_atoms, avg_deviation)`. Docstrings
follow.
**Tests:** tests/test_fragment_searcher.py (new: a long stored atom_count neither wins the ranking
nor passes `--min-atoms`), tests/test_cli_database.py.

### WR-03: The carbonyl exemption in `prop-evidence` is a chemistry judgement inside the tool

**Status:** fixed
**Files modified:** `src/ailsa/lsd/validate.py`, `src/ailsa/skills/ailsa/references/inventory-validation.md`, `src/ailsa/skills/ailsa/agents/ailsa-devils-advocate.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_lsd_validate.py`
**Commit:** 890d307
**Applied fix:** The 160–220 ppm exemption is removed. Every BOND to a heteroatom is listed, and
its `details` entry carries each atom's element, H count, hybridisation and comment shift. No
`in_160_220` flag was added, because that would put the rule back into the tool; the devil's
advocate reads the shift itself. Step 1 of the reference and the agent's step 4e now say that the
devil's advocate applies the carbonyl exception. The rule itself is unchanged.
**Tests:** tests/test_lsd_validate.py (carbonyl BOND listed with facts, aromatic C–O at 158.4 ppm
listed), skill guard tests.

### WR-04: Exclusion of 3- and 4-membered rings is enforced as a CRITICAL blocker

**Status:** fixed
**Files modified:** `src/ailsa/lsd/validate.py`, `src/ailsa/skills/ailsa/references/validation-checks.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_lsd_validate.py`
**Commit:** 58b8ed3
**Applied fix:** Missing `DEFF F1`/`F2` is now a WARNING ("ring exclusion not active"), and the
devil's advocate decides. CRITICAL stays for `DEFF NOT` (error 150), a second FEXP (error 402) and
DEFF lines without an FEXP line. A file without any DEFF needs no FEXP. `validation-checks.md` is
aligned: ring block, badlist and single-filter sections. A passing ring-exclusion check keeps
severity CRITICAL in its output, so `PASS CRITICAL ring-exclusion` is unchanged.
**Tests:** tests/test_lsd_validate.py, tests/test_cli_lsd.py, skill guard tests.

### WR-05: With overlapping names, part of a listed name survives redaction and is printed by the mask

**Status:** fixed
**Files modified:** `src/ailsa/sanitise/tokens.py`, `tests/test_sanitise.py`
**Commit:** 0aa294b
**Applied fix:** Overlapping matches merge into one region that carries all their token numbers
(the mask prints `[token 1,2]`). A lookahead group also finds overlapping occurrences of the same
name, so a self-overlapping occurrence is redacted whole and no character of a listed name
survives next to a replacement.
**Tests:** tests/test_sanitise.py (overlapping names via redact, mask, find_text and `run`;
self-overlap).

### WR-06: Separator tolerance misses common variants of multi-word names

**Status:** fixed
**Files modified:** `src/ailsa/sanitise/tokens.py`, `src/ailsa/sanitise/redact.py`, `tests/test_sanitise.py`
**Commit:** 5cf71c1
**Applied fix:** Between two name parts the matcher accepts up to 4 characters of whitespace (tab,
CR/LF and no-break space included), dots, hyphens and underscores, or none. This holds in text
and per byte encoding: two-byte forms for UTF-16, and the lone 0xA0 byte for ASCII names in
Latin-1 text. `max_pattern_bytes` grows to match. Digit groups keep their real separator
(CR-02). `run` also redacts a name broken across a line end, with a whole-text pass after the
line-wise one.
**Tests:** tests/test_sanitise.py (7 separator forms × 3 encodings, `run` with CRLF inside a name).

### WR-07: The root's ancestors are not checked, and a symlinked root loses its own name

**Status:** fixed
**Files modified:** `src/ailsa/sanitise/scan.py`, `tests/test_sanitise.py`, then `src/ailsa/skills/ailsa/commands/sanitise.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`
**Commits:** 956dcda, follow-up 970508d (skill text)
**Applied fix:** The check examines the root's name as given and as resolved, and every directory
above it in both the given and the resolved absolute path (kind `ancestor-path`, path masked). The
plan step of the skill now says the output folder's full path must not contain a listed name.
**Tests:** tests/test_sanitise.py (token in an ancestor, symlinked root named after the token),
skill guard tests.

### WR-08: Only four structure-file suffixes are left out of the copy

**Status:** fixed
**Files modified:** `src/ailsa/sanitise/scan.py`, `src/ailsa/sanitise/redact.py`, `src/ailsa/skills/ailsa/commands/sanitise.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`, `tests/test_sanitise.py`
**Commit:** efd248c
**Applied fix:** `STRUCTURE_SUFFIXES` now lives in scan.py and adds .sd, .cdxml, .mol2, .mrv, .smi,
.smiles, .inchi, .xyz, .pdb, .rxn and .cif. The check reports files and archive members with such
a suffix (kind `structure-file`) and structure content in any stream (kind `structure-content`):
the molfile counts line or `M  END`, the SD separator, a MOL2 header, CDXML, an InChI string. Both
kinds carry token 0. `.mnova` has been "not checkable" since CR-01.
**Tests:** tests/test_sanitise.py (7 suffixes, 4 content signatures, structure inside a zip, `run`
leave-out), skill guard tests.

### WR-09: The documented `check` does not pass on `run`'s `--min-prefix`

**Status:** fixed
**Files modified:** `src/ailsa/skills/ailsa/commands/sanitise.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`
**Commit:** 98e1f99
**Applied fix:** `resolve_findings` now tells the agent to pass the same `--min-prefix N` to every
`ailsa sanitise check` call whenever `run` used it.
**Tests:** tests/test_skill_files_unchanged.py, tests/test_skill_frontier.py.

### WR-10: Download skips verification silently on the fallback, picks an arbitrary archive, and extracts over the existing DB

**Status:** fixed
**Files modified:** `src/ailsa/cli/database.py`, `tests/test_cli_database.py`
**Commit:** e166dd6
**Applied fix:** The new constant `DATABASE_MD5 = 3761196282634119922ac6790dc6556c` (the prepared
new zip) is used whenever the API gives no checksum: on API failure with the fixed URL, and for an
API entry without `computed_md5`. Nothing is extracted unverified, and no `--no-verify` option
was added. `DATABASE_URL` is unchanged, so the fallback stops on the md5 mismatch until the owner
publishes, as intended. The archive is taken only by its name `ailsa-derep.db.zip`; anything else
fails and lists the file names. Today's public item lists only `lucy-ng-derep.db.zip`, so
`download` fails loudly until the new version is up. Extraction needs exactly one `.db` member,
writes to a temporary file next to the target and replaces the target only after success.
**Tests:** tests/test_cli_database.py (fallback with the pinned md5 succeeds, the unverified
fallback is refused, item without the named archive, CRC error keeps the existing DB and leaves no
`.part`, two `.db` members).

### WR-11: `generate-bond-pairs --replace` empties the table before the rebuild

**Status:** fixed
**Files modified:** `src/ailsa/cli/database.py`, `src/ailsa/database/manager.py`, `src/ailsa/prediction/bond_pair_generator.py`, `tests/test_cli_bond_pairs.py`
**Commit:** 3e63204
**Applied fix:** The records are built first, read-only (new `BondPairStatsGenerator.build_records`;
`populate_database` uses it). Then the delete and all inserts run in one transaction:
`insert_bond_pair_stats_batch(commit=False)`, committed once or rolled back. A build with no rows
stops before anything is written.
**Tests:** tests/test_cli_bond_pairs.py (build failure keeps the old rows, an insert failing
part-way rolls back), tests/test_bond_pair_generator.py.

### WR-12: The LSD probe passes when the binary cannot run; outlsd is never executed

**Status:** fixed
**Files modified:** `src/ailsa/readiness.py`, `tests/test_cli_check.py`
**Commit:** 6b41933
**Applied fix:** LSD without a parsed banner now fails. The reason comes from one execution probe:
cannot be executed, killed by a signal, no exit within 5 s, or ran without an LSD banner. outlsd
is run once with no arguments and empty stdin in a temporary directory; on vitus it prints its
usage, exits 1 and writes nothing. A start failure, signal or timeout fails it, its usage exit
code does not. While writing the tests I found that the test fixture had replaced `subprocess.run`
globally (to block macOS Spotlight), so no binary ever ran in `test_cli_check.py`. It now blocks
`mdfind` only. As a result the file takes about 12 s instead of 1 s, because each shim start costs
about 0.25 s here.
**Tests:** tests/test_cli_check.py (exec-format error, no banner, signal for LSD and outlsd; outlsd
usage exit 1 is ok), tests/test_cli_main.py, tests/test_startup_cost.py.

### WR-13: Missing RDKit yields exit 2 instead of 1

**Status:** fixed
**Files modified:** `src/ailsa/readiness.py`, `tests/test_cli_check.py`
**Commit:** fa0af9c
**Applied fix:** The HOSE import sits in a helper. Its ImportError is reported as a missing
capability (exit 1) with a fix line. Checked in a fresh interpreter with RDKit blocked: status
fail, exit code 1.
**Tests:** tests/test_cli_check.py.

### IN-01: The `filter-expression` substring test accepts `NOT F10` for `NOT F1`

**Status:** fixed
**Files modified:** `src/ailsa/lsd/validate.py`, `tests/test_lsd_validate.py`
**Commit:** a143cde
**Applied fix:** One helper serves filter-expression and the previous-file ring-block comparison
(same defect there): `NOT Fn` as a whole word, or Fn inside a `NOT ( ... )` group that holds only
OR. So `NOT (F1 OR F2)` is accepted and `NOT (F1 AND F2)` is not.
**Tests:** tests/test_lsd_validate.py.

### IN-05: An empty `LUCY_FRAGMENTS_DATABASE` counts as unset

**Status:** fixed
**Files modified:** `src/ailsa/database/finder.py`, `src/ailsa/cli/fragment.py`, `src/ailsa/readiness.py`, `tests/test_database_finder.py`, `tests/test_cli_database.py`, `tests/test_cli_check.py`
**Commit:** 4a7462a
**Applied fix:** The finder, `fragment info`/`search` and the readiness probe test whether the
variable exists. An empty value is "set, not an existing .db file", and the message shows the raw
value. `LUCY_DATABASE` keeps its behaviour, which is outside this finding.
**Tests:** tests/test_database_finder.py, tests/test_cli_database.py, tests/test_cli_check.py.

### IN-09: `--top` accepts 0 and negative values

**Status:** fixed
**Files modified:** `src/ailsa/cli/fragment.py`, `tests/test_cli_database.py`
**Commit:** 00dcbc8
**Applied fix:** `--top` is `click.IntRange(min=1)`; 0 or a negative value is a usage error
(exit 2).
**Tests:** tests/test_cli_database.py.

## Skipped Issues

### WR-01: A strict "below n" bound still admits the whole molecule minus one atom

**File:** `src/ailsa/fragments/searcher.py:184`
**Reason:** skipped on instruction. The strict bound "fragment heavy atoms < molecule" is the
owner's decision D-02, and a cap will be set from Phase 110 data. The per-hit `heavy_atom_fraction`
(and the top-level one) stays in the `fragment search` JSON; `test_fraction_fields` still passes.
**Original issue:** a fragment of n-1 heavy atoms (the whole skeleton without one methyl or OH)
is still returned; `heavy_atom_fraction` makes the size visible but limits nothing.

## Notes

- **Working tree:** the fixes were made directly on `master` in the main checkout, not in a
  separate git worktree. Two reasons. The pinned venv imports `ailsa` editable from this checkout,
  so tests in a worktree would have tested the old code. And the worktree cleanup needs `rm` and
  `git worktree remove`, which the hard rules exclude. No recovery sentinel was written.
- **Left open on purpose:** IN-04 is out of scope. With the intended md5 mismatch on the fallback
  (WR-10), every fallback download leaves the ~830 MB zip next to the target until the owner
  publishes the new figshare version. The other INFO items (IN-02, IN-03, IN-06, IN-07, IN-08)
  are untouched.
- **New file:** `src/ailsa/sanitise/decode.py` (CR-01).
- **Not pushed.** The repository is public; pushing is the owner's call.

## Verifier gaps (IN-08, IN-02)

The verification (`108-VERIFICATION.md`, 2026-11-30) found both review items still open and
counted them as residual gaps of FOUND-06 and FOUND-04. They are fixed under the same rules as
above: main checkout on `master`, only touched test files run, one commit per item, nothing
pushed. The frontmatter counts above describe iteration 1 and are left as they are; this section
adds two fixed findings and no skipped ones.

### IN-08: Lower-likelihood sanitise coverage gaps

**Status:** fixed: requires human verification (matching scope and the trade-offs below)
**Files modified:** `src/ailsa/sanitise/tokens.py`, `src/ailsa/sanitise/scan.py`, `src/ailsa/sanitise/redact.py`, `tests/test_sanitise.py`
**Commit:** 7ff65be
**Applied fix:**
- Unicode normalisation: every name is normalised to NFC. Each accented letter then matches
  composed or decomposed, also mixed letter by letter. Where NFD reorders combining marks across
  letters, the fully decomposed form is added as well. This holds for the text patterns (file,
  directory and member names, symlink targets, xattr names, `run`'s redaction and renaming) and
  for every byte pattern (UTF-8, UTF-16, UTF-32; Latin-1 composed only, since it has no
  combining marks). The names file may hold either form, and `load_tokens` counts both as one
  name. The scanned text is not normalised. The patterns carry both forms instead, so offsets,
  masks and redaction work on the original text and the mask covers everything `find_text`
  reports.
- UTF-32: LE and BE byte patterns, with whole-number edges and separator runs. Because the
  check works on bytes, it finds UTF-32 text with or without a BOM. `run` redacts UTF-32 text
  that has a BOM. The UTF-32 marks are tested before the UTF-16 ones, because `FF FE 00 00`
  starts with `FF FE`. UTF-32 without a BOM is handled like UTF-16 without one: `run` copies it as
  binary and the check reports it (exit 1). `max_pattern_bytes` now allows 4 bytes per code
  point of the decomposed form plus separator runs of four-byte characters.
- Extended attributes: `run` copies content and permission bits only. Copied files go through
  `shutil.copyfile` + `shutil.copymode`, and redacted text files get `copymode`. `copy2` and
  `copystat` are no longer used. The check reads the xattr names (kind `xattr-name`) and values
  (kind `xattr-value`, scanned in every encoding) of the root and of every entry, without
  following links, wherever `os.listxattr` exists (Linux). Where it does not (macOS Python),
  nothing is read and nothing is reported. ENOTSUP/EOPNOTSUPP counts as "no xattrs". An
  attribute that vanishes between listing and reading is skipped. Any other failure is an error
  (exit 2). An xattr name is never printed: the output shows only the masked path and the kind.

**For review:**
- The copy no longer keeps the source's timestamps, because the instruction was data and mode
  only. No code or test relied on them.
- On macOS the check cannot see xattrs (Python has no `os.listxattr` there) and does not say so.
  `run` never copies them, so this matters only for a tree that is checked without `run`.
- The UTF-32 patterns can also match runs of small int32 values in raw binary data (a Bruker fid
  is int32). Such a hit is a finding, never a silent pass. For names of normal length it is very
  unlikely; short `--min-prefix` forms make it more likely.
- Little-endian text read one byte later is big-endian (UTF-16 already behaved this way), so one
  UTF-32-LE occurrence can be reported once per byte order.
- Not covered on the byte side: a single letter with two marks in a partly composed form (for
  example a composed letter plus a second mark in non-canonical order). Covered are NFC, NFD and
  letter-by-letter mixtures of the two.

**Positive control:** the new tests were also run against the pre-fix source (`git archive HEAD`
into scratch, pytest's `pythonpath` pointed at it). The 12 tests of new behaviour failed there.
The "unavailable or unsupported xattrs are skipped" test passes there trivially, and the
real-xattr test is skipped on macOS.
**Tests:** tests/test_sanitise.py. New tests cover:
- NFC, NFD, mixed and upper-case text in all five Unicode encodings, with the names file in
  either form
- reordered marks
- de-duplication in the names file
- an NFD directory name and NFD content on disk
- UTF-32 with and without a BOM
- `run` redacting UTF-32 text that has a BOM, and UTF-32 without a BOM being caught
- `run` renaming and redacting NFD forms
- xattr name and value findings through a stand-in API
- unavailable or unsupported xattrs skipped, unreadable xattrs reported as an error
- `run` copying no xattrs and keeping the mode
- real xattrs on Linux (skipped here)

Also run: tests/test_startup_cost.py.

### IN-02: Skill text on exit 2 and on a missing CLI

**Status:** fixed
**Files modified:** `src/ailsa/skills/ailsa/commands/status.md`, `src/ailsa/skills/ailsa/commands/case.md`, `src/ailsa/skills/ailsa/CHANGELOG.md`, `tests/skill_files.sha256`
**Commit:** d388b4a
**Applied fix:** on exit 2, both files now show the `detail` of every failed check from the JSON
on stdout, and stderr only if no JSON was printed. Both files gained a branch for shell exit
127 / `command not found`: the `ailsa` CLI itself is missing, so they stop and tell the user to
install the package and put `ailsa` on PATH. status.md skips the report in that case, because
there is no JSON. The manifest was regenerated with the documented command (only the two hashes
changed), and the CHANGELOG has a new line under 0.2.1. One line wrap had to move: the frontier
guard reads a line that starts with the bare word `ailsa` as a command.
**Not changed:** in text mode `ailsa check` still prints fix lines for `fail` only, not for `warn`.
The review mentions this in its issue text but not in its fix line, and both skill files use
JSON mode.
**Tests:** tests/test_skill_files_unchanged.py, tests/test_skill_frontier.py,
tests/test_cli_skill.py (367 passed). The commit hook ran the skill suites again (378 passed).

### Checks for both

| File | mypy before | after |
|------|------------:|------:|
| src/ailsa/sanitise/tokens.py | 0 | 0 |
| src/ailsa/sanitise/scan.py | 0 | 0 |
| src/ailsa/sanitise/redact.py | 0 | 0 |
| src/ailsa/cli/sanitise.py (unchanged, uses the API) | 0 | 0 |

Same scratch mypy config as above. ruff: no findings in the touched Python files. Final runs:
tests/test_sanitise.py 115 passed, 1 skipped (real xattrs, Linux only); tests/test_startup_cost.py
10 passed. The real-xattr test first runs on Sheldon, in the next gate.

Left alone: `.planning/REQUIREMENTS.md` has an uncommitted change from another session (FOUND-01
set back to `[ ]`). It is not part of these commits.

---

_Fixed: 2026-11-30T10:05:55Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
