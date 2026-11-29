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
Run `ailsa check --format json` via Bash. It returns `ok`, `exit_code` and a `checks` array whose
entries carry `id`, `required`, `status`, `detail` and `fix`. Exit code 0 means ready, 1 means a
required capability is missing, 2 means a probe itself failed.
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
- exit 2: "The check itself failed: <stderr>"
</step>

</process>
