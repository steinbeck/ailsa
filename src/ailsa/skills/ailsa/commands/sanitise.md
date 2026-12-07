---
description: "Remove compound identifiers from NMR datasets for blind CASE evaluation. Use when: prepare blind test, remove names, anonymise dataset, sanitise for CASE, blind testing"
argument-hint: "<dataset_path>"
allowed-tools:
  - Read
  - Write
  - Glob
  - Bash
---

<objective>
Prepare a Bruker NMR dataset for blind CASE evaluation: a sanitised copy without compound identifiers, with spectroscopic data untouched, and a final check that proves no listed name remains.

The work is split. You do the semantic part: decide which strings identify the compound and list them in a names file. `ailsa sanitise run` does the mechanical part (copy, leave out structure and audit files, rename path components, redact text files), and `ailsa sanitise check` is the final, deterministic proof. The dataset counts as sanitised only when `ailsa sanitise check` exits 0.
</objective>

## Contents

The steps in run order, then the guidance for the discovery step.

- validate_input: parse the argument, confirm a Bruker dataset
- discover_identifiers: read the text files and directory names, write the names file
- present_plan: show the number of entries and the output folder, wait for "proceed"
- run_sanitise: copy and redact with `ailsa sanitise run`
- resolve_findings: handle a remaining name until `ailsa sanitise check` exits 0
- handoff_instructions: blind CASE in a fresh session
- Guidance for the Discovery Step
- Identifier Categories to Detect
- Do Not Redact (False Positive Avoidance)

## Process

<process>

<step name="validate_input">
**Parse user argument and verify dataset structure.**

User provides dataset path:
```
/ailsa:sanitise <dataset_path>
```

**If no argument given**, show usage:
```
Usage: /ailsa:sanitise <dataset_path>

Example:
  /ailsa:sanitise data/compound/<compound name>
  /ailsa:sanitise data/nmrXiv/Classics_<compound name>
```

**Verify path exists:**
```bash
ls <dataset_path> 2>/dev/null
```

**Verify Bruker NMR structure:**
Look for numbered experiment directories (1, 2, 3, ...) containing acqus files. This confirms it's a Bruker dataset.

```bash
ls <dataset_path>/*/acqus 2>/dev/null
```

If no acqus files found, warn: "Path does not appear to be a Bruker NMR dataset (no experiment directories with acqus files found)."
</step>

<step name="discover_identifiers">
**Read the dataset's text files and directory names; collect every identifying string.**

Use the Glob tool to list all files, and read the text files that can carry a name. Do not read the
binary NMR data (fid, ser, 1r, 1i, 2rr, 2ri, 2ir, 2ii, the 3D variants) or images and PDFs.
Text files to read:
- title (often contains the compound name)
- acqus, acqu, acqu2s, acqu2 and procs, proc, proc2s, proc2 (`$$` path comments embed the original dataset directory)
- curdat, curdat2, orig: high risk, they carry the explicit `##$NAME=`/`##$NAME2=` dataset-name field
- scon, meta, parm.txt, clevels, dsp.hdr, eretic, cag_par, *.xml, *.txt, and any other non-binary file; the list is illustrative, not exhaustive
- structure files (*.mol, *.sdf, *.sd, *.mol2, *.cdx, *.cdxml, *.cml, *.mrv, *.smi, *.smiles, *.inchi, *.xyz, *.pdb, *.rxn, *.cif) and audit logs (audita.txt, auditp.txt) need no reading: `ailsa sanitise run` leaves them out of the copy. The check reports any structure file it still finds (kind `structure-file`) and structure content in any file, such as a molfile block or an InChI string (kind `structure-content`); both carry token 0
- PDFs and images need no reading either: the check decodes PDF streams and strings and the compressed text chunks of PNG files. A file it cannot see into completely (a 7z, rar or zstd archive, an encrypted zip member, a MestReNova document, a PDF with an undecodable stream, encryption or glyph-coded fonts) is never counted as clean: `ailsa sanitise run` leaves it out of the copy and lists it under `left_out_uncheckable`

Also look at the directory names, including the dataset folder itself.

**Bruker patterns to scan in every dataset (the most common real-world leaks):**
- `##$NAME= <...>` and `##$NAME2= <...>` — the dataset-name field; the angle-bracket value is almost always the compound name. Redact the value, keep the field key: `##$NAME2= <[REDACTED]>`.
- `$$ <path>` comment lines — Bruker writes the original acquisition/processing path here (e.g. `$$ /disk2/data/<user>/nmr/<truncated name>/7/acqus`, `$$ Z:/.../nmr/<compound name>/...`). The directory component is frequently the compound name. Redact only the name component, preserve the rest of the path.

Write every identifying string, one per line, into a names file: names, synonyms, truncated forms (directory names often shorten a name), codes, CAS numbers, InChI and InChIKey, database ids, and the dataset folder name if it identifies the compound. Place the file outside the dataset and outside the output folder, for example in a fresh temporary folder. Names never go on the command line, because a command line stays in the process list and the shell history of a session that must remain blind.
</step>

<step name="present_plan">
**Show the plan and require explicit user confirmation.**

```markdown
## Sanitisation Plan: [dataset_path]

- Names file: <path> (<N> entries)
- Output folder: <new folder, must not exist; no listed name anywhere in its full path, because the check examines every directory above it>
- The original dataset is never modified.

Type "proceed" to run, or "cancel" to abort.
```

**Stop and wait for the user's response.** If the user types anything other than "proceed", acknowledge and stop: "Sanitisation cancelled. No files were created."
</step>

<step name="run_sanitise">
**This step runs only after the user typed "proceed".**

```bash
ailsa sanitise run <dataset_path> --names-file <names_file> --out <new_folder> --format json
```

Pass `--min-prefix N` only if the discovery step showed that truncated forms of longer names occur and you did not list them.

- Exit 0: the copy is clean. Report the counts from the JSON, and list every entry of `left_out_uncheckable` to the user: those files are not in the copy because the check cannot see into them.
- Exit 1: a name remains. The JSON lists the masked locations (token number, path, offset). Go to resolve_findings.
- Exit 2: usage error or something could not be read. Report the error and stop.
</step>

<step name="resolve_findings">
**Repeat until `ailsa sanitise check` exits 0.**

For each masked location, find out why the name survived: usually a variant missing from the names file (add it), or a hit in a binary file or archive (decide with the user). Then check the new folder again:

```bash
ailsa sanitise check <new_folder> --names-file <names_file> --format json
```

If `ailsa sanitise run` was called with `--min-prefix N`, add the same `--min-prefix N` to every `ailsa sanitise check` call: without it the check does not look for the truncated forms, and its exit 0 proves nothing about them.

Exit 0 means no listed name remains: the dataset is sanitised. Exit 1: continue with the next findings. Exit 2: report the error. An error that starts with `not checkable:` names a file whose content the check cannot see into; it is never clean, so decide with the user whether that file stays out of the blind dataset. If you added names, run `ailsa sanitise run` again into a fresh output folder, because the copy was made with the shorter list.

Do not declare the dataset sanitised from your own re-reading of the files, because a re-reading is the step that let a name through in the first place; only the exit code of `ailsa sanitise check` counts.
</step>

<step name="handoff_instructions">
**Provide instructions for CASE analysis after sanitisation.**

```markdown
## Next Steps for Blind CASE Evaluation

### A Fresh AI Session Is Required

This AI session has seen the compound identity during sanitisation. To perform valid blind CASE evaluation:

1. **Start a new AI session** (do not continue in this session)

2. **In the new session**, run:
   ```
   /ailsa:case <sanitised_dataset_path> <molecular_formula>
   ```

3. **Provide the molecular formula** (simulating HRMS data), but do not mention the compound name or identity

4. **Do not reference this sanitisation session**, do not share this report with the CASE AI, and do not share the names file: it holds the answer

### Why This Matters

For valid CASE evaluation, the AI must:
- Determine structure from NMR correlations alone (HSQC, HMBC, symmetry)
- Generate and rank candidate structures objectively
- Handle ambiguity without prior knowledge

Using compound identity from metadata invalidates the evaluation: the AI would be confirming a known answer rather than solving the structure from spectroscopic data.

### Dataset Ready

The sanitised dataset at `<new_folder>` is ready for blind CASE evaluation. The names file is at `<names_file>`; keep it away from the blind session.
```
</step>

</process>

## Guidance for the Discovery Step

Semantic reasoning is required: chemical names vary enormously (systematic, trivial, trade names, case variants, names embedded in paths and dataset names), and only reading the files tells a revealing string from a generic one. The Read tool handles UTF-8, Latin-1 and CP1252 itself. SMILES detection is best-effort and low priority.

## Identifier Categories to Detect

**Category A: Chemical Names** (requires semantic understanding)

- IUPAC systematic names: locants, brackets and substituent prefixes around a parent name, such as `<n>-(<substituent>)<parent> acid` or `<n>,<n'>-di<substituent><parent>`
- Trivial/common names: `<compound name>`
- Trade names: `<trade name>`
- All case variants: `<Name>`, `<name>`, `<NAME>`

**Category B: Database Identifiers** (structured patterns)

- CAS numbers (format: xxxxxx-xx-x): "`<CAS number>`", "CAS `<CAS number>`"
- InChI strings (starts with "InChI=1S/"): "InChI=1S/`<formula>`/c..." (the connection, hydrogen and charge layers follow the formula)
- InChIKey (exactly 27 characters, format XXXXXXXXXXXXXX-YYYYYYYYYY-Z): "`<InChIKey>`"
- PubChem/ChEBI IDs: "CID 12345", "CHEBI:12345", "PubChem CID `<number>`"

**Category C: SMILES Strings** (best-effort, low priority)

SMILES notation patterns: element symbols with ring-closure digits, `=` and `#` for multiple bonds, parentheses for branches, lowercase letters for aromatic atoms, for example "`<smiles>`".

**Note:** SMILES detection is low priority. If some SMILES strings are missed, this is acceptable — exploiting SMILES for CASE cheating requires significant effort.

**Category D: File Paths Containing Compound Names**

File content often contains full file paths with compound names embedded:

Example:
```
##TITLE= Parameter file, TopSpin 4.1.0
$$  Z:/<user>/NMR/data/<project>/nmr/<compound name>/1/pdata/1/procs
```

**Redact only the compound name portion:**
```
##TITLE= Parameter file, TopSpin 4.1.0
$$  Z:/<user>/NMR/data/<project>/nmr/[REDACTED]/1/pdata/1/procs
```

A title line works the same way: `TITLE= <compound name> in CDCl3` becomes `TITLE= [REDACTED] in CDCl3`.

**Category E: Dataset Naming Patterns**

nmrXiv patterns:
- "Classics_`<compound name>`" → contains the compound name
- "nmrXiv_`<compound name>`_01" → contains the compound name

Lab naming patterns:
- "`<initials>`_`<compound name>`_01" → contains the compound name
- "`<prefix>`_`<compound name>`_`<date>`" → contains the compound name

Coded patterns (typically safe unless pattern is obvious):
- "AB012_3" → likely a lab code, not revealing
- "Compound_42" → generic

---

## Do Not Redact (False Positive Avoidance)

**Experiment types:**
- 1H, 13C, HSQC, HMBC, COSY, DEPT, NOESY, ROESY, TOCSY, etc.

**Solvents:**
- CDCl3, DMSO-d6, D2O, MeOD, acetone-d6, benzene-d6

**Software names:**
- TopSpin, nmrPipe, MestReNova, Bruker, Varian, Agilent

**Instrument parameters:**
- Frequency values (e.g., "499.870017809999 MHz")
- Sweep widths, acquisition times
- Temperature values (e.g., "298.15 K")
- Dates, timestamps

**Generic placeholders:**
- "Unknown", "Test", "Compound", and other generic labels for samples
- "Standard", "Reference"

**Chemical formulas:**
- "`<formula>`" (molecular formulas are data, not identifiers)
