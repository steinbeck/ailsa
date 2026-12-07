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

## Replaced by this phase

| Rule | File | Rule in short | Replaced by |
|------|------|---------------|-------------|

## Removal list

| Rule | File | Rule in short | What it said and why it goes: no evidence |
|------|------|---------------|-------------------------------------------|

## Loss audit

Filled by the closing text plan, which re-runs the inventory against the reworked tree.
