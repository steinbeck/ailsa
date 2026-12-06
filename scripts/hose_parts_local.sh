#!/bin/bash
# Run the per-part generate-hose-stats jobs on a host without Slurm.
#
# One generator run per line of a task list "<sdf> <db> <all|ok>" (hose_stats variant per part),
# bounded parallelism through xargs -P, each run under nice, one thread per process. The same task
# list is read by `merge_hose_stats.py check-runs` (naming: <db without .db>.exit / .log / .out).
#
# Required environment: TASKS (task list file), JOBS (parallel parts), AILSA_BIN (path to the
#   `ailsa` executable of the venv to use), STATUS_FILE (file that gets one line appended), LABEL.
#
# Per part: <base>.exit holds the exit code (3 = the part DB already existed and was left
# untouched), <base>.log the generator log, <base>.out its console output. At the end one line
# "HOSEPARTS-<LABEL> exit=<0|1> ok=<n> failed=<m> <UTC>" is appended to STATUS_FILE and the script
# exits with that code. Inputs must be plain .sdf files (RDKit reads 0 molecules from a .gz path).
# It never deletes anything.
#
# The task list is piped into xargs and every child reads its stdin from /dev/null, so a child
# cannot swallow the list and the batch moves past the first part.
set -uo pipefail

for v in TASKS JOBS AILSA_BIN STATUS_FILE LABEL; do
  if [ -z "${!v:-}" ]; then
    echo "ERROR: environment variable $v is not set" >&2
    exit 2
  fi
done
if [ ! -f "$TASKS" ]; then
  echo "ERROR: task list not found: $TASKS" >&2
  exit 2
fi

export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export AILSA_BIN

run_part() {
  local sdf="$1" db="$2" variant="$3" base rc
  base="${db%.db}"
  mkdir -p "$(dirname "$db")"
  if [ -e "$db" ]; then
    echo "refusing: $db exists" > "$base.out"
    echo 3 > "$base.exit"
    return 3
  fi
  nice -n 10 "$AILSA_BIN" database generate-hose-stats --db "$db" --sdf "$sdf" \
    --shift-source shiftpred --status-filter "$variant" --fresh --chunk-size 10000 \
    --log-file "$base.log" < /dev/null > "$base.out" 2>&1
  rc=$?
  echo "$rc" > "$base.exit"
  return "$rc"
}
export -f run_part

# Task lines: blank lines and '#' comments are skipped; every other line must have exactly three
# fields (checked first, so xargs -n 3 cannot shift fields from one line into the next).
task_lines() {
  grep -v -e '^[[:space:]]*$' -e '^[[:space:]]*#' "$TASKS"
}
bad="$(task_lines | awk 'NF != 3 { print NR": "$0 }')"
if [ -n "$bad" ]; then
  echo "ERROR: task lines need exactly three fields (<sdf> <db> <all|ok>):" >&2
  echo "$bad" >&2
  exit 2
fi

task_lines | xargs -P "$JOBS" -n 3 bash -c 'run_part "$@" < /dev/null' _

ok=0
failed=0
while read -r sdf db variant <&3; do
  case "${sdf:-}" in '#'*) continue ;; esac
  [ -n "${db:-}" ] || continue
  code="$(cat "${db%.db}.exit" 2> /dev/null || echo missing)"
  if [ "$code" = "0" ]; then ok=$((ok + 1)); else failed=$((failed + 1)); fi
done 3< "$TASKS"

rc=0
[ "$failed" -eq 0 ] || rc=1
echo "HOSEPARTS-$LABEL exit=$rc ok=$ok failed=$failed $(date -u +%FT%TZ)" >> "$STATUS_FILE"
exit "$rc"
