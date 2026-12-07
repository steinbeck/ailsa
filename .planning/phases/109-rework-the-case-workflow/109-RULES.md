# Phase 109 rule inventory

Public record of which rules of the frontier skill text were kept, replaced or removed during the workflow rework, and why. It carries no dataset numbers, compound identities, run ids or vendor names. The source pointers for every row live in a private table outside the repository (same rule id), together with the snapshot of the old skill tree.

## Method

**What counts as a rule.** A sentence or bullet that obliges, forbids, fixes an order or sets a numeric cutoff (must, never, always, only, do not, exactly, before or after as an obligation, thresholds). Plain step descriptions without an obligation are workflow, not rules, and are not listed.

**Rule ids.** One id `R-<file key>-<nn>` per rule. A rule that appears in several files shares one id.

**Evidence classes.**

| Class | Meaning | Kind |
|-------|---------|------|
| run-record | seen in the run record of one of our runs | observed |
| uat-log | seen in a blind acceptance run and logged | observed |
| benchmark | seen in the benchmark results | observed |
| phase-report | recorded in a phase summary or verification report | observed |
| measurement | backed by a dedicated measurement | observed |
| lsd-necessity | the LSD solver rejects or mis-reads the input otherwise | compelling |
| chemistry-necessity | the chemistry makes the opposite wrong | compelling |
| none | no evidence found | none |

**Decisions.**

- keep: the class is not none. The skill text states the failure the rule prevents in one plain sentence, in place of capital-letter emphasis.
- remove: class none. The rule leaves the skill and is listed in the removal list below with one sentence.
- replaced: superseded by a gate of this phase, by the route of the preceding rework, or by a measured replacement of a threshold.

The skill carries only the one-sentence failure reason. Source pointers (file and entry, date, run label) stay in the private table. No "to be measured" markers appear in the skill.

## Kept rules

| Rule | File | Rule in short | Failure it prevents | Evidence class |
|------|------|---------------|---------------------|----------------|
| R-diag-01 | ailsa-diagnostic | Run every check, document PASS and FAIL | The root cause may be a combination, which a failures-only report hides | phase-report |
| R-diag-02 | ailsa-diagnostic | Specific LSD commands, no generic advice | The team cannot act on advice without concrete syntax | phase-report |
| R-diag-03 | ailsa-diagnostic | Quantitative evidence | A diagnosis without numbers cannot be checked | phase-report |
| R-diag-04 | ailsa-diagnostic | Rate confidence honestly | A wrong HIGH rating sends the team in the wrong direction | phase-report |
| R-diag-05 | ailsa-diagnostic | One primary fix, secondary fixes optional | The coordinator needs the root-cause fix first | phase-report |
| R-diag-06 | ailsa-diagnostic | Verification step with every fix | The team cannot tell whether the fix worked | phase-report |
| R-diag-07 | ailsa-diagnostic | Document the spectral quality | S/N decides whether a recommendation is feasible | phase-report |
| R-diag-08 | ailsa-diagnostic | Timestamped name for a further report | Overwriting loses the diagnostic history | phase-report |
| R-diag-09 | ailsa-diagnostic | No subagents (leaf agent) | Only the coordinator spawns | phase-report |
| R-diag-12 | ailsa-diagnostic | Ring-exclusion count must not decrease | A decrease means ring exclusions were lost | phase-report |
| R-zero-01 | diagnose-zero-solutions | sp2 count even | Each double bond joins two sp2 atoms; an odd count gives 0 solutions | chemistry-necessity |
| R-zero-02 | diagnose-zero-solutions | Hydrogen budget equals the formula | LSD must place every formula hydrogen | lsd-necessity |
| R-zero-03 | diagnose-zero-solutions | HMBC at an HSQC position is a one-bond artefact | The two correlations contradict each other | lsd-necessity |
| R-zero-05 | diagnose-zero-solutions | Declare every HMBC proton, no atom twice | LSD aborts before searching | lsd-necessity |
| R-zero-06 | diagnose-zero-solutions | Line order is not a cause | Chasing the order wastes an iteration | lsd-necessity |
| R-zero-07 | diagnose-zero-solutions | Group only the carbon side of HMBC | A grouped proton side aborts LSD | lsd-necessity |
| R-zero-08 | diagnose-zero-solutions | Carbons closer than one data point are ambiguous | The correlation may be assigned to the wrong carbon | chemistry-necessity |
| R-exp-01 | diagnose-solution-explosion | ELIM only after all HMBC are in | ELIM hides a wrong line instead of exposing it | lsd-necessity |
| R-exp-03 | diagnose-solution-explosion | No explicit bond range if ELIM should act | ELIM cannot act on such a line | lsd-necessity |
| R-exp-05 | diagnose-solution-explosion | Quaternary carbon needs HMBC | Without it the atom floats and solutions explode | chemistry-necessity |
| R-exp-07 | diagnose-solution-explosion | Constrain heteroatom positions | Unconstrained heteroatoms permute | chemistry-necessity |
| R-exp-08 | diagnose-solution-explosion | List names and exact counts | LSD aborts, or the true structure is excluded | lsd-necessity |
| R-exp-09 | diagnose-solution-explosion | Tag equivalence COSY; no SYME | The devil's advocate needs the tag; SYME aborts LSD | lsd-necessity |
| R-rep-02 | diagnostic-report | Fixed report structure, written outside the dataset | The coordinator extracts fixed sections; the dataset stays read-only | phase-report |
| R-lsdref-01 | lsd-reference | Shift in each MULT comment | The atom-by-atom ranking reads the shift there | phase-report |
| R-lsdref-02 | lsd-reference | Bridgehead carbon is sp3 with 0 H | Marking it sp2 breaks the sp2 count and the ring fusion | chemistry-necessity |
| R-lsdref-03 | lsd-reference | Pyrrole-type N-H is N 3 1 | An odd sp2 count aborts the run | lsd-necessity |
| R-lsdref-04 | lsd-reference | One HSQC line per atom | A second line aborts the run | lsd-necessity |
| R-lsdref-05 | lsd-reference | Own HSQC line for every HMBC proton, heteroatoms included | LSD aborts before searching | lsd-necessity |
| R-lsdref-07 | lsd-reference | Group only the carbon side of HMBC | A grouped proton side aborts LSD | lsd-necessity |
| R-lsdref-08 | lsd-reference | List names L1 to L20 | Other names abort the run | lsd-necessity |
| R-lsdref-09 | lsd-reference | Hard heteroatom constraint needs direct evidence | A wrong hard constraint excludes the true structure, which ranking cannot recover | uat-log |
| R-lsdref-10 | lsd-reference | No SYME, no DEFF NOT | LSD aborts on both | lsd-necessity |
| R-lsdref-11 | lsd-reference | Equivalence COSY with explicit range, tagged | ELIM may drop the pair; the tag lets the review tell it from peak-data COSY | lsd-necessity |
| R-lsdref-12 | lsd-reference | Even sp2 count | Each double bond joins two sp2 atoms | chemistry-necessity |
| R-lsdref-13 | lsd-reference | ELIM only after all HMBC lines are in | ELIM hides a wrong line instead of exposing it | lsd-necessity |
| R-lsdref-15 | lsd-reference | A line with an explicit range is immune to ELIM | ELIM cannot act on it | lsd-necessity |
| R-lsdref-16 | lsd-reference | One FEXP line, filter block in every file | A second FEXP aborts; dropped filters readmit strained rings | lsd-necessity |
| R-lsdref-17 | lsd-reference | Ring3 exception for 45-55 ppm with oxygen | Excluding three-membered rings removes a real epoxide | chemistry-necessity |
| R-lsdref-18 | lsd-reference | Run LSD through the runner | A hand-run solver once reported success without the ring filters | phase-report |
| R-lsdref-20 | lsd-reference | Solver runs only after review of exactly that file | An unreviewed or edited file reaches the solver | phase-report |
| R-lsdsearch-01 | lsd-search | DUPL 1 and MAXS in every file | The ranking may judge a right structure by an arbitrary assignment; a count at the cap is incomplete | phase-report |
| R-lsdsearch-03 | lsd-search | Fragment search needs the formula and returns only smaller fragments | The database could hand a blind run the whole answer | phase-report |
| R-lsdsearch-04 | lsd-search | Failed fragment search: report unavailable, continue, no filesystem search | Agents spent iterations searching the disk for a missing database | phase-report |
| R-lsdsearch-05 | lsd-search | Zero-solution fallback keeps FEXP and the ring lines | Without FEXP the ring filters are silently off | lsd-necessity |
| R-lsdsearch-06 | lsd-search | Every viable family searched separately | The correct family is otherwise never handed to LSD | benchmark |
| R-lsdsearch-07 | lsd-search | Deduplicated union, one ranking with the accurate tier | Duplicates distort ranks; a per-family ranking hides the winner | phase-report |
| R-cinv-01 | constraint-inventory | Update the previous inventory, never rebuild | A block rebuilt from memory drops constraints | phase-report |
| R-cinv-02 | constraint-inventory | Inventory and commands in one write | The counts drift from the commands | phase-report |
| R-cinv-03 | constraint-inventory | Check ring exclusion and the one FEXP at the first iteration | Ring exclusion was lost between iterations | phase-report |

## Replaced by this phase

| Rule | File | Rule in short | Replaced by |
|------|------|---------------|-------------|
| R-zero-04 | diagnose-zero-solutions | Fixed carbon and proton tolerance for a one-bond artefact | The peak widths of the run itself (replaced-measured) |
| R-lsdref-06 | lsd-reference | Fixed 1.5 and 0.3 ppm window for the one-bond artefact | The peak widths of the run itself, as for R-zero-04 |

## Removal list

| Rule | File | Rule in short | What it said and why it goes: no evidence |
|------|------|---------------|-------------------------------------------|
| R-diag-10 | ailsa-diagnostic | Cite reference files instead of re-explaining | Style rule; no failure behind it |
| R-diag-11 | ailsa-diagnostic | A fixed number of findings and fixes per report | Counts with no failure behind them; the same in the report template (R-rep-01) |
| R-zero-09 | diagnose-zero-solutions | Minimum carbon spacing of 1.5 resolution points | The factor had no source; the spacing is now one data point |
| R-exp-02 | diagnose-solution-explosion | ELIM above 3 is excessive, 3 is the ceiling | No run or measurement singles out 3 |
| R-exp-04 | diagnose-solution-explosion | Ratio bands with expected solution counts and a 0.5 fail line | Cutoffs and predicted counts without any measurement; the ratio stays as context |
| R-exp-06 | diagnose-solution-explosion | Fixed threshold steps, search window and correlation count for floating quaternary carbons | Numbers without evidence; the procedure stays, the values go |
| R-rep-01 | diagnostic-report | Typical number of findings and fixes | Counts with no failure behind them |
| R-lsdref-14 | lsd-reference | ELIM ceiling of 3 and fixed plausibility numbers | No run or measurement singles out the numbers; plausibility now rests on shifts and double-bond equivalents |
| R-lsdref-19 | lsd-reference | Solution-count bands (10-100, over 100) | Cutoffs without any measurement; the count stays as context |
| R-lsdsearch-02 | lsd-search | Always one fragment, never several | No run or measurement showed harm from several; the size guard stays as a Phase 108 decision, and the file still carries one goodlist |
| R-lsdsearch-08 | lsd-search | Family with more than about 50 solutions is not converted | The number had no source |

## Loss audit

Filled by the closing text plan, which re-runs the inventory against the reworked tree.
