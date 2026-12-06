#!/usr/bin/env python3
"""Clean the COCONUT December 2026 SQL dump into the structure source of the AILSA reference DB.

Purpose
  Build the removal list, the clean table and the source files (``.smi`` for shiftpred, SDF for
  the merge) for the reference database from the COCONUT PostgreSQL text dump
  (``COPY public.molecules ... FROM stdin;``) and, later, the Steinbeck-Lab/coconut issues.

Subcommands
  source     clean table -> aligned ``.smi`` and SDF (this file, Plan 01)
  snapshot   issue snapshot (added by Plan 05)
  build      removal lists and clean table from the dump (added by Plan 05)

Inputs and outputs
  ``source --clean PATH --out-smi PATH --out-sdf PATH --report PATH [--workers N]`` reads the
  gzip TSV clean table (header = CLEAN_COLUMNS) and writes ``<dump SMILES> <identifier>`` lines
  and an SDF in identical order (title line = identifier; DUMP_SMILES and DUMP_INCHIKEY
  properties), plus ``source-report.json``.

Accounting rule
  Every approved entry of the dump is either in the clean table or listed in a removal list with
  a reason. Damage rules (per entry): no identifier, unparseable, counter-ion, multi-component,
  radical, InChIKey mismatch (constitution), InChIKey mismatch (stereo layer). More than 120
  heavy atoms is a flag only: the entry stays, without shifts.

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


def _unescape_match(m: re.Match[str]) -> str:
    g = m.group(1)
    if g[0] == "x" and len(g) > 1:
        return chr(int(g[1:], 16))
    if g[0] in "01234567":
        return chr(int(g, 8))
    return _SIMPLE.get(g, g)


def unescape_copy_field(text: str) -> str | None:
    """Undo PostgreSQL COPY text escapes; ``\\N`` alone is NULL."""
    if text == "\\N":
        return None
    if "\\" not in text:
        return text
    return _ESCAPE_RE.sub(_unescape_match, text)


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
}


def read_molecules(path: str | Path, *, limit: int | None = None) -> DumpRead:
    """Stream the dump once: hash the whole file, collect every molecule row (all statuses)."""
    sha = hashlib.sha256()
    nbytes = 0
    entries: list[DumpEntry] = []
    status_counts: dict[str, int] = {}
    collections: dict[int, str] = {}
    mol_coll: dict[int, list[int]] = {}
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
            else:
                mol_coll.setdefault(int(row["molecule_id"] or 0), []).append(
                    int(row["collection_id"] or 0)
                )
    if not mol_columns:
        raise RemovalError("no COPY public.molecules block in the dump")
    return DumpRead(
        entries, status_counts, nbytes, sha.hexdigest(), mol_columns, collections, mol_coll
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
    if key[:14] != stored_key[:14]:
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
    """Ordered unique COCONUT ids in ``text`` (regex only)."""
    return list(dict.fromkeys(ID_RE.findall(text or "")))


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
        for n in range(1, 2000):
            page = fetcher(f"repos/{REPO}/{query}&per_page=100&page={n}")
            if not page:
                return items
            (out / "raw" / f"{kind}-{n:04d}.json").write_text(
                json.dumps(page, sort_keys=True), encoding="utf-8"
            )
            items.extend(page)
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
    """Read every locked removal list from the snapshot (D-02..D-07a)."""
    by_number = {i["number"]: i for i in snap.issues}
    out: dict[str, ListExtract] = {}
    for key, rule in LIST_RULES.items():
        src = rule["from"]
        issue = by_number.get(rule["issue"])
        body_ids = _ids_in(issue["body"]) if issue else []
        mine = [c for c in snap.comments if c["issue_number"] == rule["issue"]]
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
        out[key] = ListExtract(key, ids, rule["reason"], rule["source_list"], elsewhere,
                               issue is not None)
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
    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            fetch_snapshot(args.out_dir)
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
