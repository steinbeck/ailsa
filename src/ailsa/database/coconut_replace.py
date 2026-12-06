"""Replace the COCONUT compound set of a reference database copy (D-10, D-15).

The cleaned December 2026 COCONUT set arrives as two gzip TSV tables written by
``scripts/build_coconut_removal_list.py``: the *clean* table (every entry that
survives the cleaning) and the *removed* table (every entry that was checked,
with its disposition). :func:`replace_coconut_compounds` swaps the COCONUT
compounds of a database *copy* for the clean set in one transaction, clears the
statistics that depend on them (``hose_stats``, ``bond_pair_stats``), fills the
``coconut_removed`` table with the removed entries and writes the provenance to
``schema_meta``. NMRShiftDB compounds and shifts, ``schema_version`` and
``user_version`` stay untouched. The live reference database is refused.

``compounds.smiles`` of a COCONUT row is the dump SMILES in the atom order of the
molblock the shifts were predicted on (not RDKit's canonical SMILES, which reorders
atoms): ``shifts.atom_index`` (1-based) is the atom number in this SMILES. Consumers
that need a canonical form canonicalise on the fly; the identity lookup reaches these
rows through their InChIKey.

Shifts for the new compounds are imported afterwards with
``ailsa database import-shiftpred``; statistics are rebuilt after that.
"""

from __future__ import annotations

import gzip
import hashlib
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

from ailsa.database.schema import (
    REBUILD_PARTS,
    REBUILD_PENDING_KEY,
    ensure_coconut_removed_table,
)
from ailsa.database.shiftpred_import import live_db_refusal

# schema_meta keys that describe the COCONUT shifts and the statistics this step clears
_STALE_META_WHERE = (
    "key LIKE 'shiftpred!_%' ESCAPE '!' OR key LIKE 'hose!_stats!_%' ESCAPE '!' "
    "OR key IN ('shifts_source', 'shifts_built_utc', 'coconut_shiftpred_skipped')"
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

REMOVED_DISPOSITION = "removed"
# Dispositions of rows that are removals; only these go into ``coconut_removed``. The second one
# marks a constitution sibling that is not itself on the list (removed by the D-06 expansion).
REMOVAL_DISPOSITIONS = (
    REMOVED_DISPOSITION,
    "removed by constitution, conflicts with list criterion",
)
# Dispositions of rows that document an entry without removing it (Zenodo file only).
KEPT_DISPOSITIONS = (
    "checked and kept",
    "checked and kept, removed by another list",
    "checked and kept, removed by the structure check",
    "kept: own natural-origin evidence (sibling of a flagged entry)",
    "kept: own natural-origin evidence (sibling of a flagged entry), "
    "removed by another list or the structure check",
    "not in dump",
)
INCHIKEY_LENGTH = 27


class CoconutReplaceError(Exception):
    """Validation failure while reading the tables or replacing the compounds."""


@dataclass
class CoconutReplaceReport:
    """Accounting of one replacement run."""

    coconut_compounds_deleted: int = 0
    coconut_shift_rows_deleted: int = 0
    hose_rows_deleted: int = 0
    bond_pair_rows_deleted: int = 0
    compounds_inserted: int = 0
    removed_rows_inserted: int = 0
    nmrshiftdb_compounds_before: int = 0
    nmrshiftdb_compounds_after: int = 0
    nmrshiftdb_shift_rows_before: int = 0
    nmrshiftdb_shift_rows_after: int = 0
    provenance_keys_written: list[str] = field(default_factory=list)
    stale_meta_keys_deleted: list[str] = field(default_factory=list)


def _open_text(path: Path) -> IO[str]:
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, encoding="utf-8")


def _rows(path: Path, columns: tuple[str, ...], label: str) -> list[dict[str, str]]:
    """Read a TSV with an exact header; every row has exactly ``len(columns)`` fields."""
    if not path.is_file():
        raise CoconutReplaceError(f"{label} table not found: {path}")
    out: list[dict[str, str]] = []
    try:
        with _open_text(path) as fh:
            header = fh.readline().rstrip("\n").rstrip("\r").split("\t")
            if tuple(header) != columns:
                raise CoconutReplaceError(
                    f"{label} table {path}: header {header} differs from the contract "
                    f"{list(columns)}"
                )
            for lineno, raw in enumerate(fh, start=2):
                line = raw.rstrip("\n").rstrip("\r")
                if not line:
                    continue
                fields = line.split("\t")
                if len(fields) != len(columns):
                    raise CoconutReplaceError(
                        f"{label} table line {lineno}: {len(fields)} fields, "
                        f"expected {len(columns)}"
                    )
                out.append(dict(zip(columns, fields, strict=True)))
    except (OSError, EOFError, UnicodeDecodeError) as exc:
        raise CoconutReplaceError(f"{label} table {path} unreadable: {exc}") from exc
    return out


def _int(value: str, what: str, where: str) -> int:
    try:
        return int(value)
    except ValueError as exc:
        raise CoconutReplaceError(f"{where}: {what} is not an integer: {value!r}") from exc


def read_clean_table(path: str | Path) -> list[tuple[str, str, str, str, int]]:
    """Validated clean rows as (name, smiles, formula, inchi_key, carbon_count).

    ``smiles`` is the dump SMILES (column ``dump_smiles``), not the canonical form: its parse
    order is the atom order of the molblock the shifts were predicted on, so the 1-based
    ``shifts.atom_index`` of a COCONUT row is the atom number in this SMILES.
    """
    rows = _rows(Path(path), CLEAN_COLUMNS, "clean")
    seen: set[str] = set()
    out: list[tuple[str, str, str, str, int]] = []
    for n, r in enumerate(rows, start=1):
        where = f"clean row {n}"
        ident = r["identifier"].strip()
        if not ident:
            raise CoconutReplaceError(f"{where}: empty identifier")
        if ident in seen:
            raise CoconutReplaceError(f"{where}: identifier {ident} appears more than once")
        seen.add(ident)
        key = r["inchi_key"].strip()
        if len(key) != INCHIKEY_LENGTH:
            raise CoconutReplaceError(f"{where} ({ident}): InChIKey {key!r} is not 27 characters")
        if not r["dump_smiles"]:
            raise CoconutReplaceError(f"{where} ({ident}): empty dump SMILES")
        if not r["formula"]:
            raise CoconutReplaceError(f"{where} ({ident}): empty formula")
        _int(r["molecule_id"], "molecule_id", where)
        carbons = _int(r["carbon_count"], "carbon_count", where)
        out.append((ident, r["dump_smiles"], r["formula"], key, carbons))
    return out


def read_removed_table(
    path: str | Path,
) -> list[tuple[str, int | None, str, str, str, str, str, int]]:
    """Validated rows whose disposition is a removal (:data:`REMOVAL_DISPOSITIONS`).

    Returns tuples (coconut_id, molecule_id, inchi_key, inchi_key_block1, issue, reason,
    source_list, via_constitution). Rows of one entry with the same issue and reason
    (two lists) are merged; their source lists are joined with ``;``. Rows that document a
    kept or absent entry (:data:`KEPT_DISPOSITIONS`, ``<status> in dump``) are skipped; an
    unknown disposition is an error, so builder and importer cannot drift apart silently.
    """
    rows = _rows(Path(path), REMOVED_COLUMNS, "removed")
    merged: dict[tuple[str, str, str], list[object]] = {}
    for n, r in enumerate(rows, start=1):
        where = f"removed row {n}"
        disp = r["disposition"]
        if disp not in REMOVAL_DISPOSITIONS:
            if disp in KEPT_DISPOSITIONS or disp.endswith(" in dump"):
                continue
            raise CoconutReplaceError(f"{where}: unknown disposition {disp!r}")
        cid = r["coconut_id"].strip()
        if not cid:
            raise CoconutReplaceError(f"{where}: empty coconut_id")
        if not r["issue"] or not r["reason"]:
            raise CoconutReplaceError(f"{where} ({cid}): empty issue or reason")
        mol = r["molecule_id"].strip()
        mol_id = _int(mol, "molecule_id", where) if mol else None
        via = _int(r["via_constitution"], "via_constitution", where)
        key = (cid, r["issue"], r["reason"])
        if key in merged:
            current = merged[key]
            lists = [s for s in str(current[6]).split(";") if s]
            if r["source_list"] and r["source_list"] not in lists:
                lists.append(r["source_list"])
            current[6] = ";".join(lists)
            current[7] = max(int(str(current[7])), via)
        else:
            merged[key] = [
                cid,
                mol_id,
                r["inchi_key"],
                r["inchi_key_block1"],
                r["issue"],
                r["reason"],
                r["source_list"],
                via,
            ]
    return [
        (
            str(v[0]),
            v[1] if isinstance(v[1], int) else None,
            str(v[2]),
            str(v[3]),
            str(v[4]),
            str(v[5]),
            str(v[6]),
            int(str(v[7])),
        )
        for v in merged.values()
    ]


def _count(conn: sqlite3.Connection, sql: str) -> int:
    row = conn.execute(sql).fetchone()
    return int(row[0])


def _sha256_file(path: Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def check_same_run(
    clean: list[tuple[str, str, str, str, int]],
    removed: list[tuple[str, int | None, str, str, str, str, str, int]],
    removed_path: Path,
    provenance: dict[str, str],
) -> None:
    """Refuse a clean table, removal table and provenance that come from different runs.

    The removal table must have the sha256 the provenance names
    (``coconut_removal_list_sha256``), the clean table the size it names
    (``coconut_entries_in_db``), and no identifier may be both clean and removed.
    """
    pinned = provenance.get("coconut_removal_list_sha256")
    if pinned is not None and pinned != _sha256_file(removed_path):
        raise CoconutReplaceError(
            "removal table does not match coconut_removal_list_sha256 of the provenance "
            "(tables and provenance from different runs?)"
        )
    in_db = provenance.get("coconut_entries_in_db")
    if in_db is not None:
        try:
            expected = int(str(in_db))
        except ValueError as exc:
            raise CoconutReplaceError(
                f"provenance coconut_entries_in_db is not a number: {in_db!r}"
            ) from exc
        if expected != len(clean):
            raise CoconutReplaceError(
                f"clean table has {len(clean)} entries, the provenance names {expected} "
                "(tables and provenance from different runs?)"
            )
    both = sorted({c[0] for c in clean} & {r[0] for r in removed})
    if both:
        raise CoconutReplaceError(
            f"{len(both)} identifier(s) are both clean and removed, e.g. {both[0]}"
        )


def replace_coconut_compounds(
    db_path: str | Path,
    clean_path: str | Path,
    removed_path: str | Path,
    provenance: dict[str, str],
    batch_size: int = 50000,
) -> CoconutReplaceReport:
    """Replace the COCONUT compound set of a database copy with the cleaned set.

    Deletes COCONUT shifts and compounds and clears ``hose_stats`` and
    ``bond_pair_stats`` (both are rebuilt later; clearing them here keeps the bond-pair
    invariant of the later shift import satisfied), fills ``coconut_removed``, inserts the
    clean entries and writes the provenance, all in one transaction (the ``coconut_removed``
    DDL included). Any failure rolls everything back. The ``schema_meta`` keys that describe
    the cleared shifts and statistics (``shiftpred_*``, ``hose_stats_*``, ``shifts_source``,
    ``shifts_built_utc``, ``coconut_shiftpred_skipped``) are deleted, and the marker
    ``coconut_rebuild_pending`` names the parts still to rebuild; import-shiftpred, the
    hose_stats install and generate-bond-pairs each remove their part.

    Args:
        db_path: Database copy to modify (the live reference DB is refused).
        clean_path: Clean COCONUT table (gzip or plain TSV).
        removed_path: Removal table (gzip or plain TSV); only rows with a removal
            disposition (:data:`REMOVAL_DISPOSITIONS`) are stored.
        provenance: Keys and values written verbatim into ``schema_meta``.
        batch_size: Rows per ``executemany`` call.

    Raises:
        CoconutReplaceError: on any validation failure (database left unchanged).
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        raise CoconutReplaceError(f"database not found: {db_path}")
    refusal = live_db_refusal(db_path)
    if refusal is not None:
        raise CoconutReplaceError(refusal)

    clean = read_clean_table(clean_path)
    removed = read_removed_table(removed_path)
    check_same_run(clean, removed, Path(removed_path), provenance)

    report = CoconutReplaceReport()
    conn = sqlite3.connect(str(db_path))
    try:
        version_before = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        user_before = conn.execute("PRAGMA user_version").fetchone()

        nmr_c = "SELECT COUNT(*) FROM compounds WHERE source != 'coconut'"
        nmr_s = (
            "SELECT COUNT(*) FROM shifts WHERE compound_id IN "
            "(SELECT id FROM compounds WHERE source != 'coconut')"
        )
        report.nmrshiftdb_compounds_before = _count(conn, nmr_c)
        report.nmrshiftdb_shift_rows_before = _count(conn, nmr_s)

        conn.execute("BEGIN")
        try:
            # DDL inside the transaction: a failed run leaves no new table behind
            ensure_coconut_removed_table(conn, commit=False)
            # provenance of the data cleared here goes with it; the marker names what the
            # later steps still have to rebuild (each removes its part)
            report.stale_meta_keys_deleted = [
                str(r[0])
                for r in conn.execute(
                    f"SELECT key FROM schema_meta WHERE {_STALE_META_WHERE} ORDER BY key"
                )
            ]
            conn.execute(f"DELETE FROM schema_meta WHERE {_STALE_META_WHERE}")
            conn.execute(
                "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
                (REBUILD_PENDING_KEY, " ".join(REBUILD_PARTS)),
            )
            report.coconut_shift_rows_deleted = conn.execute(
                "DELETE FROM shifts WHERE compound_id IN "
                "(SELECT id FROM compounds WHERE source = 'coconut')"
            ).rowcount
            report.coconut_compounds_deleted = conn.execute(
                "DELETE FROM compounds WHERE source = 'coconut'"
            ).rowcount
            report.hose_rows_deleted = conn.execute("DELETE FROM hose_stats").rowcount
            report.bond_pair_rows_deleted = conn.execute("DELETE FROM bond_pair_stats").rowcount
            conn.execute("DELETE FROM coconut_removed")

            sql = (
                "INSERT INTO compounds (name, smiles, formula, formula_normalized, inchi, "
                "inchi_key, carbon_count, source) VALUES (?, ?, ?, ?, '', ?, ?, 'coconut')"
            )
            batch: list[tuple[object, ...]] = []
            for name, smiles, formula, key, carbons in clean:
                batch.append((name, smiles, formula, formula, key, carbons))
                if len(batch) >= batch_size:
                    conn.executemany(sql, batch)
                    batch.clear()
            if batch:
                conn.executemany(sql, batch)
            report.compounds_inserted = len(clean)

            conn.executemany(
                "INSERT INTO coconut_removed (coconut_id, molecule_id, inchi_key, "
                "inchi_key_block1, issue, reason, source_list, via_constitution) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                removed,
            )
            report.removed_rows_inserted = len(removed)

            report.nmrshiftdb_compounds_after = _count(conn, nmr_c)
            report.nmrshiftdb_shift_rows_after = _count(conn, nmr_s)
            if report.nmrshiftdb_compounds_after != report.nmrshiftdb_compounds_before:
                raise CoconutReplaceError("NMRShiftDB compound count changed; rolled back")
            if report.nmrshiftdb_shift_rows_after != report.nmrshiftdb_shift_rows_before:
                raise CoconutReplaceError("NMRShiftDB shift row count changed; rolled back")
            if (
                _count(conn, "SELECT COUNT(*) FROM compounds WHERE source = 'coconut'")
                != len(clean)
            ):
                raise CoconutReplaceError("COCONUT compound count differs from the clean table")
            if _count(conn, "SELECT COUNT(*) FROM coconut_removed") != len(removed):
                raise CoconutReplaceError("removal table row count differs from the input")

            for key_name, value in provenance.items():
                conn.execute(
                    "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
                    (key_name, str(value)),
                )
                report.provenance_keys_written.append(key_name)

            version_after = conn.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            user_after = conn.execute("PRAGMA user_version").fetchone()
            if version_after != version_before or user_after != user_before:
                raise CoconutReplaceError("schema_version or user_version changed; rolled back")
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()
    return report
