---
description: "Predict 13C NMR chemical shifts for a SMILES structure. Use when: predict shifts, expected chemical shifts, what shifts would this have, HOSE code prediction, verify a structure"
argument-hint: "<smiles>"
allowed-tools: [Bash]
---

<objective>
Predict 13C NMR chemical shifts for a given SMILES string using the ailsa prediction engine, shiftpred (fast tier by default; `--backend shiftpred-accurate`
selects the accurate tier). `--backend hose` uses the HOSE tables of the reference database; use
it for comparisons only, it is never chosen automatically. The output shows a sigma (ppm) and a
status per carbon.

The reference database holds COCONUT natural products with predicted 13C shifts and NMRShiftDB
entries with measured 13C shifts.
COCONUT structures: COCONUT v5 (M. Sorokina, C. Steinbeck, Zenodo, doi:10.5281/zenodo.5336220, CC BY 4.0; Sorokina et al., J. Cheminform. 13, 2 (2021), doi:10.1186/s13321-020-00478-9). COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier, https://github.com/steinbeck/shiftpred), not measured.
</objective>

<process>

<step name="parse_arguments">
Parse the user's input for a SMILES string.

- **Required:** A SMILES string (should be quoted)
- If no arguments provided, show usage:
  ```
  Usage: /ailsa:predict "<smiles>"
  Example: /ailsa:predict "CCO"
  ```
  Then stop.
- Validate the SMILES is a non-empty string before proceeding.
</step>

<step name="run_prediction">
Execute the prediction via CLI:

```bash
ailsa predict c13 "<smiles>" --format json
```

Capture the JSON output. If the command fails, proceed to present_results with the error.
</step>

<step name="present_results">
Parse the JSON output and present results to the user.

**On success:**
- Show a predictions table with columns: Atom Index, Predicted Shift (ppm), Sigma, Status
- Report summary: total atoms predicted, atoms with predictions, number of flagged atoms
- Example table format:
  ```
  | Atom | Shift (ppm) | Confidence |
  |------|-------------|------------|
  | 0    | 18.2        | high       |
  | 1    | 57.8        | high       |
  ```

**On error:**
- If database not found: report error and suggest `ailsa database download`
- If SMILES invalid: report the RDKit parse error from CLI output
- If other error: report the error message from CLI output

**If some atoms carry the status `low support` or `unknown environment`:**
- Report which atom indices are flagged and their sigma
- Explain: "`low support` means shiftpred's training data hold few examples of this carbon's environment; `unknown environment` means none. The prediction is less reliable there. The flag is information, not a rejection."
- Suggest: "Try these alternatives:"
  1. "Use canonical SMILES (RDKit: `Chem.MolToSmiles(mol)`) — non-canonical SMILES may produce different atom numbering"
  2. "Simplify the structure — remove stereochemistry (/ and \ characters) and try again"
  3. "Check for unusual functional groups — the training data are natural products, which may lack synthetic scaffolds"
- Note: "Consider the range given by sigma rather than the point estimate."

**Only with `--backend hose`:** atoms without a HOSE-code match have no prediction; the HOSE tables
(7.9M entries) may not cover unusual functional groups or rare substitution patterns.
</step>

</process>
