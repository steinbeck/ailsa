#!/bin/bash
#SBATCH --account=fsu-users
#SBATCH --partition=standard
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=08:00:00
#SBATCH --job-name=sp-merge
#
# Merge job for the shiftpred array (draco_predict_coconut.sbatch). Submit it with
#   sbatch --parsable --dependency=afterok:<array job id> --output=... --export=ALL this-file
# so that it starts only after every array task succeeded.
# Required environment: AILSA_SP_DIR (work directory; bin/build_shift_sdf.py lives there),
# STRUCTURE_SOURCE (provenance text for the structure source), SOURCE (source SDF), SOURCE_SHA256, PARTS_PREFIX (OUT_PREFIX of the array), NPARTS, OUT_DIR.
# Export these variables in the shell and submit with plain --export=ALL: Slurm splits an
# --export=ALL,NAME=value list at commas, and the STRUCTURE_SOURCE text contains commas.
# coconut_structure_source is written twice into the database: by import-coconut (from
# db-provenance.json) and by import-shiftpred (from this merge's provenance), the last one
# wins. Pass the coconut_structure_source text of db-provenance.json as STRUCTURE_SOURCE.
# The array tasks write PARTS_PREFIX.part<I>.models.sha256; with --require-measured the merge
# fails unless every part measured the support and conformal files it records.
# Appends "MERGE exit=<code> <UTC time>" to $AILSA_SP_DIR/STATUS, also on failure.
set -euo pipefail

AILSA_SP_DIR="${AILSA_SP_DIR:-${AILSA_1081_DIR:-}}"
export AILSA_SP_DIR

for v in AILSA_SP_DIR STRUCTURE_SOURCE SOURCE SOURCE_SHA256 PARTS_PREFIX NPARTS OUT_DIR; do
  if [ -z "${!v:-}" ]; then
    echo "ERROR: environment variable $v is not set" >&2
    exit 2
  fi
done

trap 'rc=$?; echo "MERGE exit=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$AILSA_SP_DIR/STATUS"' EXIT

mkdir -p "$OUT_DIR"

"$AILSA_SP_DIR/spenv/bin/python" "$AILSA_SP_DIR/bin/build_shift_sdf.py" \
  --source "$SOURCE" \
  --source-sha256 "$SOURCE_SHA256" \
  --structure-source "$STRUCTURE_SOURCE" \
  --require-source-props \
  --parts-prefix "$PARTS_PREFIX" \
  --nparts "$NPARTS" \
  --out-sdf "$OUT_DIR/coconut_shiftpred.sdf.gz" \
  --out-skipped "$OUT_DIR/skipped.tsv" \
  --report "$OUT_DIR/merge-report.json" \
  --provenance "$OUT_DIR/provenance.json" \
  --expect-version 1.2.0 \
  --expect-tier accurate \
  --expect-sha256 accurate/model.pt=421b0cd8bfc7bf66f63dc845c5f91f0e52449d23dc100c27a47ee91110ec59d7 \
  --expect-sha256 accurate/support.spft=2e112a721eed0ddf6afb967246acbb23c9d1c03eed54108c26bf429b9c7a6339 \
  --expect-sha256 accurate/conformal.json=09ea02019efb5ef17a1b8b0623a751ef542ba35131789b40f7cc9afe32036445 \
  --require-measured \
  --shiftpred-commit 66dcb4a9f595e3274f8a33672dc404dfc4ec213f

(cd "$OUT_DIR" && sha256sum coconut_shiftpred.sdf.gz skipped.tsv merge-report.json provenance.json > SHA256SUMS)
