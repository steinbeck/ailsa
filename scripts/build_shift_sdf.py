#!/usr/bin/env python3
"""Merge shiftpred ``predict_bulk.py`` part files with their source SDF into one derived SDF.

The derived SDF is the single input of all later consumers (reference-DB shift import, the
``hose_stats`` builds, the published dataset). It carries, per predicted carbon, shift, sigma,
status, support and H count on single-line properties, so nothing can be wrapped or de-indexed.

Inputs
  --source        the structure SDF that was given to predict_bulk (title = identifier)
  --parts-prefix  OUT_PREFIX of predict_bulk; reads PREFIX.part<I>.tsv.gz and
                  PREFIX.part<I>.skipped.tsv for I in 0..nparts-1, and the model checksums
                  PREFIX.part<I>.models.sha256 the array tasks measured (if present)
  --nparts        number of parts (record k belongs to part k mod nparts)
  --structure-source  text written verbatim as provenance coconut_structure_source
  Source properties DUMP_SMILES and DUMP_INCHIKEY (if present) are copied into the
  SMILES and INCHIKEY properties instead of being recomputed from the 2D molblock; a
  different first InChIKey block stops the merge, a stereo-only difference is counted.
  --require-source-props makes the two properties mandatory.

Outputs
  --out-sdf       derived SDF (``.gz`` gives gzip output), one record per predicted record,
                  in source order; the molblock is copied verbatim from the source
  --out-skipped   skipped records with their reason (concatenated skipped files)
  --report        merge-report.json (accounting, per-status counts, part headers, and the
                  counters source_props_used and molblock_key_differs_from_source)
  --provenance    provenance.json (string values; written into schema_meta verbatim;
                  coconut_structure_source comes from --structure-source)

Every source record is either written or listed as skipped; any misalignment between the
parts and the source (identifier, atom element, header, accounting) exits with status 1.

Properties per record, in this order (all on one line except NMREDATA_ASSIGNMENT):
  COCONUT_ID, INCHIKEY, SMILES, MOLBLOCK_STEREO_DIFFERS, NMREDATA_VERSION, NMREDATA_LEVEL,
  NMREDATA_ASSIGNMENT, SHIFTPRED_ATOMS (1-based molfile atom numbers, ';'-joined),
  SHIFTPRED_SHIFTS, SHIFTPRED_SIGMA, SHIFTPRED_STATUS, SHIFTPRED_SUPPORT, CARBON_H_COUNT,
  SHIFTPRED_VERSION, SHIFTPRED_TIER.
MOLBLOCK_STEREO_DIFFERS is 1 when the InChIKey of the 2D molblock differs (stereo layer only)
from INCHIKEY: the depiction lost or changed stereo, while INCHIKEY and SMILES describe the
stereoisomer that was predicted (from its SMILES); otherwise 0. The atom order is the same.
NMREDATA_VERSION and NMREDATA_LEVEL end with a backslash as the NMReDATA tag format asks.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path


class MergeError(Exception):
    """Validation failure; exit status 1."""


SUPPORT_SEMANTICS = "accurate tier: largest HOSE radius with at least 2 training environments"
ROLE_KEYS = {
    "accurate/model.pt": "shiftpred_model_sha256",
    "accurate/support.spft": "shiftpred_support_sha256",
    "accurate/conformal.json": "shiftpred_conformal_sha256",
}


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _open_text(path: str | Path, mode: str = "rt"):
    return gzip.open(path, mode) if str(path).endswith(".gz") else open(path, mode)


class PartReader:
    """Row iterator over one part file with one-row look-ahead and header parsing."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._fh = _open_text(path, "rt")
        self.header: list[str] = []
        line = self._fh.readline()
        while line.startswith("#"):
            self.header.append(line.rstrip("\n"))
            line = self._fh.readline()
        columns = ["mol_id", "atom_idx", "shift", "sigma", "status", "support"]
        if line.rstrip("\n").split("\t") != columns:
            raise MergeError(f"{path}: unexpected column header {line.strip()!r}")
        self._peek: list[str] | None = self._read_row()

    def _read_row(self) -> list[str] | None:
        line = self._fh.readline()
        if not line:
            return None
        row = line.rstrip("\n").split("\t")
        if len(row) != 6:
            raise MergeError(f"{self.path}: malformed row {line.strip()!r}")
        return row

    def take(self, mol_id: str) -> list[list[str]]:
        rows = []
        while self._peek is not None and self._peek[0] == mol_id:
            rows.append(self._peek)
            self._peek = self._read_row()
        return rows

    def next_id(self) -> str | None:
        return self._peek[0] if self._peek else None

    @property
    def exhausted(self) -> bool:
        return self._peek is None

    def close(self) -> None:
        self._fh.close()


def parse_header(header: list[str]) -> dict[str, str]:
    """Return version, tier, model_sha256 from the first '#' line of a part file."""
    tokens = header[0].lstrip("# ").split() if header else []
    try:
        if tokens[0] != "shiftpred" or tokens[2] != "tier" or tokens[4:6] != ["model", "sha256"]:
            raise ValueError
        return {"version": tokens[1], "tier": tokens[3], "model_sha256": tokens[6]}
    except (IndexError, ValueError):
        first = header[0] if header else "(none)"
        raise MergeError(f"unrecognised part header line {first!r}") from None


def load_models_sha256(prefix: str, nparts: int) -> dict[str, str] | None:
    """Model checksums measured by the array tasks, or None when no task measured any.

    Each task writes ``PREFIX.part<I>.models.sha256`` (sha256sum format, paths relative to
    shiftpred's models directory) for the environment it ran in. Every part must have one and
    all must agree; otherwise the parts did not run with the same model files.
    """
    found: dict[int, dict[str, str]] = {}
    missing: list[int] = []
    for part in range(nparts):
        path = Path(f"{prefix}.part{part}.models.sha256")
        if not path.exists():
            missing.append(part)
            continue
        sums: dict[str, str] = {}
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            digest, rel = line.split(None, 1)
            sums[rel.strip().lstrip("*").removeprefix("./")] = digest.lower()
        found[part] = sums
    if not found:
        return None
    if missing:
        raise MergeError(f"model checksums missing for parts {missing} (present for others)")
    first = min(found)
    for part, sums in found.items():
        if sums != found[first]:
            raise MergeError(f"part {part} ran with other model files than part {first}")
    return found[first]


def load_skipped(prefix: str, nparts: int) -> dict[int, tuple[str, str]]:
    skipped: dict[int, tuple[str, str]] = {}
    for part in range(nparts):
        path = f"{prefix}.part{part}.skipped.tsv"
        with open(path) as fh:
            head = fh.readline().rstrip("\n").split("\t")
            if head != ["mol_id", "record", "reason"]:
                raise MergeError(f"{path}: unexpected header {head!r}")
            for line in fh:
                mol_id, record, reason = line.rstrip("\n").split("\t", 2)
                k = int(record)
                if k % nparts != part:
                    raise MergeError(f"{path}: record {k} does not belong to part {part}")
                skipped[k] = (mol_id, reason)
    return skipped


def iter_source(path: str):
    """Yield (index, title, molblock_text, props) per record of a V2000 SDF, streaming.

    ``props`` maps each ``> <NAME>`` after ``M  END`` to its value (lines up to the next
    blank line, joined with newlines).
    """
    k = 0
    lines: list[str] = []
    with _open_text(path, "rt") as fh:
        for line in fh:
            if line.startswith("$$$$"):
                yield k, *_molblock(lines, k)
                k += 1
                lines = []
            else:
                lines.append(line)
    if any(ln.strip() for ln in lines):
        yield k, *_molblock(lines, k)


def _props(lines: list[str]) -> dict[str, str]:
    props: dict[str, str] = {}
    name: str | None = None
    values: list[str] = []
    for ln in lines:
        text = ln.rstrip("\n")
        if name is None:
            if text.startswith("> ") and "<" in text and text.rstrip().endswith(">"):
                name = text[text.index("<") + 1 : text.rindex(">")]
                values = []
        elif text.strip() == "":
            props[name] = "\n".join(values)
            name = None
        else:
            values.append(text)
    if name is not None:
        props[name] = "\n".join(values)
    return props


def _molblock(lines: list[str], k: int) -> tuple[str, str, dict[str, str]]:
    for i, ln in enumerate(lines):
        if ln.startswith("M  END"):
            block = lines[: i + 1]
            rest = lines[i + 1 :]
            break
    else:
        raise MergeError(f"source record {k}: no 'M  END' line")
    if len(block) > 3 and "V3000" in block[3]:
        raise MergeError(f"source record {k}: V3000 molblock is not supported")
    return block[0].strip(), "".join(block), _props(rest)


def _fnum(text: str) -> float | None:
    try:
        v = float(text)
    except ValueError:
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def _prop(name: str, value: str) -> str:
    if "\n" in value:
        raise MergeError(f"property {name}: value would span several lines")
    return f"> <{name}>\n{value}\n\n"


def format_record(  # noqa: PLR0913 - one argument per contract field
    block: str,
    title: str,
    inchikey: str,
    smiles: str,
    atoms: list[int],
    shifts: list[float],
    sigmas: list[str],
    statuses: list[str],
    supports: list[str],
    hcounts: list[int],
    version: str,
    tier: str,
    stereo_differs: bool = False,
) -> str:
    assign = [f"{a}, {s:.2f}, {a}" for a, s in zip(atoms, shifts, strict=True)]
    assignment = " \\\n".join(assign)
    out = [block]
    out.append(_prop("COCONUT_ID", title))
    out.append(_prop("INCHIKEY", inchikey))
    out.append(_prop("SMILES", smiles))
    out.append(_prop("MOLBLOCK_STEREO_DIFFERS", "1" if stereo_differs else "0"))
    out.append("> <NMREDATA_VERSION>\n1.1\\\n\n")
    out.append("> <NMREDATA_LEVEL>\n0\\\n\n")
    out.append(f"> <NMREDATA_ASSIGNMENT>\n{assignment}\n\n")
    out.append(_prop("SHIFTPRED_ATOMS", ";".join(str(a) for a in atoms)))
    out.append(_prop("SHIFTPRED_SHIFTS", ";".join(f"{s:.2f}" for s in shifts)))
    out.append(_prop("SHIFTPRED_SIGMA", ";".join(sigmas)))
    out.append(_prop("SHIFTPRED_STATUS", ";".join(statuses)))
    out.append(_prop("SHIFTPRED_SUPPORT", ";".join(supports)))
    out.append(_prop("CARBON_H_COUNT", ";".join(str(h) for h in hcounts)))
    out.append(_prop("SHIFTPRED_VERSION", version))
    out.append(_prop("SHIFTPRED_TIER", tier))
    out.append("$$$$\n")
    return "".join(out)


def _bump(counter: dict[str, int], key: str, n: int = 1) -> None:
    counter[key] = counter.get(key, 0) + n


def merge(args: argparse.Namespace) -> int:
    from rdkit import Chem, RDLogger, rdBase

    RDLogger.DisableLog("rdApp.*")
    started = _utc()
    expect = dict(item.split("=", 1) for item in (args.expect_sha256 or []))

    readers = [PartReader(f"{args.parts_prefix}.part{i}.tsv.gz") for i in range(args.nparts)]
    skipped = load_skipped(args.parts_prefix, args.nparts)

    heads = [parse_header(r.header) for r in readers]
    ref = heads[0]
    for i, h in enumerate(heads):
        if h != ref:
            raise MergeError(f"part {i} header {h} differs from part 0 header {ref}")
    if args.expect_version and ref["version"] != args.expect_version:
        raise MergeError(f"shiftpred version {ref['version']} != expected {args.expect_version}")
    if args.expect_tier and ref["tier"] != args.expect_tier:
        raise MergeError(f"tier {ref['tier']} != expected {args.expect_tier}")
    if "accurate/model.pt" in expect and ref["model_sha256"] != expect["accurate/model.pt"]:
        raise MergeError(
            f"model sha256 {ref['model_sha256']} != expected {expect['accurate/model.pt']}"
        )
    # Checksums of the files the array tasks actually used; an expectation is recorded in the
    # provenance only once it has been compared with a measured value.
    measured = load_models_sha256(args.parts_prefix, args.nparts)
    if measured is not None and measured.get("accurate/model.pt", ref["model_sha256"]) != ref[
        "model_sha256"
    ]:
        raise MergeError("measured accurate/model.pt differs from the part headers")
    for rel, value in expect.items():
        if measured is not None and rel in measured and measured[rel] != value:
            raise MergeError(f"{rel}: measured sha256 {measured[rel]} != expected {value}")
    unmeasured = [
        rel for rel in ROLE_KEYS
        if rel != "accurate/model.pt" and (measured is None or rel not in measured)
    ]
    if unmeasured and args.require_measured:
        raise MergeError(
            f"no measured checksum for {', '.join(unmeasured)} "
            "(PREFIX.part<I>.models.sha256 written by the array tasks)"
        )

    records_in = written = 0
    source_props_used = key_differs = 0
    carbons_by_status: dict[str, int] = {}
    without_value: dict[str, int] = {}
    skip_reasons: dict[str, int] = {}
    skip_rows: list[tuple[str, int, str]] = []

    out = _open_text(args.out_sdf, "wt")
    try:
        for k, title, block, props in iter_source(args.source):
            if args.limit_records is not None and k >= args.limit_records:
                break
            records_in += 1
            if k in skipped:
                sid, reason = skipped[k]
                if not sid.startswith("rec") and sid != title:
                    raise MergeError(f"record {k}: skipped id {sid!r} != source title {title!r}")
                skip_rows.append((sid, k, reason))
                _bump(skip_reasons, reason.split(" (")[0])
                continue
            reader = readers[k % args.nparts]
            if reader.next_id() != title:
                raise MergeError(
                    f"record {k}: source title {title!r} but part {k % args.nparts} offers "
                    f"{reader.next_id()!r}"
                )
            rows = reader.take(title)
            mol = Chem.MolFromMolBlock(block, sanitize=True, removeHs=False)
            if mol is None:
                raise MergeError(f"record {k} ({title}): RDKit cannot parse the molblock")
            atoms: list[int] = []
            shifts: list[float] = []
            sigmas: list[str] = []
            statuses: list[str] = []
            supports: list[str] = []
            hcounts: list[int] = []
            for _mid, idx, shift, sigma, status, support in rows:
                atom_idx = int(idx)
                if atom_idx >= mol.GetNumAtoms():
                    raise MergeError(f"record {k} ({title}): atom index {atom_idx} out of range")
                if mol.GetAtomWithIdx(atom_idx).GetAtomicNum() != 6:
                    raise MergeError(f"record {k} ({title}): atom index {atom_idx} is not a carbon")
                value = _fnum(shift)
                if value is None:
                    _bump(without_value, status or "(empty)")
                    continue
                atoms.append(atom_idx + 1)
                shifts.append(value)
                sg = _fnum(sigma)
                sigmas.append(f"{sg:.2f}" if sg is not None else "")
                statuses.append(status)
                supports.append(support if support.lstrip("-").isdigit() else "")
                hcounts.append(mol.GetAtomWithIdx(atom_idx).GetTotalNumHs())
                _bump(carbons_by_status, status)
            mol_key = Chem.MolToInchiKey(mol)
            stereo_differs = False
            if "DUMP_SMILES" in props and "DUMP_INCHIKEY" in props:
                out_smiles, out_key = props["DUMP_SMILES"], props["DUMP_INCHIKEY"]
                if mol_key[:14] != out_key[:14]:
                    raise MergeError(
                        f"record {k} ({title}): molblock constitution differs from the "
                        "source InChIKey"
                    )
                if mol_key != out_key:
                    key_differs += 1
                    stereo_differs = True
                source_props_used += 1
            elif args.require_source_props:
                raise MergeError(
                    f"record {k} ({title}): source record has no DUMP_SMILES/DUMP_INCHIKEY"
                )
            else:
                out_smiles, out_key = Chem.MolToSmiles(mol), mol_key
            out.write(
                format_record(
                    block, title, out_key, out_smiles, atoms, shifts,
                    sigmas, statuses, supports, hcounts, ref["version"], ref["tier"],
                    stereo_differs,
                )
            )
            written += 1
    finally:
        out.close()

    if args.limit_records is None:
        for i, r in enumerate(readers):
            if not r.exhausted:
                raise MergeError(
                    f"part {i} has rows left after the source ended (next id {r.next_id()!r})"
                )
        if max(skipped, default=-1) >= records_in:
            raise MergeError("skipped record index beyond the end of the source")
    else:
        # smoke runs: only account for the skipped records inside the window
        pass
    n_skipped = len(skip_rows)
    if records_in != written + n_skipped:
        raise MergeError(f"accounting: {records_in} in != {written} written + {n_skipped} skipped")

    with open(args.out_skipped, "w") as fh:
        fh.write("mol_id\trecord\treason\n")
        for sid, k, reason in skip_rows:
            fh.write(f"{sid}\t{k}\t{reason}\n")

    report = {
        "records_in": records_in,
        "records_written": written,
        "records_skipped": n_skipped,
        "skipped_by_reason": skip_reasons,
        "carbons_written": sum(carbons_by_status.values()),
        "source_props_used": source_props_used,
        "molblock_key_differs_from_source": key_differs,
        "carbons_by_status": carbons_by_status,
        "carbons_without_value": without_value,
        "part_headers": {str(i): r.header for i, r in enumerate(readers)},
        "models_sha256_measured": measured or {},
        "source_sha256": args.source_sha256 or "",
        "rdkit_version": rdBase.rdkitVersion,
        "python_version": platform.python_version(),
        "started_utc": started,
        "finished_utc": _utc(),
    }
    Path(args.report).write_text(json.dumps(report, indent=2) + "\n")

    prov = {
        "shifts_source": "shiftpred",
        "shiftpred_version": ref["version"],
        "shiftpred_tier": ref["tier"],
        "shiftpred_commit": args.shiftpred_commit or "",
        "shiftpred_model_sha256": ref["model_sha256"],
        "shiftpred_support_sha256": "",
        "shiftpred_conformal_sha256": "",
        "shiftpred_solvent": "unknown",
        "shiftpred_support_semantics": SUPPORT_SEMANTICS,
        "coconut_structure_source": args.structure_source,
        "coconut_shiftpred_skipped": str(n_skipped),
        "shifts_built_utc": _utc(),
    }
    for rel, key in ROLE_KEYS.items():
        if rel == "accurate/model.pt":
            continue  # taken from the part headers, which the array wrote
        if measured is not None and rel in measured:
            prov[key] = measured[rel]  # compared with --expect-sha256 above, if given
        elif rel in expect:
            print(f"WARNING: {rel} was not measured by the array; {key} left empty",
                  file=sys.stderr)
    if args.limit_records is not None:
        # a smoke merge covers only the first records; the importer refuses it by default
        prov["partial"] = "true"
        prov["partial_limit_records"] = str(args.limit_records)
    Path(args.provenance).write_text(json.dumps(prov, indent=2) + "\n")
    print(f"merged {records_in} records: {written} written, {n_skipped} skipped, "
          f"{report['carbons_written']} carbons -> {args.out_sdf}", flush=True)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--source", required=True)
    ap.add_argument("--parts-prefix", required=True)
    ap.add_argument("--nparts", type=int, required=True)
    ap.add_argument("--out-sdf", required=True)
    ap.add_argument("--out-skipped", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--provenance", required=True)
    ap.add_argument("--expect-version")
    ap.add_argument("--expect-tier")
    ap.add_argument("--expect-sha256", action="append", metavar="REL=HEX",
                    help="e.g. accurate/model.pt=<hex>; the model entry is checked against "
                    "the part headers, every entry against the checksums the array tasks "
                    "measured (PREFIX.part<I>.models.sha256); only measured values reach "
                    "the provenance")
    ap.add_argument("--require-measured", action="store_true",
                    help="fail when the support/conformal checksums were not measured")
    ap.add_argument("--structure-source", required=True,
                    help="text written verbatim as provenance coconut_structure_source")
    ap.add_argument("--require-source-props", action="store_true",
                    help="fail when a source record lacks DUMP_SMILES/DUMP_INCHIKEY")
    ap.add_argument("--shiftpred-commit")
    ap.add_argument("--source-sha256")
    ap.add_argument("--limit-records", type=int, default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code not in (0, None) else 0
    if args.nparts < 1:
        print("--nparts must be >= 1", file=sys.stderr)
        return 2
    try:
        return merge(args)
    except MergeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
