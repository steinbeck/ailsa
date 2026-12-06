#!/usr/bin/env python3
"""Clean the COCONUT December 2026 SQL dump into the structure source of the AILSA reference DB.

Purpose
  Build the removal list, the clean table and the source files (``.smi`` for shiftpred, SDF for
  the merge) for the reference database from the COCONUT PostgreSQL text dump
  (``COPY public.molecules ... FROM stdin;``) and, later, the Steinbeck-Lab/coconut issues.

Subcommands
  source     clean table -> aligned ``.smi`` and SDF (this file, Plan 01)
  snapshot   freeze the Steinbeck-Lab/coconut issues, comments and attachments (read only)
  build      removal lists, clean table, status lookup, counts, manifest, provenance

Inputs and outputs
  ``source --clean PATH --out-smi PATH --out-sdf PATH --report PATH [--workers N]`` reads the
  gzip TSV clean table (header = CLEAN_COLUMNS) and writes ``<dump SMILES> <identifier>`` lines
  and an SDF in identical order (title line = identifier; DUMP_SMILES and DUMP_INCHIKEY
  properties), plus ``source-report.json`` (its ``first_block_mismatch`` is an invariant: a
  mismatch stops the run, so a written report always holds 0).

Accounting rule
  Every approved entry of the dump is either in the clean table or listed in a removal list with
  a reason. Damage rules (per entry): no identifier, unparseable, counter-ion, multi-component,
  radical, InChIKey mismatch (constitution), InChIKey mismatch (stereo layer). More than 120
  heavy atoms is a flag only: the entry stays, without shifts.

Sibling policy (``build --sibling-policy``)
  A list flags entries; the constitution expansion (D-06) adds every approved entry with the same
  first InChIKey block. Such a sibling is not itself on the list, so it gets its own row and
  reason. ``remove-all`` (default) removes it (disposition "removed by constitution, conflicts
  with list criterion"); ``keep-evidenced`` keeps a sibling whose own organism rows in the dump
  name a citation (``molecule_organism.citation_ids``), listed as "kept: own natural-origin
  evidence (sibling of a flagged entry)". Both read only the dump and the public snapshot.

Security rule
  Dump and issue text are untrusted input: standard-library parsing only, identifiers extracted
  by regular expression, nothing is evaluated. Run with ``python -I`` on downloaded data.

The script reads no benchmark or grading data.
"""
from __future__ import annotations

import argparse
import csv
import dataclasses
import gzip
import hashlib
import json
import multiprocessing
import re
import sys
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path


class RemovalError(Exception):
    """Validation failure; exit status 1."""


ID_RE = re.compile(r"CNP\d{7}\.\d+")
# Issue texts also use the old form without the ".N" suffix. Such a bare id means the parent
# entry ".0" (the same convention maps v5 names to dump identifiers); the constitution expansion
# then reaches its stereo variants. The unclassified-issue guard sees bare ids as well.
ID_ANY_RE = re.compile(r"CNP\d{7}(?!\d)(?:\.\d+)?")
MAX_HEAVY_ATOMS = 120
COUNTER_ION_MAX_HEAVY = 6

DAMAGE_REASONS = (
    "no identifier",
    "unparseable",
    "counter-ion",
    "multi-component",
    "radical",
    "inchikey mismatch (constitution)",
    "inchikey mismatch (stereo layer)",
)

CLEAN_COLUMNS = (
    "identifier",
    "molecule_id",
    "dump_smiles",
    "canonical_smiles",
    "inchi_key",
    "inchi_key_block1",
    "formula",
    "carbon_count",
    "heavy_atoms",
    "over_120_heavy_atoms",
)

_MOLECULE_COLUMNS = (
    "id",
    "standard_inchi_key",
    "canonical_smiles",
    "identifier",
    "status",
    "is_parent",
    "has_stereo",
    "is_placeholder",
    "parent_id",
)


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _open_text(path: str | Path, mode: str = "rt"):
    """Open a text file; ``.gz`` gives gzip. Gzip output has mtime 0 (byte-identical reruns)."""
    if str(path).endswith(".gz"):
        if "w" in mode or "x" in mode:
            raw = open(path, "xb" if "x" in mode else "wb")  # noqa: SIM115
            gz = gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="")
            import io

            return _ClosingWrapper(io.TextIOWrapper(gz, encoding="utf-8", newline="\n"), gz, raw)
        return gzip.open(path, mode, encoding="utf-8", newline="\n")
    if "b" in mode:
        return open(path, mode)  # noqa: SIM115
    return open(path, mode, encoding="utf-8", newline="\n")  # noqa: SIM115


class _ClosingWrapper:
    """Text wrapper that closes the gzip member and the raw file with it."""

    def __init__(self, text, gz, raw) -> None:
        self._text, self._gz, self._raw = text, gz, raw

    def write(self, s: str) -> int:
        return self._text.write(s)

    def close(self) -> None:
        self._text.close()
        self._gz.close()
        self._raw.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# ----------------------------------------------------------------------------------------------
# dump reading


_ESCAPE_RE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", re.DOTALL)
_SIMPLE = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


def unescape_copy_field(text: str) -> str | None:
    """Undo PostgreSQL COPY text escapes; ``\\N`` alone is NULL.

    ``\\ooo`` and ``\\xhh`` are bytes in the server encoding (UTF-8 for this dump), not code
    points: they are collected as bytes and the field is decoded as UTF-8 at the end.
    """
    if text == "\\N":
        return None
    if "\\" not in text:
        return text
    out = bytearray()
    pos = 0
    for m in _ESCAPE_RE.finditer(text):
        out += text[pos:m.start()].encode("utf-8")
        g = m.group(1)
        if g[0] == "x" and len(g) > 1:
            out.append(int(g[1:], 16))
        elif g[0] in "01234567":
            out.append(int(g, 8) & 0xFF)
        else:
            out += _SIMPLE.get(g, g).encode("utf-8")
        pos = m.end()
    out += text[pos:].encode("utf-8")
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RemovalError(f"COPY field with byte escapes is not valid UTF-8: {text!r}") from exc


_COPY_RE = re.compile(r"^COPY public\.(\w+) \(([^)]*)\) FROM stdin;$")


def _parse_copy_header(line: str) -> tuple[str, list[str]] | None:
    m = _COPY_RE.match(line.rstrip("\n"))
    if not m:
        return None
    return m.group(1), [c.strip().strip('"') for c in m.group(2).split(",")]


def _row_dict(cols: list[str], line: str) -> dict[str, str | None]:
    parts = line.rstrip("\n").split("\t")
    if len(parts) != len(cols):
        raise RemovalError(f"COPY row has {len(parts)} fields, header has {len(cols)}")
    return {c: unescape_copy_field(p) for c, p in zip(cols, parts, strict=True)}


def iter_copy_rows(lines, table: str) -> Iterator[dict[str, str | None]]:
    """Yield one dict per row of the ``COPY public.<table>`` block of ``lines`` (text lines)."""
    cols: list[str] | None = None
    for line in lines:
        if cols is None:
            head = _parse_copy_header(line)
            if head and head[0] == table:
                cols = head[1]
            continue
        if line.rstrip("\n") == "\\.":
            return
        yield _row_dict(cols, line)


@dataclasses.dataclass
class DumpEntry:
    molecule_id: int
    identifier: str | None
    inchi_key: str
    smiles: str
    status: str
    is_parent: bool
    has_stereo: bool
    is_placeholder: bool
    parent_id: int | None


@dataclasses.dataclass
class DumpRead:
    entries: list[DumpEntry]
    status_counts: dict[str, int]
    byte_count: int
    sha256: str
    columns: list[str]
    collections: dict[int, str]
    molecule_collections: dict[int, list[int]]
    # natural-origin evidence (COPY public.molecule_organism and public.citations): molecules
    # with at least one organism row, and per molecule the citation ids its organism rows name
    organism_molecules: set[int] = dataclasses.field(default_factory=set)
    organism_citations: dict[int, set[int]] = dataclasses.field(default_factory=dict)
    citation_ids: set[int] = dataclasses.field(default_factory=set)
    tables_seen: set[str] = dataclasses.field(default_factory=set)

    def has_evidence(self, molecule_id: int) -> bool:
        """True when an organism row of the molecule names a citation present in the dump."""
        return any(c in self.citation_ids for c in self.organism_citations.get(molecule_id, ()))


def _entry(row: dict[str, str | None]) -> DumpEntry:
    parent = row.get("parent_id")
    return DumpEntry(
        molecule_id=int(row["id"] or 0),
        identifier=row.get("identifier") or None,
        inchi_key=row.get("standard_inchi_key") or "",
        smiles=row.get("canonical_smiles") or "",
        status=row.get("status") or "",
        is_parent=row.get("is_parent") == "t",
        has_stereo=row.get("has_stereo") == "t",
        is_placeholder=row.get("is_placeholder") == "t",
        parent_id=int(parent) if parent else None,
    )


_TABLES = {
    "molecules": _MOLECULE_COLUMNS,
    "collections": ("id", "title"),
    "collection_molecule": ("collection_id", "molecule_id"),
    # natural-origin evidence: organism of a molecule with the citations that report it
    # (citation_ids holds a list such as "[72906]" or "[1315,75756]"; "[]" = no citation)
    "molecule_organism": ("molecule_id", "citation_ids"),
    "citations": ("id",),
}

_INT_RE = re.compile(r"\d+")


def read_molecules(path: str | Path, *, limit: int | None = None) -> DumpRead:
    """Stream the dump once: hash the whole file, collect every molecule row (all statuses)."""
    sha = hashlib.sha256()
    nbytes = 0
    entries: list[DumpEntry] = []
    status_counts: dict[str, int] = {}
    collections: dict[int, str] = {}
    mol_coll: dict[int, list[int]] = {}
    org_mols: set[int] = set()
    org_cits: dict[int, set[int]] = {}
    citation_ids: set[int] = set()
    seen: set[str] = set()
    mol_columns: list[str] = []
    table: str | None = None
    cols: list[str] = []
    with open(path, "rb") as fh:
        for raw in fh:
            sha.update(raw)
            nbytes += len(raw)
            if table is None:
                if not raw.startswith(b"COPY public."):
                    continue
                head = _parse_copy_header(raw.decode("utf-8"))
                if head and head[0] in _TABLES:
                    table, cols = head
                    missing = [c for c in _TABLES[table] if c not in cols]
                    if missing:
                        raise RemovalError(f"COPY public.{table}: columns {missing} not in header")
                    seen.add(table)
                    if table == "molecules":
                        mol_columns = cols
                continue
            if raw == b"\\.\n" or raw == b"\\.":
                table = None
                continue
            if table == "molecules" and limit is not None and len(entries) >= limit:
                continue
            row = _row_dict(cols, raw.decode("utf-8"))
            if table == "molecules":
                e = _entry(row)
                entries.append(e)
                status_counts[e.status] = status_counts.get(e.status, 0) + 1
            elif table == "collections":
                collections[int(row["id"] or 0)] = row["title"] or ""
            elif table == "collection_molecule":
                mol_coll.setdefault(int(row["molecule_id"] or 0), []).append(
                    int(row["collection_id"] or 0)
                )
            elif table == "molecule_organism":
                mid = int(row["molecule_id"] or 0)
                org_mols.add(mid)
                cits = {int(x) for x in _INT_RE.findall(row["citation_ids"] or "")}
                if cits:
                    org_cits.setdefault(mid, set()).update(cits)
            else:  # citations
                citation_ids.add(int(row["id"] or 0))
    if not mol_columns:
        raise RemovalError("no COPY public.molecules block in the dump")
    return DumpRead(
        entries, status_counts, nbytes, sha.hexdigest(), mol_columns, collections, mol_coll,
        org_mols, org_cits, citation_ids, seen,
    )


# ----------------------------------------------------------------------------------------------
# structure check (damage rules)


@dataclasses.dataclass
class StructureCheck:
    reasons: list[str]
    canonical_smiles: str
    formula: str
    carbon_count: int
    heavy_atoms: int
    over_120: bool
    recomputed_key: str


def check_structure(identifier: str | None, smiles: str, stored_key: str) -> StructureCheck:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors

    RDLogger.DisableLog("rdApp.*")
    reasons: list[str] = []
    if not identifier:
        reasons.append("no identifier")
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        reasons.append("unparseable")
        return StructureCheck(reasons, "", "", 0, 0, False, "")
    frags = Chem.GetMolFrags(mol, asMols=True)
    if len(frags) > 1:
        sizes = sorted((f.GetNumHeavyAtoms() for f in frags), reverse=True)
        reasons.append("counter-ion" if sizes[1] <= COUNTER_ION_MAX_HEAVY else "multi-component")
    if any(a.GetNumRadicalElectrons() > 0 for a in mol.GetAtoms()):
        reasons.append("radical")
    key = Chem.MolToInchiKey(mol) or ""
    if not key or not stored_key or key[:14] != stored_key[:14]:
        # an empty stored or recomputed key never counts as a match
        reasons.append("inchikey mismatch (constitution)")
    elif key != stored_key:
        reasons.append("inchikey mismatch (stereo layer)")
    heavy = mol.GetNumHeavyAtoms()
    return StructureCheck(
        reasons=reasons,
        canonical_smiles=Chem.MolToSmiles(mol),
        formula=rdMolDescriptors.CalcMolFormula(mol),
        carbon_count=sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 6),
        heavy_atoms=heavy,
        over_120=heavy > MAX_HEAVY_ATOMS,
        recomputed_key=key,
    )


def _check_one(entry: DumpEntry) -> StructureCheck:
    return check_structure(entry.identifier, entry.smiles, entry.inchi_key)


def check_entries(entries: list[DumpEntry], workers: int = 1) -> list[StructureCheck]:
    """Check all entries in order; ``workers > 1`` uses a guarded fork pool."""
    if workers <= 1:
        return [_check_one(e) for e in entries]
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        return list(pool.imap(_check_one, entries, chunksize=2000))


def clean_row(entry: DumpEntry, check: StructureCheck) -> dict[str, str]:
    row = {
        "identifier": entry.identifier or "",
        "molecule_id": str(entry.molecule_id),
        "dump_smiles": entry.smiles,
        "canonical_smiles": check.canonical_smiles,
        "inchi_key": entry.inchi_key,
        "inchi_key_block1": entry.inchi_key[:14],
        "formula": check.formula,
        "carbon_count": str(check.carbon_count),
        "heavy_atoms": str(check.heavy_atoms),
        "over_120_heavy_atoms": "1" if check.over_120 else "0",
    }
    for k, v in row.items():
        if "\t" in v or "\n" in v:
            raise RemovalError(f"clean row {row['identifier']}: field {k} has a tab or newline")
    return row


# ----------------------------------------------------------------------------------------------
# aligned source files (`source` subcommand)


def read_clean_table(path: str | Path) -> Iterator[dict[str, str]]:
    """Yield the rows of a clean table (gzip TSV); the header must equal CLEAN_COLUMNS."""
    with _open_text(path, "rt") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        if tuple(header) != CLEAN_COLUMNS:
            raise RemovalError(f"{path}: unexpected clean-table header {header!r}")
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != len(CLEAN_COLUMNS):
                raise RemovalError(f"{path}: malformed row {line.strip()!r}")
            yield dict(zip(CLEAN_COLUMNS, parts, strict=True))


def _molblock_for(mol, identifier: str) -> str:
    """V2000 molblock of a 2D copy (wedges for stereo); title line = identifier."""
    from rdkit import Chem
    from rdkit.Chem import rdDepictor

    m = Chem.Mol(mol)
    rdDepictor.Compute2DCoords(m)
    Chem.WedgeMolBonds(m, m.GetConformer())
    lines = Chem.MolToMolBlock(m).split("\n")
    lines[0] = identifier
    return "\n".join(lines)


def format_source_record(identifier: str, dump_smiles: str, dump_key: str, molblock: str) -> str:
    del identifier  # the title line of the molblock carries it
    if not molblock.endswith("\n"):
        molblock += "\n"
    return (
        f"{molblock}> <DUMP_SMILES>\n{dump_smiles}\n\n"
        f"> <DUMP_INCHIKEY>\n{dump_key}\n\n$$$$\n"
    )


def _source_one(row: dict[str, str]) -> tuple[str, str, bool]:
    from rdkit import Chem, RDLogger

    RDLogger.DisableLog("rdApp.*")
    ident, smiles, key = row["identifier"], row["dump_smiles"], row["inchi_key"]
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise RemovalError(f"{ident}: dump SMILES does not parse")
    block = _molblock_for(mol, ident)
    back = Chem.MolFromMolBlock(block, removeHs=False)
    if back is None:
        raise RemovalError(f"{ident}: molblock does not parse")
    if [a.GetSymbol() for a in back.GetAtoms()] != [a.GetSymbol() for a in mol.GetAtoms()]:
        raise RemovalError(f"{ident}: molblock atom order differs from the SMILES parse order")
    back_key = Chem.MolToInchiKey(back) or ""
    if back_key[:14] != key[:14]:
        raise RemovalError(f"{ident}: molblock InChIKey first block differs from the dump key")
    fragile = back_key != key
    return f"{smiles} {ident}\n", format_source_record(ident, smiles, key, block), fragile


def write_source(
    clean_path: str | Path,
    out_smi: str | Path,
    out_sdf: str | Path,
    workers: int = 1,
) -> dict:
    """Write the aligned ``.smi`` and SDF (input order) and return the report dict."""
    from rdkit import rdBase

    for out in (out_smi, out_sdf):
        if Path(out).exists():
            raise RemovalError(f"{out} exists; refusing to overwrite")
    started = _utc()
    rows = read_clean_table(clean_path)
    records = 0
    fragile = 0

    def run(results) -> None:
        nonlocal records, fragile
        with _open_text(out_smi, "xt") as smi_fh, _open_text(out_sdf, "xt") as sdf_fh:
            for smi_line, sdf_rec, frag in results:
                smi_fh.write(smi_line)
                sdf_fh.write(sdf_rec)
                records += 1
                fragile += 1 if frag else 0

    if workers <= 1:
        run(_source_one(r) for r in rows)
    else:
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            run(pool.imap(_source_one, rows, chunksize=500))
    return {
        "records": records,
        "smi_sha256": _sha256_file(out_smi),
        "sdf_sha256": _sha256_file(out_sdf),
        "stereo_fragile": fragile,
        # invariant, not a measurement: any first-block mismatch raises in _source_one, so a
        # written report always says 0 (kept because the run checks read this key)
        "first_block_mismatch": 0,
        "rdkit_version": rdBase.rdkitVersion,
        "started_utc": started,
        "finished_utc": _utc(),
    }


def _sha256_file(path: str | Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


# ----------------------------------------------------------------------------------------------
# issue snapshot (`snapshot` subcommand) and removal lists

REPO = "Steinbeck-Lab/coconut"

# Issue attachments (public), pinned by md5 (RESEARCH Q2, Pitfall 4).
ATTACHMENTS: dict[str, tuple[str, str]] = {
    "anhang_tier1_high_confidence.csv": (
        "https://github.com/user-attachments/files/35938825/anhang_tier1_high_confidence.csv",
        "e79aa652c4be692df5029e955f331d4c",
    ),
    "anhang_tier2a_probable.csv": (
        "https://github.com/user-attachments/files/35938828/anhang_tier2a_probable.csv",
        "d6ffa83137646a1c0d8ce9759e96f72f",
    ),
    "lichen_database_entries.csv": (
        "https://github.com/user-attachments/files/35938799/lichen_database_entries.csv",
        "ddbac4d81d260dd9edb79917c8396ec2",
    ),
}

# One entry per removal list. ``from``: body | body+comments | comments:<id>,<id> |
# attachment:<file> | lichen:<file> (D-02..D-07a). The key is the ``issue`` value of the
# removed table.
LIST_RULES: dict[str, dict] = {
    "878": {"issue": 878, "from": "body", "source_list": "issue #878 body",
            "reason": "pesticide, biocide or industrial chemical (issue #878)"},
    "880": {"issue": 880, "from": "body", "source_list": "issue #880 body",
            "reason": "synthetic flavour modifier (issue #880)"},
    "428": {"issue": 428, "from": "body+comments", "source_list": "issue #428 body and comments",
            "reason": "synthetic drug named in the discussion (issue #428)"},
    "759": {"issue": 759, "from": "comments:7458310578,7458310959",
            "source_list": "issue #759 comments 7458310578 and 7458310959",
            "reason": "synthetic drug (issue #759)"},
    "881-tier1": {"issue": 881, "from": "attachment:anhang_tier1_high_confidence.csv",
                  "source_list": "issue #881 attachment tier 1",
                  "reason": "SCHEMBL triage tier 1, high-confidence synthetic (issue #881)"},
    "881-tier2a": {"issue": 881, "from": "attachment:anhang_tier2a_probable.csv",
                   "source_list": "issue #881 attachment tier 2a",
                   "reason": "SCHEMBL triage tier 2a, probably synthetic (issue #881)"},
    "882": {"issue": 882, "from": "lichen:lichen_database_entries.csv",
            "source_list": "issue #882 attachment lichen database entries",
            "reason": "Lichen Database import without natural-origin evidence (issue #882)"},
    "closed-354": {"issue": 354, "from": "body+comments",
                   "source_list": "closed issue #354 body and comments",
                   "reason": "deactivation requested in closed issue #354"},
}

# Every issue whose text mentions a COCONUT id needs a class; an unclassified one stops the build
# (D-01, D-07). Classes: nonnp-list, not-applied (#345, D-04), closed-explicit, closed-criterion,
# closed-no-ids, structure-report, nonnp-other (id-flagging non-NP issue posted after the research),
# other (data-correction and support threads).
ISSUE_CLASSES: dict[int, str] = {
    878: "nonnp-list", 880: "nonnp-list", 428: "nonnp-list", 759: "nonnp-list",
    881: "nonnp-list", 882: "nonnp-list",
    345: "not-applied",
    354: "closed-explicit",
    356: "closed-criterion", 96: "closed-criterion", 184: "closed-criterion",
    53: "closed-criterion",
    173: "closed-no-ids", 186: "closed-no-ids", 410: "closed-no-ids",
    509: "structure-report", 554: "structure-report", 620: "structure-report",
    771: "structure-report", 375: "structure-report",
}

# Data-correction and support threads that mention single ids (species, citation, name, link and
# stereo corrections; none flags an entry as not a natural product). Titles read in the real
# snapshot of 2026-12-06 (580 issues, 309 comments); each stays unapplied.
for _n in (55, 57, 150, 170, 171, 233, 268, 269, 318, 357, 372, 373, 438, 506, 528, 532,
           737, 741, 775, 782, 875, 879):
    ISSUE_CLASSES[_n] = "other"
# Threads that name ids only in the old form without ".N" (a curation question, a quotation
# request, a source inquiry, a CSV duplicate); read in the same snapshot, none flags a non-NP.
for _n in (51, 483, 527, 720):
    ISSUE_CLASSES[_n] = "other"

STRUCTURE_REPORT_ISSUES = (509, 554, 620, 771, 375)

_ISSUE_URL_RE = re.compile(r"/issues/(\d+)$")


def _gh_fetch(path: str) -> list:
    """GET one REST page with ``gh api`` (authenticated, read only)."""
    import subprocess

    proc = subprocess.run(
        ["gh", "api", path], check=True, capture_output=True, timeout=60, text=True
    )
    return json.loads(proc.stdout)


def _download_file(url: str, dest: str | Path) -> None:
    import urllib.request

    if not url.startswith("https://"):
        raise RemovalError(f"refusing non-https download: {url}")
    with urllib.request.urlopen(url, timeout=60) as resp, open(dest, "xb") as fh:  # noqa: S310
        fh.write(resp.read())


def _md5_file(path: str | Path) -> str:
    md5 = hashlib.md5()  # noqa: S324 - integrity pin published with the attachment, not security
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            md5.update(chunk)
    return md5.hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ids_in(text: str | None) -> list[str]:
    """Ordered unique COCONUT ids in ``text`` (regex only); a bare id becomes its ".0" parent."""
    return list(dict.fromkeys(
        i if "." in i else f"{i}.0" for i in ID_ANY_RE.findall(text or "")
    ))


def _named_comment_ids(source: str) -> list[int]:
    return [int(x) for x in source.split(":", 1)[1].split(",")]


def _rule_comment_ids(rule: dict, comments: list[dict]) -> list[int]:
    """Comment ids a list rule takes ids from."""
    src = rule["from"]
    mine = [c["id"] for c in comments if c["issue_number"] == rule["issue"]]
    if src == "body+comments":
        return mine
    if src.startswith("comments:"):
        named = _named_comment_ids(src)
        return [c for c in named if c in mine]
    return []


def fetch_snapshot(out_dir: str | Path, fetcher=_gh_fetch, downloader=_download_file) -> Path:
    """Freeze the issues (open and closed), all comments and the attachments into a new folder."""
    out = Path(out_dir)
    if out.exists():
        raise RemovalError(f"{out} exists; refusing to overwrite")
    started = _utc()
    out.mkdir(parents=True)
    (out / "raw").mkdir()
    (out / "attachments").mkdir()

    def pages(kind: str, query: str) -> list[dict]:
        items: list[dict] = []
        seen: set[object] = set()
        for n in range(1, 2000):
            page = fetcher(f"repos/{REPO}/{query}&per_page=100&page={n}")
            if not page:
                return items
            (out / "raw" / f"{kind}-{n:04d}.json").write_text(
                json.dumps(page, sort_keys=True), encoding="utf-8"
            )
            for item in page:
                # an item created while paging shifts the newest-first pages: the same item
                # can come twice; keep its first copy
                key = item.get("id", item.get("number"))
                if key in seen:
                    continue
                seen.add(key)
                items.append(item)
        raise RemovalError(f"{kind}: more than 2000 pages")

    raw_issues = [i for i in pages("issues", "issues?state=all") if "pull_request" not in i]
    issues = sorted(
        (
            {
                "number": int(i["number"]),
                "title": i.get("title") or "",
                "state": i.get("state") or "",
                "labels": sorted(
                    (lab["name"] if isinstance(lab, dict) else str(lab))
                    for lab in i.get("labels") or []
                ),
                "created_at": i.get("created_at"),
                "closed_at": i.get("closed_at"),
                "body": i.get("body") or "",
            }
            for i in raw_issues
        ),
        key=lambda i: i["number"],
    )
    numbers = {i["number"] for i in issues}
    comments: list[dict] = []
    for c in pages("comments", "issues/comments?"):
        m = _ISSUE_URL_RE.search(c.get("issue_url") or "")
        if not m:
            raise RemovalError(f"comment {c.get('id')}: no issue number in issue_url")
        if int(m.group(1)) not in numbers:
            continue  # comment on a pull request
        comments.append(
            {
                "id": int(c["id"]),
                "issue_number": int(m.group(1)),
                "created_at": c.get("created_at"),
                "body": c.get("body") or "",
            }
        )
    comments.sort(key=lambda c: c["id"])
    issues_text = json.dumps(issues, indent=1, sort_keys=True) + "\n"
    comments_text = json.dumps(comments, indent=1, sort_keys=True) + "\n"
    (out / "issues.json").write_text(issues_text, encoding="utf-8")
    (out / "comments.json").write_text(comments_text, encoding="utf-8")

    att_md5: dict[str, str] = {}
    for name, (url, pinned) in ATTACHMENTS.items():
        dest = out / "attachments" / name
        downloader(url, dest)
        got = _md5_file(dest)
        if got != pinned:
            raise RemovalError(f"attachment {name}: md5 {got} differs from the pinned {pinned}")
        att_md5[name] = got

    by_number = {i["number"]: i for i in issues}
    lists_meta: dict[str, dict] = {}
    for key, rule in LIST_RULES.items():
        issue = by_number.get(rule["issue"])
        lists_meta[key] = {
            "issue": rule["issue"],
            "body_sha256": _sha256_text(issue["body"]) if issue else None,
            "comment_ids": _rule_comment_ids(rule, comments),
        }
    meta = {
        "snapshot_utc": started,
        "repo": REPO,
        "issue_count": len(issues),
        "comment_count": len(comments),
        "issues_sha256": _sha256_text(issues_text),
        "comments_sha256": _sha256_text(comments_text),
        "attachments_md5": att_md5,
        "lists": lists_meta,
    }
    (out / "snapshot.json").write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    return out


@dataclasses.dataclass
class Snapshot:
    directory: Path
    issues: list[dict]
    comments: list[dict]
    meta: dict


def _check_attachment(path: Path, name: str) -> None:
    pinned = ATTACHMENTS[name][1]
    if not path.is_file():
        raise RemovalError(f"attachment {name} missing in the snapshot")
    got = _md5_file(path)
    if got != pinned:
        raise RemovalError(f"attachment {name}: md5 {got} differs from the pinned {pinned}")


def load_snapshot(directory: str | Path) -> Snapshot:
    """Read a frozen snapshot offline and re-check checksums and attachment md5 (replay)."""
    d = Path(directory)
    try:
        meta = json.loads((d / "snapshot.json").read_text(encoding="utf-8"))
        issues_text = (d / "issues.json").read_text(encoding="utf-8")
        comments_text = (d / "comments.json").read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise RemovalError(f"snapshot {d} unreadable: {exc}") from exc
    if _sha256_text(issues_text) != meta.get("issues_sha256"):
        raise RemovalError("issues.json does not match the sha256 in snapshot.json")
    if _sha256_text(comments_text) != meta.get("comments_sha256"):
        raise RemovalError("comments.json does not match the sha256 in snapshot.json")
    for name in ATTACHMENTS:
        _check_attachment(d / "attachments" / name, name)
    return Snapshot(d, json.loads(issues_text), json.loads(comments_text), meta)


@dataclasses.dataclass
class ListExtract:
    key: str
    ids: list[str]
    reason: str
    source_list: str
    mentioned_elsewhere: int
    issue_found: bool = True


def _read_csv(snap: Snapshot, name: str, needed: list[str]) -> list[dict[str, str]]:
    path = snap.directory / "attachments" / name
    _check_attachment(path, name)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in needed if c not in (reader.fieldnames or [])]
        if missing:
            raise RemovalError(f"attachment {name}: column(s) {missing} missing")
        return list(reader)


def _csv_ids(rows: list[dict[str, str]], name: str) -> list[str]:
    ids: list[str] = []
    for r in rows:
        ident = (r.get("identifier") or "").strip()
        if not ident:
            continue
        if not ID_RE.fullmatch(ident):
            raise RemovalError(f"attachment {name}: identifier {ident!r} is not a COCONUT id")
        ids.append(ident)
    return list(dict.fromkeys(ids))


_LICHEN_COLUMNS = ["identifier", "only_lichen_database", "ldb_metabolite", "schembl_triage"]


def _lichen_rows(snap: Snapshot) -> list[dict[str, str]]:
    name = "lichen_database_entries.csv"
    rows = _read_csv(snap, name, _LICHEN_COLUMNS)
    return [
        r for r in rows
        if (r["only_lichen_database"] or "").strip() == "True"
        and not (r["ldb_metabolite"] or "").strip()
    ]


def extract_lichen_kept(snap: Snapshot) -> list[str]:
    """Lichen-only entries with ``schembl_triage == keep``: checked and kept (D-05)."""
    rows = [r for r in _lichen_rows(snap) if (r["schembl_triage"] or "").strip() == "keep"]
    return _csv_ids(rows, "lichen_database_entries.csv")


def extract_lists(snap: Snapshot) -> dict[str, ListExtract]:
    """Read every locked removal list from the snapshot (D-02..D-07a).

    A locked list never becomes empty or partial silently: a list issue missing from the
    snapshot, or a named comment missing from its issue, stops the build.
    """
    by_number = {i["number"]: i for i in snap.issues}
    out: dict[str, ListExtract] = {}
    for key, rule in LIST_RULES.items():
        src = rule["from"]
        issue = by_number.get(rule["issue"])
        if issue is None:
            raise RemovalError(
                f"list {key}: issue #{rule['issue']} is not in the snapshot (paging gap?); "
                "take a new snapshot"
            )
        body_ids = _ids_in(issue["body"])
        mine = [c for c in snap.comments if c["issue_number"] == rule["issue"]]
        if src.startswith("comments:"):
            absent = sorted(set(_named_comment_ids(src)) - {c["id"] for c in mine})
            if absent:
                raise RemovalError(
                    f"list {key}: comment(s) {absent} of issue #{rule['issue']} are not in the "
                    "snapshot (deleted or re-posted?)"
                )
        elsewhere = 0
        if src == "body":
            ids = body_ids
            others = {i for c in mine for i in _ids_in(c["body"])}
            elsewhere = len(others - set(ids))
        elif src == "body+comments":
            ids = list(dict.fromkeys(body_ids + [i for c in mine for i in _ids_in(c["body"])]))
        elif src.startswith("comments:"):
            named = set(_named_comment_ids(src))
            ids = list(dict.fromkeys(
                i for c in mine if c["id"] in named for i in _ids_in(c["body"])
            ))
            others = set(body_ids) | {
                i for c in mine if c["id"] not in named for i in _ids_in(c["body"])
            }
            elsewhere = len(others - set(ids))
        elif src.startswith("attachment:"):
            name = src.split(":", 1)[1]
            ids = _csv_ids(_read_csv(snap, name, ["identifier"]), name)
        elif src.startswith("lichen:"):
            rows = [r for r in _lichen_rows(snap)
                    if (r["schembl_triage"] or "").strip() != "keep"]
            ids = _csv_ids(rows, src.split(":", 1)[1])
        else:
            raise RemovalError(f"list {key}: unknown source {src!r}")
        out[key] = ListExtract(key, ids, rule["reason"], rule["source_list"], elsewhere, True)
    return out


def unclassified_issues(snap: Snapshot) -> list[tuple[int, str, int]]:
    """Issues mentioning COCONUT ids that have no class in ISSUE_CLASSES (number, title, ids)."""
    found: list[tuple[int, str, int]] = []
    for issue in snap.issues:
        if issue["number"] in ISSUE_CLASSES:
            continue
        ids = set(_ids_in(issue["body"]))
        for c in snap.comments:
            if c["issue_number"] == issue["number"]:
                ids.update(_ids_in(c["body"]))
        if ids:
            found.append((issue["number"], issue["title"], len(ids)))
    return sorted(found)


# ----------------------------------------------------------------------------------------------
# removal build (`build` subcommand)

REMOVED_COLUMNS = (
    "coconut_id",
    "molecule_id",
    "inchi_key",
    "inchi_key_block1",
    "issue",
    "reason",
    "source_list",
    "via_constitution",
    "disposition",
)

STATUS_COLUMNS = (
    "identifier",
    "molecule_id",
    "status",
    "inchi_key",
    "inchi_key_block1",
    "is_parent",
    "has_stereo",
    "is_placeholder",
)

DISP_REMOVED = "removed"
DISP_KEPT = "checked and kept"
DISP_KEPT_CONFLICT = "checked and kept, removed by another list"
DISP_KEPT_DAMAGED = "checked and kept, removed by the structure check"
DISP_NOT_IN_DUMP = "not in dump"
# Constitution siblings (D-06) that do not meet their list's own criterion: every entry added by
# the expansion is, by construction, not on the list itself. Removed under both policies unless
# ``keep-evidenced`` keeps it for its own natural-origin evidence in the dump.
DISP_SIBLING_CONFLICT = "removed by constitution, conflicts with list criterion"
DISP_SIBLING_KEPT = "kept: own natural-origin evidence (sibling of a flagged entry)"
DISP_SIBLING_KEPT_CONFLICT = (
    "kept: own natural-origin evidence (sibling of a flagged entry), "
    "removed by another list or the structure check"
)
# Dispositions whose rows are removals (stored in the DB table coconut_removed).
REMOVAL_DISPOSITIONS = (DISP_REMOVED, DISP_SIBLING_CONFLICT)
SIBLING_POLICIES = ("remove-all", "keep-evidenced")
EVIDENCE_TEXT = (
    "own natural-origin evidence in COCONUT: an organism of the entry is linked to a citation "
    "(table molecule_organism, column citation_ids)"
)
APPROVED = "APPROVED"
KEPT_ISSUE = "882"
DAMAGE_ISSUE = "structure-check"  # issue value of damaged entries (D-08)

# Release facts of the December 2026 dump (RESEARCH Q1); the build compares the sha256 on request.
DUMP_URL = "https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql"
DUMP_BYTES = 37876916409
DUMP_SHA256 = "0eca8a2248bbfe56d076ff3d8bfabe0f5d31486682733490b937062b767e0fba"
DUMP_ETAG = "5cf46ffb3bc9dcb04054c683d44d7f8d-4516"
DUMP_LAST_MODIFIED = "2026-12-01"
COCONUT_RELEASE = "COCONUT 2.0, December 2026 release"

FLUORANTHENE_CORE = "c1cc2cccc3-c4ccccc4-c(c1)c23"
_core_pattern = None


def expand_by_constitution(flagged_ids, approved_by_block: dict) -> dict:
    """Entry id -> via_constitution for every approved entry of a flagged constitution (D-06).

    ``flagged_ids`` are approved entries; ``approved_by_block`` maps the first InChIKey block to
    the approved entries sharing it. Flagged entries come first (False), siblings after (True).
    """
    block_of = {e: b for b, members in approved_by_block.items() for e in members}
    out: dict = {}
    for e in flagged_ids:
        out.setdefault(e, False)
    for e in list(out):
        for sib in approved_by_block.get(block_of.get(e, ""), []):
            out.setdefault(sib, True)
    return out


def _coconut_id(entry: DumpEntry) -> str:
    return entry.identifier or f"(no identifier) molecule.id={entry.molecule_id}"


def _removed_row(entry: DumpEntry, issue: str, reason: str, source_list: str, via: int,
                 disposition: str) -> dict[str, str]:
    return {
        "coconut_id": _coconut_id(entry),
        "molecule_id": str(entry.molecule_id),
        "inchi_key": entry.inchi_key,
        "inchi_key_block1": entry.inchi_key[:14],
        "issue": issue,
        "reason": reason,
        "source_list": source_list,
        "via_constitution": str(via),
        "disposition": disposition,
    }


def _criteria_one(smiles: str) -> tuple[bool, bool]:
    """(contains fluorine, contains the fluoranthene core) for a canonical SMILES."""
    global _core_pattern
    need_f, need_core = "F" in smiles, "c" in smiles
    if not (need_f or need_core):
        return False, False
    from rdkit import Chem, RDLogger

    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return False, False
    fluorine = need_f and any(a.GetAtomicNum() == 9 for a in mol.GetAtoms())
    core = False
    if need_core:
        if _core_pattern is None:
            _core_pattern = Chem.MolFromSmarts(FLUORANTHENE_CORE)
        core = mol.HasSubstructMatch(_core_pattern)
    return fluorine, core


@dataclasses.dataclass
class BuildResult:
    removed_rows: list[dict[str, str]]
    clean_rows: list[dict[str, str]]
    status_rows: list[dict[str, str]]
    counts: dict


def _criteria_counts(entries, flags, approved_idx, clean_set) -> dict:
    out: dict = {}
    for name, pos in (("fluorine", 0), ("fluoranthene_core", 1)):
        a = [i for i in approved_idx if flags[i][pos]]
        c = [i for i in a if i in clean_set]
        out[name] = {
            "approved_entries": len(a),
            "approved_constitutions": len({entries[i].inchi_key[:14] for i in a}),
            "clean_entries": len(c),
            "clean_constitutions": len({entries[i].inchi_key[:14] for i in c}),
        }
    return out


def assign_dispositions(
    ids: list[str], entries: list[DumpEntry], by_ident: dict[str, int]
) -> tuple[list[int], list[tuple[str, int | None]], dict[str, int]]:
    """Split listed ids into approved entries and ids without removal (dispositions).

    Returns (approved entry indices, [(id, entry index or None)] for ids that are revoked, draft
    or absent in the dump, tally). None of these is an error.
    """
    flagged: list[int] = []
    other: list[tuple[str, int | None]] = []
    tally = {"not_in_dump": 0, "revoked_in_dump": 0, "draft_in_dump": 0,
             "other_status_in_dump": 0}
    for ident in ids:
        i = by_ident.get(ident)
        if i is None:
            other.append((ident, None))
            tally["not_in_dump"] += 1
        elif entries[i].status == APPROVED:
            flagged.append(i)
        else:
            other.append((ident, i))
            status = entries[i].status.lower()
            tally[f"{status}_in_dump" if status in ("revoked", "draft")
                  else "other_status_in_dump"] += 1
    return flagged, other, tally


def _sibling_detail(key: str, ident: str, lichen: dict[str, dict[str, str]]) -> str:
    """Which part of the issue #882 selection a constitution sibling fails (D-05)."""
    if key != KEPT_ISSUE:
        return ""
    row = lichen.get(ident)
    if row is None:
        return "not in the Lichen Database collection"
    if (row.get("only_lichen_database") or "").strip() != "True":
        return "also in other COCONUT collections"
    if (row.get("ldb_metabolite") or "").strip():
        return "a Lichen Database metabolite"
    if (row.get("schembl_triage") or "").strip() == "keep":
        return "kept in the issue #882 triage"
    return ""


def _sibling_reason(key: str, ex: ListExtract, ident: str,
                    lichen: dict[str, dict[str, str]]) -> str:
    detail = _sibling_detail(key, ident, lichen)
    text = f"constitution sibling of an entry flagged for: {ex.reason}; not itself on the list"
    return f"{text} ({detail})" if detail else text


def build_removal(
    dump: DumpRead,
    checks: list[StructureCheck],
    lists: dict[str, ListExtract],
    kept: list[str],
    structure_reports: dict[int, list[str]] | None = None,
    workers: int = 1,
    sibling_policy: str = "remove-all",
    lichen: dict[str, dict[str, str]] | None = None,
) -> BuildResult:
    """Combine the issue lists, constitution expansion and the damage verdicts (D-02..D-08).

    ``sibling_policy`` decides about entries the constitution expansion (D-06) adds to a list:
    ``remove-all`` removes every one of them, ``keep-evidenced`` keeps those with their own
    natural-origin evidence in the dump (``DumpRead.has_evidence``). Under both policies every
    such sibling gets its own row and reason, so the conflict with the list criterion is listed.
    ``lichen`` maps identifiers to their rows of the issue #882 attachment (reason details).
    """
    from rdkit import rdBase

    if sibling_policy not in SIBLING_POLICIES:
        raise RemovalError(f"unknown sibling policy {sibling_policy!r}")
    if sibling_policy == "keep-evidenced" and not {"molecule_organism", "citations"} <= (
        dump.tables_seen
    ):
        raise RemovalError(
            "sibling policy keep-evidenced needs the COPY blocks public.molecule_organism and "
            "public.citations, which the dump does not hold"
        )
    lichen = lichen or {}
    entries = dump.entries
    approved_idx = [i for i, e in enumerate(entries) if e.status == APPROVED]
    by_ident: dict[str, int] = {}
    for i, e in enumerate(entries):
        if not e.identifier:
            continue
        cur = by_ident.get(e.identifier)
        if cur is None or (entries[cur].status != APPROVED and e.status == APPROVED):
            by_ident[e.identifier] = i
    approved_by_block: dict[str, list[int]] = {}
    for i in approved_idx:
        approved_by_block.setdefault(entries[i].inchi_key[:14], []).append(i)

    def non_approved_row(ident: str, i: int | None, issue: str, reason: str, src: str) -> dict:
        if i is None:
            return {"coconut_id": ident, "molecule_id": "", "inchi_key": "",
                    "inchi_key_block1": "", "issue": issue, "reason": reason, "source_list": src,
                    "via_constitution": "0", "disposition": DISP_NOT_IN_DUMP}
        e = entries[i]
        return _removed_row(e, issue, reason, src, 0, f"{e.status.lower()} in dump")

    rows: list[dict[str, str]] = []
    list_counts: dict[str, dict] = {}
    expanded_by_list: dict[str, set[int]] = {}  # entries each list removes
    kept_sibling_rows: list[tuple[int, int]] = []  # (row position, entry index)
    sibling_conflict_entries: set[int] = set()
    for key, ex in lists.items():
        flagged, other, tally = assign_dispositions(ex.ids, entries, by_ident)
        expanded = expand_by_constitution(flagged, approved_by_block)
        removes = set(flagged)
        conflicts = kept_evidence = 0
        for i in flagged:
            rows.append(_removed_row(entries[i], key, ex.reason, ex.source_list, 0, DISP_REMOVED))
        for i in sorted(e for e, via in expanded.items() if via):
            reason = _sibling_reason(key, ex, entries[i].identifier or "", lichen)
            if sibling_policy == "keep-evidenced" and dump.has_evidence(entries[i].molecule_id):
                kept_sibling_rows.append((len(rows), i))
                rows.append(_removed_row(entries[i], key, f"{reason}; {EVIDENCE_TEXT}",
                                         ex.source_list, 1, DISP_SIBLING_KEPT))
                kept_evidence += 1
            else:
                rows.append(_removed_row(entries[i], key, reason, ex.source_list, 1,
                                         DISP_SIBLING_CONFLICT))
                removes.add(i)
                sibling_conflict_entries.add(i)
                conflicts += 1
        expanded_by_list[key] = removes
        for ident, i in other:
            rows.append(non_approved_row(ident, i, key, ex.reason, ex.source_list))
        list_counts[key] = {
            "issue": LIST_RULES[key]["issue"] if key in LIST_RULES else None,
            "issue_found": ex.issue_found,
            "listed": len(ex.ids),
            "approved": len(flagged),
            **tally,
            "entries_after_expansion": len(expanded),
            "constitutions_after_expansion": len({entries[i].inchi_key[:14] for i in expanded}),
            "sibling_conflicts": conflicts,
            "siblings_kept_evidence": kept_evidence,
            "entries_removed": len(removes),
            "mentioned_elsewhere": ex.mentioned_elsewhere,
        }
    union: set[int] = set().union(*expanded_by_list.values()) if expanded_by_list else set()

    # damaged entries (D-08), entry level only; computed before the kept entries, which the
    # structure check can remove as well
    damaged: dict[int, list[str]] = {i: checks[i].reasons for i in approved_idx
                                     if checks[i].reasons}

    # kept entries (D-05): checked and kept unless another list or the structure check removes
    # them (the removal wins, the conflict is listed)
    kept_flagged, kept_other, kept_tally = assign_dispositions(kept, entries, by_ident)
    kept_expanded = expand_by_constitution(kept_flagged, approved_by_block)
    kept_src = LIST_RULES[KEPT_ISSUE]["source_list"]
    kept_reason = "checked in issue #882 triage: keep"
    conflicts = conflicts_damaged = 0
    for i in kept_flagged:
        if i in union:
            conflicts += 1
            disp = DISP_KEPT_CONFLICT
        elif i in damaged:
            conflicts += 1
            conflicts_damaged += 1
            disp = DISP_KEPT_DAMAGED
        else:
            disp = DISP_KEPT
        rows.append(_removed_row(entries[i], KEPT_ISSUE, kept_reason, kept_src, 0, disp))
    for ident, i in kept_other:
        rows.append(non_approved_row(ident, i, KEPT_ISSUE, kept_reason, kept_src))

    damage_src = f"structure check (RDKit {rdBase.rdkitVersion})"
    for i in approved_idx:
        if i in damaged:
            rows.append(_removed_row(entries[i], DAMAGE_ISSUE, "; ".join(damaged[i]), damage_src,
                                     0, DISP_REMOVED))

    removed_set = union | set(damaged)
    # a sibling kept for its evidence under one list can still be removed by another list or
    # as damaged: then its kept row says so
    kept_sibling_conflicts: set[int] = set()
    for pos, i in kept_sibling_rows:
        if i in removed_set:
            rows[pos]["disposition"] = DISP_SIBLING_KEPT_CONFLICT
            kept_sibling_conflicts.add(i)
    kept_siblings = {i for _pos, i in kept_sibling_rows} - kept_sibling_conflicts
    evidence_approved = [i for i in approved_idx if dump.has_evidence(entries[i].molecule_id)]
    clean_idx = [i for i in approved_idx if i not in removed_set]
    clean_set = set(clean_idx)
    clean_rows = [clean_row(entries[i], checks[i]) for i in clean_idx]
    status_rows = [
        {
            "identifier": e.identifier or "",
            "molecule_id": str(e.molecule_id),
            "status": e.status,
            "inchi_key": e.inchi_key,
            "inchi_key_block1": e.inchi_key[:14],
            "is_parent": "1" if e.is_parent else "0",
            "has_stereo": "1" if e.has_stereo else "0",
            "is_placeholder": "1" if e.is_placeholder else "0",
        }
        for e in entries
    ]

    # criteria counted, not applied (D-07)
    smiles = [checks[i].canonical_smiles for i in approved_idx]
    if workers <= 1:
        found = [_criteria_one(s) for s in smiles]
    else:
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            found = list(pool.imap(_criteria_one, smiles, chunksize=5000))
    flags = dict(zip(approved_idx, found, strict=True))
    criteria = _criteria_counts(entries, flags, approved_idx, clean_set)

    per_reason = {r: sum(1 for i in damaged if r in damaged[i]) for r in DAMAGE_REASONS}
    per_collection: dict[str, int] = {}
    for i in damaged:
        for c in dump.molecule_collections.get(entries[i].molecule_id, []):
            title = dump.collections.get(c, f"collection {c}")
            per_collection[title] = per_collection.get(title, 0) + 1
    keys = list(expanded_by_list)
    overlaps = {
        f"{a}&{b}": len(expanded_by_list[a] & expanded_by_list[b])
        for n, a in enumerate(keys) for b in keys[n + 1:]
        if expanded_by_list[a] & expanded_by_list[b]
    }
    reports: dict[str, dict] = {}
    seen_present: set[int] = set()
    seen_caught: set[int] = set()
    for num, ids in sorted((structure_reports or {}).items()):
        present = [by_ident[x] for x in ids if x in by_ident]
        caught = [i for i in present if i in damaged]
        seen_present.update(present)
        seen_caught.update(caught)
        reports[str(num)] = {"listed": len(ids), "present_in_dump": len(present),
                             "caught_by_structure_check": len(caught)}
    flagged_total = len(union)
    damaged_only = len(set(damaged) - union)
    counts = {
        "dump_status_counts": dict(sorted(dump.status_counts.items())),
        "approved_entries": len(approved_idx),
        "sibling_policy": sibling_policy,
        "evidence": {
            "approved_with_organism": sum(
                1 for i in approved_idx if entries[i].molecule_id in dump.organism_molecules),
            "approved_with_organism_and_citation": len(evidence_approved),
        },
        "siblings": {
            "conflict_entries_removed": len(sibling_conflict_entries),
            "kept_for_evidence": len(kept_siblings),
            "kept_for_evidence_but_removed_otherwise": len(kept_sibling_conflicts),
        },
        "lists": list_counts,
        "kept": {
            "listed": len(kept),
            "approved": len(kept_flagged),
            **kept_tally,
            "entries_after_expansion": len(kept_expanded),
            "conflicts": conflicts,
            "conflicts_structure_check": conflicts_damaged,
        },
        "union_entries": flagged_total,
        "union_constitutions": len({entries[i].inchi_key[:14] for i in union}),
        "overlaps": overlaps,
        "damaged": {
            "entries": len(damaged),
            "per_reason": per_reason,
            "also_flagged": len(set(damaged) & union),
            "per_collection": dict(sorted(per_collection.items())),
        },
        "removed": {"flagged": flagged_total, "damaged_only": damaged_only,
                    "total": flagged_total + damaged_only},
        "clean": {
            "entries": len(clean_idx),
            "over_120_heavy_atoms": sum(1 for i in clean_idx if checks[i].over_120),
            "multi_component": sum(1 for i in clean_idx if "." in checks[i].canonical_smiles),
        },
        "criteria": criteria,
        "structure_reports": {
            "issues": reports,
            "unique_present": len(seen_present),
            "unique_caught_by_structure_check": len(seen_caught),
        },
    }
    return BuildResult(rows, clean_rows, status_rows, counts)


def _write_tsv(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    with _open_text(path, "xt") as fh:
        fh.write("\t".join(columns) + "\n")
        for r in rows:
            vals = [r[c] for c in columns]
            for c, v in zip(columns, vals, strict=True):
                if "\t" in v or "\n" in v:
                    raise RemovalError(f"{path.name}: field {c} has a tab or newline")
            fh.write("\t".join(vals) + "\n")


def _counts_markdown(counts: dict, snap_meta: dict) -> str:
    out = ["# COCONUT cleaning counts", "",
           f"Issue snapshot: {snap_meta['snapshot_utc']} "
           f"({snap_meta['issue_count']} issues, {snap_meta['comment_count']} comments).", "",
           f"Dump status counts: {counts['dump_status_counts']}; approved entries: "
           f"{counts['approved_entries']}.", "", "## Removal lists", "",
           f"Sibling policy: {counts['sibling_policy']}. Every entry the constitution expansion "
           "adds to a list is not itself on that list; it has its own row (disposition "
           f"'{DISP_SIBLING_CONFLICT}' when removed, '{DISP_SIBLING_KEPT}' when kept for its "
           "own natural-origin evidence).", "",
           "| list | issue | listed | approved | not in dump | revoked | draft | "
           "entries after expansion | constitutions | sibling conflicts | siblings kept | "
           "entries removed | mentioned elsewhere |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for key, c in counts["lists"].items():
        out.append(
            f"| {key} | {c['issue']}{'' if c['issue_found'] else ' (not in snapshot)'} | "
            f"{c['listed']} | {c['approved']} | {c['not_in_dump']} | {c['revoked_in_dump']} | "
            f"{c['draft_in_dump']} | {c['entries_after_expansion']} | "
            f"{c['constitutions_after_expansion']} | {c['sibling_conflicts']} | "
            f"{c['siblings_kept_evidence']} | {c['entries_removed']} | "
            f"{c['mentioned_elsewhere']} |")
    s, ev = counts["siblings"], counts["evidence"]
    out += ["", f"Siblings: {s['conflict_entries_removed']} entries removed against their "
            f"list criterion, {s['kept_for_evidence']} kept for their own evidence "
            f"({s['kept_for_evidence_but_removed_otherwise']} more kept by the policy but "
            "removed by another list or the structure check). Approved entries with an organism: "
            f"{ev['approved_with_organism']}; with an organism linked to a citation: "
            f"{ev['approved_with_organism_and_citation']}."]
    k = counts["kept"]
    out += ["", f"Kept (issue 882, checked and kept): listed {k['listed']}, approved "
            f"{k['approved']}, after expansion {k['entries_after_expansion']}, conflicts "
            f"{k['conflicts']} (of them removed by the structure check: "
            f"{k['conflicts_structure_check']}).", "",
            f"Union of the lists: {counts['union_entries']} entries in "
            f"{counts['union_constitutions']} constitutions. Overlaps: {counts['overlaps']}.", "",
            "## Damaged entries (structure check, entry level)", "", "| reason | entries |",
            "|---|---|"]
    for r, n in counts["damaged"]["per_reason"].items():
        out.append(f"| {r} | {n} |")
    d = counts["damaged"]
    out += ["", f"Damaged entries: {d['entries']} (also on a list: {d['also_flagged']}). "
            f"Per collection: {d['per_collection']}.", "",
            "## Totals", "",
            f"Removed: {counts['removed']['flagged']} flagged, "
            f"{counts['removed']['damaged_only']} damaged only, {counts['removed']['total']} in "
            f"total. Clean: {counts['clean']['entries']} (over 120 heavy atoms: "
            f"{counts['clean']['over_120_heavy_atoms']}, multi-component: "
            f"{counts['clean']['multi_component']}).", "",
            "## Criteria counted, not applied", "",
            "| criterion | approved entries | approved constitutions | clean entries | "
            "clean constitutions |", "|---|---|---|---|---|"]
    for name, c in counts["criteria"].items():
        out.append(f"| {name} | {c['approved_entries']} | {c['approved_constitutions']} | "
                   f"{c['clean_entries']} | {c['clean_constitutions']} |")
    sr = counts["structure_reports"]
    out += ["", "## Open structure reports", "",
            "| issue | listed | present in dump | caught by the structure check |",
            "|---|---|---|---|"]
    for num, c in sr["issues"].items():
        out.append(f"| {num} | {c['listed']} | {c['present_in_dump']} | "
                   f"{c['caught_by_structure_check']} |")
    out += ["", f"Unique ids present: {sr['unique_present']}, caught by the structure check: "
            f"{sr['unique_caught_by_structure_check']}.", ""]
    other_nonnp = sorted(n for n, c in ISSUE_CLASSES.items() if c == "nonnp-other")
    out.append(f"Issues of class nonnp-other: {other_nonnp if other_nonnp else 'none'}.")
    return "\n".join(out) + "\n"


def _structure_report_ids(snap: Snapshot) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for num in STRUCTURE_REPORT_ISSUES:
        issue = next((i for i in snap.issues if i["number"] == num), None)
        if issue is None:
            continue
        ids = _ids_in(issue["body"])
        for c in snap.comments:
            if c["issue_number"] == num:
                ids.extend(_ids_in(c["body"]))
        out[num] = list(dict.fromkeys(ids))
    return out


def run_build(
    dump_path: str | Path,
    snapshot_dir: str | Path,
    out_dir: str | Path,
    expect_dump_sha256: str | None = None,
    workers: int = 1,
    limit: int | None = None,
    sibling_policy: str = "remove-all",
    allow_other_dump: bool = False,
) -> dict:
    """Build removal table, clean table, status lookup, counts, manifest and provenance.

    The dump must be the pinned December 2026 release (``DUMP_BYTES``, ``DUMP_SHA256``, D-09)
    unless another checksum is expected explicitly, ``allow_other_dump`` is set, or a
    ``limit`` marks a smoke run.
    """
    from rdkit import rdBase

    if sibling_policy not in SIBLING_POLICIES:
        raise RemovalError(f"unknown sibling policy {sibling_policy!r}")
    out = Path(out_dir)
    if out.exists():
        raise RemovalError(f"{out} exists; refusing to overwrite")
    expect = expect_dump_sha256 or (
        None if (allow_other_dump or limit is not None) else DUMP_SHA256
    )
    if expect == DUMP_SHA256:
        size = Path(dump_path).stat().st_size
        if size != DUMP_BYTES:  # fail fast, before hashing 37 GB
            raise RemovalError(
                f"dump has {size} bytes, the pinned release has {DUMP_BYTES} (truncated or "
                "another dump?); pass --allow-other-dump to build from another dump"
            )
    started = _utc()
    dump = read_molecules(dump_path, limit=limit)
    if expect and dump.sha256 != expect:
        raise RemovalError(f"dump sha256 {dump.sha256} differs from the expected {expect}")
    snap = load_snapshot(snapshot_dir)
    unclassified = unclassified_issues(snap)
    if unclassified:
        listing = ", ".join(f"#{n} ({t!r}, {c} ids)" for n, t, c in unclassified)
        raise RemovalError(f"issues mentioning COCONUT ids without a class: {listing}")
    lists = extract_lists(snap)
    kept = extract_lichen_kept(snap)
    lichen = {
        (r.get("identifier") or "").strip(): r
        for r in _read_csv(snap, "lichen_database_entries.csv", _LICHEN_COLUMNS)
    }
    checks = check_entries(dump.entries, workers)
    res = build_removal(dump, checks, lists, kept, _structure_report_ids(snap), workers,
                        sibling_policy, lichen)

    out.mkdir(parents=True)
    removed_path = out / "coconut-removed-entries.tsv.gz"
    _write_tsv(removed_path, REMOVED_COLUMNS, res.removed_rows)
    _write_tsv(out / "coconut-clean.tsv.gz", CLEAN_COLUMNS, res.clean_rows)
    _write_tsv(out / "coconut-status-lookup.tsv.gz", STATUS_COLUMNS, res.status_rows)
    counts = res.counts
    (out / "counts.json").write_text(json.dumps(counts, indent=1, sort_keys=True) + "\n",
                                     encoding="utf-8")
    (out / "counts.md").write_text(_counts_markdown(counts, snap.meta), encoding="utf-8")
    removed_sha = _sha256_file(removed_path)
    provenance = {
        "coconut_release": COCONUT_RELEASE,
        "coconut_dump_url": DUMP_URL,
        "coconut_dump_sha256": dump.sha256,
        "coconut_dump_bytes": str(dump.byte_count),
        "coconut_entries_approved": str(counts["approved_entries"]),
        "coconut_entries_removed": str(counts["removed"]["total"]),
        "coconut_entries_removed_flagged": str(counts["removed"]["flagged"]),
        "coconut_entries_removed_damaged": str(counts["removed"]["damaged_only"]),
        "coconut_entries_in_db": str(counts["clean"]["entries"]),
        "coconut_removal_list_sha256": removed_sha,
        "coconut_removal_snapshot_utc": snap.meta["snapshot_utc"],
        "coconut_removal_sibling_policy": sibling_policy,
        "coconut_rdkit_version": rdBase.rdkitVersion,
        "coconut_structure_source": (
            f"{COCONUT_RELEASE}: full SQL dump coconut-dump-12-2026.sql (sha256 {dump.sha256}), "
            "all approved entries minus the removals listed in table coconut_removed"
        ),
    }
    (out / "db-provenance.json").write_text(json.dumps(provenance, indent=1, sort_keys=True) + "\n",
                                            encoding="utf-8")
    manifest = {
        "dump": {
            "url": DUMP_URL, "expected_bytes": DUMP_BYTES, "expected_sha256": DUMP_SHA256,
            "etag": DUMP_ETAG, "last_modified": DUMP_LAST_MODIFIED,
            "read_bytes": dump.byte_count, "read_sha256": dump.sha256,
            "molecule_columns": dump.columns, "limit_molecules": limit,
            "checked_sha256": expect, "allow_other_dump": allow_other_dump,
        },
        "snapshot": snap.meta,
        "snapshot_json_sha256": _sha256_file(snap.directory / "snapshot.json"),
        "attachments_md5": snap.meta["attachments_md5"],
        "issue_classes": {str(n): c for n, c in sorted(ISSUE_CLASSES.items())},
        "list_rules": LIST_RULES,
        "sibling_policy": sibling_policy,
        "dump_tables_read": sorted(dump.tables_seen),
        "outputs_sha256": {
            p.name: _sha256_file(p) for p in sorted(out.iterdir()) if p.is_file()
        },
        "rdkit_version": rdBase.rdkitVersion,
        "python_version": sys.version.split()[0],
        "script_sha256": _sha256_file(__file__),
        "started_utc": started,
        "finished_utc": _utc(),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    snp = sub.add_parser("snapshot", help="freeze issues, comments and attachments")
    snp.add_argument("--out-dir", required=True)
    src = sub.add_parser("source", help="clean table -> aligned .smi and SDF")
    src.add_argument("--clean", required=True)
    src.add_argument("--out-smi", required=True)
    src.add_argument("--out-sdf", required=True)
    src.add_argument("--report", required=True)
    src.add_argument("--workers", type=int, default=1)
    bld = sub.add_parser("build", help="removal lists and clean table from the dump")
    bld.add_argument("--dump", required=True)
    bld.add_argument("--snapshot-dir", required=True)
    bld.add_argument("--out-dir", required=True)
    bld.add_argument("--expect-dump-sha256",
                     help="expected sha256 of the dump (default: the pinned December 2026 "
                     "release, which also fixes the byte count)")
    bld.add_argument("--allow-other-dump", action="store_true",
                     help="build from a dump other than the pinned release (no checksum check "
                     "unless --expect-dump-sha256 is given)")
    bld.add_argument("--workers", type=int, default=1)
    bld.add_argument("--limit-molecules", type=int)
    bld.add_argument("--sibling-policy", choices=SIBLING_POLICIES, default="remove-all",
                     help="constitution siblings that are not themselves on a list: remove all "
                     "(default) or keep those with own natural-origin evidence in the dump "
                     "(an organism linked to a citation)")
    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            fetch_snapshot(args.out_dir)
            return 0
        if args.command == "build":
            run_build(args.dump, args.snapshot_dir, args.out_dir, args.expect_dump_sha256,
                      args.workers, args.limit_molecules, args.sibling_policy,
                      args.allow_other_dump)
            return 0
        if Path(args.report).exists():
            raise RemovalError(f"{args.report} exists; refusing to overwrite")
        report = write_source(args.clean, args.out_smi, args.out_sdf, workers=args.workers)
        with open(args.report, "x", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
            fh.write("\n")
    except RemovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
