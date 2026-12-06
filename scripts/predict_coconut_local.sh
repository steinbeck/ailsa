#!/bin/bash
# Run the per-part shiftpred prediction job on a host without Slurm.
#
# Runs scripts/draco_predict_coconut.sbatch as plain bash, once per part, with SLURM_ARRAY_TASK_ID
# set to the part number, so the same job file serves Slurm and a plain host. Bounded parallelism
# through xargs -P, each part under nice, one thread per process.
#
# Required environment: AILSA_SP_DIR (work directory with spenv/ and shiftpred-v1.2.0/),
#   INPUT (.smi or SDF), OUT_PREFIX (prefix of the part files), NPARTS, JOBS (parallel parts).
# Optional: PARTS (space-separated part numbers; default 0..NPARTS-1; use it to retry parts),
#   SBATCH_FILE (default: draco_predict_coconut.sbatch next to this script).
#
# Per part: ${OUT_PREFIX}.part<i>.exit holds the exit code; the log is $AILSA_SP_DIR/logs/pred_<i>.out.
# At the end one line "PREDICT exit=<0|1> parts=<n> failed=<list> <UTC>" is appended to
# $AILSA_SP_DIR/STATUS and the script exits with that code. It never deletes anything.
#
# The part list is piped into xargs and every child reads its stdin from /dev/null, so a child
# cannot swallow the list and the batch moves past the first part.
set -uo pipefail

for v in AILSA_SP_DIR INPUT OUT_PREFIX NPARTS JOBS; do
  if [ -z "${!v:-}" ]; then
    echo "ERROR: environment variable $v is not set" >&2
    exit 2
  fi
done

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SBATCH_FILE="${SBATCH_FILE:-$HERE/draco_predict_coconut.sbatch}"
PARTS="${PARTS:-$(seq 0 $((NPARTS - 1)) | tr '\n' ' ')}"

mkdir -p "$AILSA_SP_DIR/logs"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export AILSA_SP_DIR INPUT OUT_PREFIX NPARTS SBATCH_FILE

run_part() {
  local i="$1" rc
  SLURM_ARRAY_TASK_ID="$i" nice -n 10 bash "$SBATCH_FILE" \
    > "$AILSA_SP_DIR/logs/pred_${i}.out" 2>&1 < /dev/null
  rc=$?
  echo "$rc" > "${OUT_PREFIX}.part${i}.exit"
}
export -f run_part

# shellcheck disable=SC2086
printf '%s\n' $PARTS | xargs -P "$JOBS" -I{} bash -c 'run_part {}'

n=0
failed=""
for i in $PARTS; do
  n=$((n + 1))
  rc="$(cat "${OUT_PREFIX}.part${i}.exit" 2>/dev/null || echo 1)"
  if [ "$rc" != "0" ]; then
    failed="${failed:+$failed,}$i"
  fi
done
code=0
[ -n "$failed" ] && code=1
echo "PREDICT exit=$code parts=$n failed=${failed:--} $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$AILSA_SP_DIR/STATUS"
exit "$code"
