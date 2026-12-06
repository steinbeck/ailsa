#!/usr/bin/env python3
"""Export the derived shiftpred shift SDF as the flat tables of the standalone dataset.

Input is the derived SDF written by ``scripts/build_shift_sdf.py`` (COCONUT structures and
predicted 13C shifts only; no measured data, nothing identity-bearing beyond the public
COCONUT identifiers). Output directory (must not exist) holds

  <basename>-nmredata.sdf.gz   the derived SDF (NMReDATA tags), gzip
  <basename>.tsv.gz            one row per predicted carbon
  <basename>.parquet           the same rows as Parquet (pyarrow required)
  <basename>-skipped.tsv       records the predictor skipped, with reason (if given)
  coconut-removed-entries-2026-12.tsv.gz, coconut-removal-manifest-2026-12.json,
  coconut-removal-counts-2026-12.json
                               the removal list of the structure release (optional; copied
                               byte-identical, listed in MANIFEST.json under "removal")
  MANIFEST.json                counts, versions, provenance, conventions
  SHA256SUMS, MD5SUMS          checksums of every other file (Zenodo shows md5)

Columns: coconut_id, inchikey, smiles, atom_index, shift, sigma, status, support, h_count.
``atom_index`` is the 1-based atom number of the molfile block of that record. MANIFEST.json
counts the records flagged MOLBLOCK_STEREO_DIFFERS = 1 (the 2D molblock lost or changed the
stereo of the record's INCHIKEY and SMILES).

Runs on the compute host in a throwaway venv with pyarrow; the records are streamed, so
memory stays constant (Parquet is written in row groups). Stdlib otherwise.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

COLUMNS = [
    "coconut_id",
    "inchikey",
    "smiles",
    "atom_index",
    "shift",
    "sigma",
    "status",
    "support",
    "h_count",
]
ROW_GROUP_ROWS = 500_000


def _open_text(path: Path):
    return gzip.open(path, "rt", encoding="utf-8") if str(path).endswith(".gz") else open(
        path, encoding="utf-8"
    )


def _props(lines: list[str]) -> dict[str, str]:
    props: dict[str, str] = {}
    start = next((i for i, ln in enumerate(lines) if ln.startswith("M  END")), None)
    if start is None:
        return props
    i = start + 1
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("> <") and ">" in ln[3:]:
            key = ln[3 : ln.index(">", 3)]
            i += 1
            vals = []
            while i < len(lines) and lines[i].strip() != "":
                vals.append(lines[i])
                i += 1
            props[key] = "\n".join(vals)
        i += 1
    return props


def iter_records(path: Path) -> Iterator[dict[str, str]]:
    """Yield the property dict of each record of the derived SDF."""
    buf: list[str] = []
    with _open_text(path) as fh:
        for raw in fh:
            line = raw.rstrip("\n").rstrip("\r")
            if line.startswith("$$$$"):
                if buf:
                    yield _props(buf)
                buf = []
            else:
                buf.append(line)
    if any(ln.strip() for ln in buf):
        yield _props(buf)


def iter_rows(path: Path) -> Iterator[tuple]:
    """Yield one tuple per predicted carbon, in COLUMNS order."""
    for p in iter_records(path):
        name = p.get("COCONUT_ID", "").strip()
        atoms = p.get("SHIFTPRED_ATOMS", "").split(";") if p.get("SHIFTPRED_ATOMS") else []
        n = len(atoms)

        def col(key: str, n: int = n, p: dict[str, str] = p, name: str = name) -> list[str]:
            vals = p.get(key, "").split(";") if p.get(key) else []
            if len(vals) != n:
                raise SystemExit(f"record {name}: {key} has {len(vals)} entries, expected {n}")
            return vals

        shifts, sigma, status = col("SHIFTPRED_SHIFTS"), col("SHIFTPRED_SIGMA"), col(
            "SHIFTPRED_STATUS"
        )
        support, hcount = col("SHIFTPRED_SUPPORT"), col("CARBON_H_COUNT")
        for k in range(n):
            yield (
                name,
                p.get("INCHIKEY", ""),
                p.get("SMILES", ""),
                int(atoms[k]),
                float(shifts[k]),
                float(sigma[k]) if sigma[k].strip() else None,
                status[k],
                int(support[k]) if support[k].strip() else None,
                int(hcount[k]) if hcount[k].strip() else None,
            )


def _fmt(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def _digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_parquet(sdf: Path, out: Path) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema = pa.schema(
        [
            ("coconut_id", pa.string()),
            ("inchikey", pa.string()),
            ("smiles", pa.string()),
            ("atom_index", pa.int32()),
            ("shift", pa.float32()),
            ("sigma", pa.float32()),
            ("status", pa.string()),
            ("support", pa.int32()),
            ("h_count", pa.int32()),
        ]
    )
    writer = pq.ParquetWriter(str(out), schema, compression="zstd")
    try:
        batch: list[tuple] = []

        def flush() -> None:
            if not batch:
                return
            cols = list(zip(*batch, strict=True))
            writer.write_table(
                pa.Table.from_arrays(
                    [pa.array(c, type=f.type) for c, f in zip(cols, schema, strict=True)],
                    schema=schema,
                )
            )
            batch.clear()

        for row in iter_rows(sdf):
            batch.append(row)
            if len(batch) >= ROW_GROUP_ROWS:
                flush()
        flush()
    finally:
        writer.close()


def _pyarrow_available() -> bool:
    try:
        import pyarrow  # noqa: F401
    except ImportError:
        return False
    return True


def _is_gzip(path: Path) -> bool:
    with open(path, "rb") as fh:
        return fh.read(2) == b"\x1f\x8b"


def _compression_mismatch(args: argparse.Namespace) -> str | None:
    """Inputs whose gzip-ness disagrees with the name they are read or copied under."""
    sdf = Path(args.derived_sdf)
    if _is_gzip(sdf) != str(sdf).endswith(".gz"):
        return f"{sdf}: the name and the content disagree about gzip compression"
    if args.removed and _is_gzip(Path(args.removed)) != args.removed_name.endswith(".gz"):
        return (f"{args.removed}: compression does not match the output name "
                f"{args.removed_name}; compress it or choose another --removed-name")
    return None


def export(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if out.exists():
        print(f"error: output directory {out} exists; refusing to overwrite", file=sys.stderr)
        return 1
    mismatch = _compression_mismatch(args)
    if mismatch:  # checked before anything is written
        print(f"error: {mismatch}", file=sys.stderr)
        return 1
    if not _pyarrow_available():
        print(
            "error: pyarrow is required (Parquet is a required output format). "
            "Fix: python -m venv V && V/bin/pip install pyarrow, then rerun with V/bin/python.",
            file=sys.stderr,
        )
        return 2

    sdf = Path(args.derived_sdf)
    out.mkdir(parents=True)
    base = args.basename

    sdf_out = out / f"{base}-nmredata.sdf.gz"
    if str(sdf).endswith(".gz"):
        shutil.copyfile(sdf, sdf_out)
    else:
        with open(sdf, "rb") as src, gzip.open(sdf_out, "wb") as dst:
            shutil.copyfileobj(src, dst)

    tsv = out / f"{base}.tsv.gz"
    records_seen: set[str] = set()
    carbon_rows = 0
    by_status: dict[str, int] = {}
    versions: dict[str, str] = {}
    with gzip.open(tsv, "wt", encoding="utf-8", newline="") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for row in iter_rows(sdf):
            fh.write("\t".join(_fmt(v) for v in row) + "\n")
            carbon_rows += 1
            by_status[row[6]] = by_status.get(row[6], 0) + 1
            records_seen.add(row[0])
    n_records = 0
    stereo_differs = 0
    for p in iter_records(sdf):
        n_records += 1
        if p.get("MOLBLOCK_STEREO_DIFFERS", "").strip() == "1":
            stereo_differs += 1
        if not versions:
            versions = {
                "shiftpred_version": p.get("SHIFTPRED_VERSION", ""),
                "shiftpred_tier": p.get("SHIFTPRED_TIER", ""),
            }

    _write_parquet(sdf, out / f"{base}.parquet")

    skipped_count = None
    if args.merge_report:
        skipped_count = json.loads(Path(args.merge_report).read_text()).get("records_skipped")
    if args.skipped:
        shutil.copyfile(args.skipped, out / f"{base}-skipped.tsv")
        if skipped_count is None:
            with open(args.skipped, encoding="utf-8") as fh:
                skipped_count = max(sum(1 for _ in fh) - 1, 0)

    removal: dict[str, dict] = {}
    for key, src, name in (
        ("removed_entries", args.removed, args.removed_name),
        ("manifest", args.removal_manifest, "coconut-removal-manifest-2026-12.json"),
        ("counts", args.removal_counts, "coconut-removal-counts-2026-12.json"),
    ):
        if not src:
            continue
        dst = out / name
        shutil.copyfile(src, dst)
        entry: dict = {"file": name}
        if key == "removed_entries":
            with _open_text(dst) as fh:
                entry["rows"] = max(sum(1 for _ in fh) - 1, 0)
        entry["sha256"] = _digest(dst, "sha256")
        entry["md5"] = _digest(dst, "md5")
        removal[key] = entry

    provenance = json.loads(Path(args.provenance).read_text()) if args.provenance else {}
    manifest = {
        "basename": base,
        "records": n_records,
        "carbon_rows": carbon_rows,
        "rows_by_status": by_status,
        "records_skipped": skipped_count,
        **versions,
        "atom_index_base": 1,
        "atom_index_meaning": "1-based atom number in the molfile block of the same record",
        "molblock_stereo_differs": stereo_differs,
        "molblock_stereo_differs_meaning": (
            "records whose 2D molfile block does not reproduce the stereo of their INCHIKEY and "
            "SMILES (SDF property MOLBLOCK_STEREO_DIFFERS = 1); INCHIKEY and SMILES describe the "
            "predicted stereoisomer, the atom order is the same"
        ),
        "solvent": "unknown",
        "values": "predicted, not measured",
        "columns": COLUMNS,
        "provenance": provenance,
    }
    if removal:
        manifest["removal"] = removal
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")

    files = sorted(p for p in out.iterdir() if p.is_file())
    for algo, name in (("sha256", "SHA256SUMS"), ("md5", "MD5SUMS")):
        lines = [f"{_digest(p, algo)}  {p.name}\n" for p in files]
        (out / name).write_text("".join(lines))
    print(f"exported {n_records} records, {carbon_rows} carbons -> {out}", flush=True)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--derived-sdf", required=True)
    ap.add_argument("--provenance")
    ap.add_argument("--merge-report")
    ap.add_argument("--skipped")
    ap.add_argument("--out", required=True)
    ap.add_argument("--basename", default="coconut-2026-12-shiftpred-1.2.0")
    ap.add_argument("--removed", help="removal list (gzip TSV), copied byte-identical")
    ap.add_argument("--removal-manifest", help="removal manifest JSON, copied byte-identical")
    ap.add_argument("--removal-counts", help="removal count table JSON, copied byte-identical")
    ap.add_argument("--removed-name", default="coconut-removed-entries-2026-12.tsv.gz")
    return ap


def main(argv: list[str] | None = None) -> int:
    return export(build_parser().parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
