#!/bin/bash
#SBATCH --account=fsu-users
#SBATCH --partition=short
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:45:00
#SBATCH --job-name=sp-coconut
#
# Slurm array job: shiftpred predict_bulk.py, accurate tier, one part per array task.
# SMILES route for .smi inputs (token 1 SMILES, token 2 id); the SDF route (--id-field
# SMILES_ID) is kept for .sdf/.sdf.gz inputs. The file also runs outside Slurm through
# scripts/predict_coconut_local.sh (plain bash, SLURM_ARRAY_TASK_ID set per part).
# The old variable name AILSA_1081_DIR is still accepted when AILSA_SP_DIR is unset.
# The array task id IS the part number and NPARTS is fixed, so the array must run 0..NPARTS-1:
#   sbatch --parsable --array=0-39%20 --output=$AILSA_SP_DIR/logs/pred_%A_%a.out \
#     --export=ALL,AILSA_SP_DIR=...,INPUT=...,OUT_PREFIX=...,NPARTS=40 draco_predict_coconut.sbatch
# Retry one failed part with the same NPARTS and only its id, e.g. --array=17: it rewrites part 17
# and nothing else. (Without explicit --part/--nparts, predict_bulk would derive them from the
# array, and a lone --array=17 would run as part 0 of 1 and overwrite part 0.)
# Required environment: AILSA_SP_DIR (work directory with spenv/ and shiftpred-v1.2.0/),
# INPUT (source .smi or SDF), OUT_PREFIX (prefix of the part files), NPARTS (number of parts).
set -euo pipefail

AILSA_SP_DIR="${AILSA_SP_DIR:-${AILSA_1081_DIR:-}}"
export AILSA_SP_DIR

for v in AILSA_SP_DIR INPUT OUT_PREFIX NPARTS SLURM_ARRAY_TASK_ID; do
  if [ -z "${!v:-}" ]; then
    echo "ERROR: environment variable $v is not set (submit as an array job)" >&2
    exit 2
  fi
done
if ! [ "$SLURM_ARRAY_TASK_ID" -ge 0 ] 2>/dev/null || ! [ "$SLURM_ARRAY_TASK_ID" -lt "$NPARTS" ]; then
  echo "ERROR: array task id $SLURM_ARRAY_TASK_ID is not a part number 0..$((NPARTS - 1))" >&2
  exit 2
fi

export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

# Hash every model file of the shiftpred this task imports, for the merge to verify against
# the expected checksums (build_shift_sdf.py reads OUT_PREFIX.part<I>.models.sha256).
"$AILSA_SP_DIR/spenv/bin/python" -I -c '
import hashlib, os, sys
import shiftpred
root = shiftpred.MODEL_DIR
rows = []
for d, _, files in os.walk(root):
    for f in files:
        p = os.path.join(d, f)
        with open(p, "rb") as fh:
            rows.append((os.path.relpath(p, root), hashlib.sha256(fh.read()).hexdigest()))
with open(sys.argv[1], "w") as out:
    for rel, digest in sorted(rows):
        out.write(f"{digest}  {rel}\n")
' "${OUT_PREFIX}.part${SLURM_ARRAY_TASK_ID}.models.sha256"

EXTRA=()
case "$INPUT" in
  *.sdf|*.sdf.gz) EXTRA=(--id-field SMILES_ID) ;;
esac

"$AILSA_SP_DIR/spenv/bin/python" "$AILSA_SP_DIR/shiftpred-v1.2.0/scripts/predict_bulk.py" \
  "$INPUT" "$OUT_PREFIX" --tier accurate ${EXTRA[@]+"${EXTRA[@]}"} --threads 1 \
  --part "$SLURM_ARRAY_TASK_ID" --nparts "$NPARTS"
