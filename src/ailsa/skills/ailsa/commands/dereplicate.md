---
description: "Match 13C NMR spectrum against compound database. Use when: is this compound in the database, identify known compound, dereplication, match spectrum, compare shifts to database"
argument-hint: "<bruker_path_or_shifts> <formula> [-n N]"
allowed-tools:
  - Bash
---

<objective>
Run 13C dereplication by calling the ailsa CLI, matching an observed spectrum
against the compound database. Accept either a Bruker experiment path or a
comma-separated shift list, plus a molecular formula. Present ranked matches.

The reference database holds 1.11M compounds: COCONUT natural products with predicted 13C shifts
and NMRShiftDB entries with measured 13C shifts.
COCONUT structures: COCONUT 2.0, December 2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net, full SQL dump https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql; licence: CC0 as stated on the COCONUT download page). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured.

Stereoisomers get identical predicted shifts, so a tie is expected. Each match carries a
`tie_group`, and `top_tie_group_size` counts the matches tied with the top one: report the tie
group as it is and do not resolve it by order, because any order inside a tie is arbitrary and
would present one stereoisomer as the answer. `candidates_without_shifts` counts formula
candidates that have no stored shifts and so could not be scored.
</objective>

<process>

<step name="parse_arguments">
Parse user-provided arguments. Two input modes are supported:

**Mode 1 -- Bruker path + formula:**
```
/ailsa:dereplicate <compound_path>/2 <formula> -n 10
```

**Mode 2 -- Shift list + formula:**
```
/ailsa:dereplicate --shifts "<shift1>,<shift2>,<shift3>" <formula> -n 10
```

- Default `-n` to 10 if not provided by the user
- If no arguments given, show usage:

```
Usage: /ailsa:dereplicate <bruker_path> <formula> [-n N]
       /ailsa:dereplicate --shifts "<shifts>" <formula> [-n N]

Examples:
  /ailsa:dereplicate <compound_path>/2 <formula>
  /ailsa:dereplicate --shifts "<shift1>,<shift2>" <formula> -n 5
```
</step>

<step name="run_dereplication">
Execute the CLI command with `--format json` for structured output:

```bash
ailsa dereplicate c13 [parsed arguments] --format json
```

Capture both stdout (JSON results) and stderr (any errors).
</step>

<step name="present_results">
Parse the JSON output and present to the user:

**If `is_match` is true:**
Report "MATCH FOUND" with the top compound name, SMILES, and score.

**If `is_match` is false:**
Show top N candidates in a table:

```
# Dereplication Results for [formula]

No exact match found. Top candidates:

| Rank | Name         | SMILES       | Score |
|------|------------- |--------------|-------|
| 1    | compound_a   | CCC...       | 0.95  |
| 2    | compound_b   | CCO...       | 0.87  |
...
```

**If 0 matches returned (no compounds with this formula in database):**
- Report: "No compounds with formula [formula] found in the database (1.11M compounds from COCONUT + NMRShiftDB)."
- Suggest troubleshooting steps:
  1. "Check formula spelling — common mistakes: lowercase letters (element symbols start with a capital: `C<n>H<m>`, not `c<n>h<m>`), missing element counts (`C<n>H<m>O` vs `C<n>H<m>O1`)"
  2. "Try related formulas — if unsure about heteroatom count, try ±1 oxygen or nitrogen (e.g., `C<n>H<m>O`, `C<n>H<m>O2`)"
  3. "The compound may not be in the database — COCONUT covers about 1.08M natural products and NMRShiftDB about 33K experimental entries. Synthetic compounds and rare natural products may be absent."
  4. "Consider running full CASE instead: /ailsa:case — this determines structure from NMR data without requiring database lookup"

**If error (database not found, invalid formula, etc.):**
Report the error and suggest corrective action:
- Database missing: "Run: ailsa database download"
- Invalid formula: show the error message from the CLI
</step>

</process>
