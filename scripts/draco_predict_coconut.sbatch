#!/bin/bash
#SBATCH --account=fsu-users
#SBATCH --partition=short
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:45:00
#SBATCH --job-name=sp-coconut
#
# Slurm array job: shiftpred predict_bulk.py, accurate tier, one part per array task.
# Array range and log paths come from the sbatch command line, e.g.
#   sbatch --parsable --array=0-39%20 --output=$AILSA_1081_DIR/logs/pred_%A_%a.out \
#     --export=ALL,AILSA_1081_DIR=...,INPUT=...,OUT_PREFIX=... draco_predict_coconut.sbatch
# Required environment: AILSA_1081_DIR (work directory with spenv/ and shiftpred-v1.2.0/),
# INPUT (source SDF), OUT_PREFIX (prefix of the part files).
set -euo pipefail

for v in AILSA_1081_DIR INPUT OUT_PREFIX; do
  if [ -z "${!v:-}" ]; then
    echo "ERROR: environment variable $v is not set" >&2
    exit 2
  fi
done

export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

"$AILSA_1081_DIR/spenv/bin/python" "$AILSA_1081_DIR/shiftpred-v1.2.0/scripts/predict_bulk.py" \
  "$INPUT" "$OUT_PREFIX" --tier accurate --id-field SMILES_ID --threads 1
