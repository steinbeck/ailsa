# Run viewer: data contract (generic, built from an AILSA run record)

`build_record.py <run_dir> <dataset_dir> -o index.html` writes `data.json` with the fields below and
assembles the page. `app.js` / `live.js` read ONLY these fields; nothing run-specific is hard-coded
in the JS. Any field marked "may be empty/null" must render gracefully ("not recorded in this run").

Fields marked NEW were added to the original prototype's data shape.

## run (object)
- `label` str — e.g. "MYDATA · run of 15 Dec 2026"
- `date_label` str NEW — "15 Dec 2026"
- `formula` str "C15H26O2"; `formula_html` str NEW "C<sub>15</sub>H<sub>26</sub>O<sub>2</sub>"
- `formula_source` str — "supplied with the request" etc.
- `start`, `end`, `declared` ISO UTC str; `duration_s` int
- `mode` str — one sentence on how the run ran (team route, blind or not)
- `models` {role: model id}
- `lsd_local` str — LSD version
- `spectra_txt` str NEW — "¹H, ¹³C, COSY, HSQC, HMBC"
- `dataset` str NEW — dataset label ("MYDATA")
- `data_note` str|null NEW — e.g. "public: <source>, <licence>"; null if unknown
- `strip` str NEW — text for the prototype strip under the top bar (plain text)
- `blind` bool NEW
- `confidence` "high"|"medium"|"low"|null NEW — the agents' declared confidence
- `outcome` str NEW ("proposal", …); `termination_reason` str NEW
- `n_carbons` int NEW; `hetero` [{atom, element, h}] NEW — LSD atoms that are not carbon

## structures
- `A` chosen candidate; `B` closest alternative (rank 2) or **null**. Shape as before:
  `{smiles, inchikey, formula, rings[], plain{svg,coords,w,h,stereo}, numbered{…}, origin{iteration, solution}, molblock}`.
  `coords` are indexed by **LSD atom number − 1** (atoms are re-ordered to LSD numbering), so
  `coords[n-1]` is LSD atom n for both A and B. `origin.iteration` is a solver-run label ("it07").

## ranking
- `A` {mae, within (str "13/15"), max, posterior, nearest:null}
- `B` {mae, within, max, posterior, worst} or **null**
- `cross` [{rank, smiles, mae, posterior, within, name:""}] — all candidates of the final ranking
- `method` str, `predictor` str NEW, `ranking_id` str NEW

## atoms (carbons only, LSD numbering 1..n_carbons)
`{atom, shift_ppm, multiplicity, type, h, evidence, conf{resolution,prediction,correlations,overall}, obs, predA, errA, predB, errB, support}`
- `conf` values may be null; `predB/errB` null when B is null; `support` NEW str ("ok"/"low support"/…)

## ledger (correlations encoded in the solver inputs, all rounds)
`{key, kind ("HMBC"|"COSY"), a, b, ga[], gb[], aA, aB, line, comment, added, removed, njA, njB, c_ppm, h_ppm}`
- `added`/`removed` are **round numbers** (int); `removed` null if still in the final input
- `njB`, `aB` null when B is null

## key_correlations NEW [{key, decisive, flip}]
Computed: correlations of the final input that separate A from B (`njA ≤ 3`, `njB ≥ 4`) are
`decisive`; plus up to 5 others that are spread over the structure. May be empty.

## decisive NEW [{kind, a, b}] — same decisive ones, for `isDecisive()`.

## curated_hmbc, hsqc_peaks, hsqc_impurity, c13_excluded, h1_integrals, cosy_pairs
Same shapes as before. **Any of them may be empty arrays.** For record runs:
`hsqc_peaks` from the HSQC lines + MULT comments; `curated_hmbc` = the HMBC correlations of the
final input with their ppm (status "encoded"), plus earlier-round ones ("removed");
`cosy_pairs` from COSY lines; the others usually empty.

## iterations (solver runs, in order) and rounds
`iterations`: `{it (1-based index), id ("it07"), round (int), family ("F1"|null), title, hmbc, cosy, count, distinct, outcome ("solutions"|"limit_reached"|"no_solution"|"timeout"|"failed"), lsd, start, end, duration_s, solve_s, validation_s}`
`rounds` NEW: `[{round, runs: [ids], all_runs: [ids], count, capped (bool), outcome}]` — `runs` holds
the last run of each multiplicity family of the round (a repeated run of the same input counts
once); `count` sums those runs, 20000 per capped run. Repeated runs carry `repeat` (2, 3, …) in
`iterations`.
— the narrowing chart and the chemist steps use **rounds**, not single runs.

## phases [{phase, agent, start_utc, end_utc, duration_s}]
## loo [] (empty)
## lsd_rounds {label: [lines]} — the non-comment lines of the final solver inputs (labels like "it07 · round 3 F1")

## spectra, picks — same encoding as before
Keys present depend on the dataset: `h1`, `c13`, `dept135`, `dept90`, `hsqc`, `hmbc`, `cosy`,
`noesy`, `roesy` (only those that exist). `picks` may lack any key. An APT (or JMOD) experiment
fills `c13` and carries `signed: true` (drawn with the baseline in the middle, like DEPT-135).
Experiments with only raw data (FID/SER) are processed with `ailsa.case.rawproc`, the same code
AILSA uses; the experiment's `proc` text says so. A round whose counted run stopped at the solver's
time limit has `outcome: "timeout"` (count unknown), never "no_solution".

## experiments NEW {key: {name, meta, proc, use}} — the Spectra list, in display order (only keys present in `spectra`)

## text NEW (all plain text, already in English; the JS escapes it)
- `headline` — one-line description of the proposal (computed from the structure: rings, C=C, O groups)
- `lede` — one or two sentences
- `structure_label` — aria label for the drawing
- `how_sure` — paragraph on the agents' confidence and the ¹³C fit
- `ruled_out` — paragraph about B (empty string if B null)
- `open` [str], `next_steps` [str], `caveats` [str] — from the agents' declaration
- `name_line` — what is known about the name (blind: "hidden in blind mode" etc.)
- `stereo_line`, `rings_line`, `search_line`, `margin_line`, `reasons_atoms`, `reasons_narrowing`
- `track_record` — comparison sentence or empty

## assumptions NEW [{what, basis, kind}] — the "What this result depends on" register (from the LSD input: BOND lines, ring filters, grouped correlations, ELIM, multiplicity families, missing edited HSQC/DEPT)

## checks NEW [{t, who, check, verdict, detail}] — validator and gate results from the event log

## story [{t, from, to?, kind, round, headline?, chem, expert}] — built from the event log
`from`/`to` are roles: "coordinator", "nmr-chemist", "lsd-engineer", "solution-analyst",
"devils-advocate", "solver", "user". `kind`: "start"|"request"|"report"|"message"|"solver"|"gate"|"ranking"|"declare"|"end".

## team NEW {agents: [{role, id, model, spawned, msgs_out, msgs_in}], messages: int, direct: int}
`direct` = messages between two specialists without the coordinator.

## provenance NEW {run_id, host, lsd_version, lsd_sha256, skill_version, ailsa_version, dataset_fingerprint, events, hooks (bool), record_schema}
