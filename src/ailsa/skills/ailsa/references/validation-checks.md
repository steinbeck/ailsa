# Pre-solver validation checks

The checks the devil's advocate (DA) runs on an LSD file before the solver may run. The first
group guards against constraint losses and input errors that occurred in earlier runs; the
structural integrity checks apply to every file in every iteration.

The order of a review:

1. Run the mechanical checks: `ailsa lsd validate <compound.lsd> --format json`. Each check below
   names the id under which the command reports it; read the `checks` array and take the message
   of every failed check with its severity.
2. Apply the judgement checks, which have no command check and are marked "judgement": the DA
   evaluates them itself.
3. Approve with `ailsa lsd validate <compound.lsd> ... --approve`, which records the approval
   bound to the file's exact content. Add `--override-reason "<why>"` only when a `CRITICAL`
   check is judged not to apply. A blocked file gets no approval.
4. Send the verdict (`[VALIDATION-PASSED]` or `[VALIDATION-BLOCKED]`) to `lsd-engineer`, and the
   same text prefixed `[COPY]` to `main`, which is welcome but not what the coordinator depends
   on: it reads the recorded check result. `[VALIDATION-PASSED]` goes out only after the approval
   command has succeeded.

Each check carries its severity: `CRITICAL` blocks the solver run, `WARNING` is flagged and the
run may proceed with a justification, `INFO` is logged. Each check states the failure it prevents.

## Contents

- Checks for known failure modes
- Ring exclusion block present
- Signal grouping applied
- COSY equivalence pairs cross the ring
- Grouped HMBC notation kept
- Detection constraints present
- Structural integrity checks
- sp2 count parity
- H budget balance
- Correlation order
- One HSQC line per atom
- HMBC reference validity
- Badlist completeness
- Ranking prerequisites
- ELIM usage
- Path lengths
- Fragment file existence
- Single filter expression
- Aromatic ring expectation

## Checks for known failure modes

Each of these checks catches a constraint loss or input error that earlier runs produced. Run
them on every validation, in every iteration.

### Ring exclusion block present (`WARNING`)

Prevents: a ring exclusion block written in iteration 1 and not carried forward lets solutions
with strained three- and four-membered rings survive. Some skeletons do contain a cyclopropane or
cyclobutane ring (an epoxide shows at 45-55 ppm with oxygen), so whether the block belongs in the
file is a judgement: the command reports it, the DA decides.

Check that `DEFF F1` and `DEFF F2` are present. If either is missing: `WARNING` ("ring exclusion
not active"); flag it unless the expected skeleton has a three- or four-membered ring, and give
the reason. When filters are defined, exactly one `FEXP` line names them: DEFF lines without an
FEXP line are `CRITICAL` (the filters are inactive), and so are two or more FEXP lines (LSD
aborts with `error 402`; all filters belong in one expression).

Reported as `ring-exclusion` (the two DEFF lines) and `filter-expression` (one FEXP line).

The minimum block in native form:

```
DEFF F1 "ring3"
DEFF F2 "ring4"
FEXP "NOT F1 AND NOT F2"
```

With a fragment goodlist, `DEFF F3 "<fragment file>"` is added and the line reads
`FEXP "F3 AND NOT F1 AND NOT F2"`.

`DEFF NOT` is not LSD syntax: `DEFF NOT C1CC1` aborts the run (`error 150`), and `ailsa lsd run`
passes the file to LSD unchanged. Any `DEFF NOT` line is `CRITICAL`, also in a file carried over
from an older iteration: replace it with the native block above.

### Signal grouping applied (`WARNING`)

Judgement: the DA evaluates this.

Prevents: grouping detection can find close signals (for example 29.5 and 29.8 ppm) that never
reach the LSD file as COSY equivalence constraints or grouped HMBC notation, which leaves the
ambiguity unexpressed.

If the NMR chemist reported signal groups, check that the grouped atoms have either:
- a COSY equivalence line (`COSY atom1 atom2  ; equiv-pair`), or
- grouped HMBC notation (`HMBC (N M)`).

### COSY equivalence pairs cross the ring (`CRITICAL`)

Judgement: the DA evaluates this.

Prevents: within-group pairs (for example `COSY a b` and `COSY c d`, where a and b share one shift
group and c and d share another) instead of cross-ring pairs (`COSY a c` and `COSY b d`) put the
wrong class of topological constraint on the ring. The aromatic ring then never emerges from LSD,
and the team is pushed to explicit ring BONDs, which are a last-resort escalation.

When `COSY` lines tagged `; equiv-pair` are present, check that each pair joins atoms from
different chemical-shift groups (cross-ring), not from the same chemical-shift group
(within-group).

```bash
# Cross-ring COSY pairs derived by the program:
ailsa detect aromatic-cosy "<shifts>" --multiplicities "<mults>"
# Verify COSY lines in compound.lsd match the tool output (not hand-derived alternatives)
```

`ailsa detect aromatic-cosy` is the authoritative source of aromatic equivalence pairs. If the file
has `; equiv-pair` COSY lines and no call to it is documented in the notes of the generated
progress log or in the LSD engineer's `[ITERATION-COMPLETE]` message, flag `CRITICAL`: hand-assigned
pairs tend to join atoms of the same shift group, and within-group pairs cause LSD error 283 when
ring BONDs are present.

Trigger: any COSY pair tagged `; equiv-pair` whose two atoms map to the same chemical-shift group
(the same ppm from HSQC): `CRITICAL`.

### Grouped HMBC notation kept (`CRITICAL`)

Prevents: a later iteration reverting grouped notation such as `HMBC (6 7) 2` to `HMBC 6 2`, which
turns an ambiguous correlation into an assignment to one carbon.

Compare the grouped HMBC lines (`HMBC (`) of both files. If iteration N has fewer than iteration
N-1, or a grouped line of N-1 is missing: `CRITICAL`. Reported as `previous-constraints-kept`.

### Detection constraints present (`WARNING`)

Judgement: the DA evaluates this.

Prevents: neighbourhood detection can run and still leave only the BOND for C=O in the file, with
no PROP or LIST for the other mandatory neighbours it found.

If the NMR chemist reported mandatory neighbours beyond the carbonyl (for example C-O at 50-90
ppm), check that the corresponding PROP/LIST constraints exist in the LSD file.

## Structural integrity checks

Apply these to every LSD file regardless of the iteration number.

### sp2 count parity (`CRITICAL`)

Prevents: each double bond joins two sp2 atoms, so an odd count leaves LSD with no solution.

Count all atoms with hybridisation 2 (the second number in MULT is 2). The count is even. If it is
odd: flag `CRITICAL` with the list of atoms that are sp2. Reported as `sp2-parity`.

### H budget balance (`CRITICAL`)

Prevents: LSD must place every hydrogen of the formula; a mismatch gives no solution.

Sum the hydrogen counts of all MULT lines (the last number), including heteroatom H (`O 3 1` = 1 H,
`N 3 1` = 1 H), and compare the sum with the H count of the molecular formula. If they differ: flag
`CRITICAL` with both counts. Hint: check whether a heteroatom OH or NH is missing. Reported as
`h-budget`; it needs the formula, so pass `--formula`.

### Correlation order (`WARNING`)

Prevents: nothing for LSD, which accepts either order; the check keeps the files uniform for
review, so it never blocks the run.

Reported as `correlation-order`. If the first HMBC line comes before the last HSQC line: flag
`WARNING`.

### One HSQC line per atom (`CRITICAL`)

Prevents: a second `HSQC X X` for the same atom aborts the run (`error 234`). Reported as
`hsqc-unique`.

### HMBC reference validity (`CRITICAL`)

Prevents: a reference to an undefined atom or a proton without its own HSQC declaration aborts the
solver outright (`exit 255, error 250`), so run this check before release, not after a failed
solve.

Every HMBC correlation references atoms defined by MULT, and every proton it references is defined
by HSQC. This includes exchangeable OH/NH protons, where the H-side index is a heteroatom, not a
carbon: `HSQC 17 17` on a hydroxyl oxygen is legal and required. The H-side is always the last
field, so grouped C-side forms such as `HMBC (5 6) 10` are handled correctly. Reported as
`hmbc-atoms-defined` (atoms defined by MULT) and `hmbc-h-declared` (protons declared by HSQC).

### Badlist completeness (`WARNING`)

Prevents: filters that are missing in a later iteration readmit strained rings (see the ring
exclusion check).

For natural products, expect `DEFF F1 "ring3"`, `DEFF F2 "ring4"` and one FEXP line: at least two
DEFF filter lines. If not: flag `WARNING`. A `DEFF NOT` line is `CRITICAL`. Reported as
`ring-exclusion`, the same check as above.

### Ranking prerequisites (`WARNING`)

Prevents: the atom-by-atom ranking (`ailsa lsd rank --assigned`) judges a right structure by an
arbitrary atom assignment when LSD keeps only one assignment per structure.

Two things are needed in every file:
- `DUPL 1` (and `MAXS 20000`) present once.
- every carbon's MULT comment starts with its measured 13C shift.

If either fails: flag `WARNING` ("atom-by-atom ranking prerequisites missing"). Reported as
`ranking-prerequisites`.

### ELIM usage (`WARNING`)

Prevents: ELIM hides a wrong line instead of exposing it, and some line forms are immune to it.
Reported as `elim-usage`, which also covers the explicit-bond-range HMBC and plain equivalence
COSY sub-checks of the inventory validation.

- ELIM is expected after all HMBC lines are added and 0 plausible solutions remain.
- ELIM present in iteration 1 before all HMBC lines are added: flag `WARNING` ("ELIM should only
  be added after all HMBC are included and 0 plausible solutions remain").
- The command also warns on a large ELIM N; no run or measurement singles out a ceiling, so judge
  N from the run's own history of attempts and give the reason in the verdict.

### Path lengths (`CRITICAL`, budget part `WARNING`)

Prevents: a line that says one thing to the reader and another to LSD. Measured with LSD 3.5.3;
the manual does not describe the first and the last point.

- An HMBC range above 3 bonds (`HMBC X Y 2 4`, or open `2 0`) counts only up to 3 bonds unless
  an ELIM with at least one exception is present (`ELIM 0 b` counts as none). The 4J it is
  meant to allow is silently refused, and a structure that needs it is excluded. On one
  benchmark dataset this removed the true structure: no solution without ELIM, the truth among
  22 candidates with it.
- An exact path length of 4 or more (`HMBC X Y 4`) without such an ELIM stops LSD (error 293).
- A path length above the ELIM bond limit (`HMBC X Y 2 5` with `ELIM 1 4`) stops LSD (error 257).
- With an ELIM exception, an HMBC range met beyond 3 bonds uses up one exception, and so does each
  COSY met beyond 4 bonds; LSD counts them per atom pair (`HMBC 1 4 2 4` and `HMBC 4 1 2 4` are one
  pair, ranges on two pairs need `ELIM 2 b`). A structure that needs more of them than ELIM allows
  is excluded.

Reported as `path-lengths` (`CRITICAL`) and `elim-budget` (`WARNING`). The fix for HMBC is the
plain line `HMBC X Y`; ELIM escalation handles real 4J correlations.

### Fragment file existence (`CRITICAL`)

Prevents: a DEFF line that names a missing fragment file aborts or silently drops the goodlist.
Reported as `fragment-files`.

This applies when the LSD file contains a `DEFF F3` (or higher) line, the goodlist fragment
reference. The ring filters `DEFF F1 "ring3"` and `DEFF F2 "ring4"` are copied into the directory
by `ailsa lsd run` and are not checked here.
1. Extract the file name from between the double quotes of the DEFF line.
2. Check that the file exists in the same directory as compound.lsd.
3. If the file is missing: flag `CRITICAL` -- "DEFF references fragment file '<filename>' but file
   does not exist in <iteration_dir>/".
4. If the file exists: check that it contains SSTR commands (a basic sanity check).

If there is no `DEFF F3` (or higher) line, check the inventory's `deff_fexp.status`:
- "applied": flag `CRITICAL` -- "Inventory claims fragment applied but no fragment DEFF command
  found in LSD file".
- "discarded", "none" or null: OK (no fragment expected).

### Single filter expression (`CRITICAL`)

Prevents: a second FEXP line aborts LSD (`error 402`), and a defined filter missing from the
expression is inactive. Reported as `filter-expression`.

A file without any DEFF line needs no FEXP line; DEFF lines without an FEXP line are `CRITICAL`
(the filters are inactive). If a fragment `DEFF F3` (or higher) is present:
1. There is exactly one FEXP line. Two FEXP lines (for example `FEXP "F3"` next to
   `FEXP "NOT F1 AND NOT F2"`): flag `CRITICAL` -- merge into `FEXP "F3 AND NOT F1 AND NOT F2"`.
2. The FEXP line names every defined filter: F3 (or the fragment's Fn) as well as
   `NOT F1 AND NOT F2`. A missing one is inactive: flag `CRITICAL`.

Where the DEFF and FEXP lines stand in the file does not matter: LSD reads them anywhere before
EXIT.

### Aromatic ring expectation (`WARNING`, after ranking)

Judgement: the DA evaluates this.

Prevents: a plausible-looking solution set without an aromatic ring that the shifts call for is
accepted, when the cause is usually a 4J correlation that should be removed.

This applies when the NMR chemist's `[SETUP-COMPLETE]` message reports "aromatic ring expected"
(at least 4 carbons in 110-160 ppm) and ranking results are available for this compound, from the
current or a previous iteration. To see whether the chemist flagged an aromatic expectation, read
the generated progress log (run `ailsa run render`; it prints the path) and look for the
`Aromatic expectation:` field in the setup note.

Check whether the `ailsa lsd rank --format json` output has any solution with
`has_aromatic_ring: true`, or whether its `warnings` array contains an aromatic mismatch message.
If an aromatic ring is expected and all solutions are non-aromatic: flag `WARNING` -- the solution
analyst should flag it for 4J HMBC removal.

The solution analyst is the primary responder, through its aromatic ring verification. The check
stays a `WARNING` and does not block the solver run: it is a post-ranking observation, so it
does not apply in iteration 1 before any ranking has occurred.
