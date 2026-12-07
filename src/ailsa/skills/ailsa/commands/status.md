---
description: "Check ailsa environment readiness. Use when: is ailsa installed, check setup, verify environment, is LSD available, database status"
allowed-tools:
  - Bash
---

<objective>
Report the readiness of the ailsa environment by checking every capability a CASE run needs.

Present a clear status summary showing what is ready and what needs action.
</objective>

<process>

<step name="run_check">
Run `ailsa check --require-accurate --format json` via Bash. The accurate shift tier is the
ranking a CASE run relies on; without it the ranking would silently differ, so its absence counts
as not ready. It returns `ok`, `exit_code` and a `checks` array whose
entries carry `id`, `required`, `status`, `detail` and `fix`. Exit code 0 means ready, 1 means a
required capability is missing, 2 means a probe itself failed.

If the shell reports `command not found` (exit 127), the `ailsa` CLI itself is missing and there is
no JSON to report from: skip the report and stop with "Not ready: the `ailsa` command was not found. Install
the ailsa package and put `ailsa` on PATH, then run this check again."
</step>

<step name="report">
Present a status summary with one row per entry of `checks`:

```
# ailsa Environment Status

| Check | Status | Details |
|-------|--------|---------|
| <id>  | OK/WARN/FAIL | <detail> |
```

Below the table, list the `fix` of every check that failed or warned.

Then end with one line:

- exit 0: "Environment is ready for structure elucidation."
- exit 1: "Not ready: fix the items above."
- exit 2: "The check itself failed: <detail>", where <detail> is the `detail` of every check whose
  status is fail. It is in the JSON on stdout, not on stderr; use stderr only if no JSON was printed.
</step>

</process>
