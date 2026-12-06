"""Import of the derived shiftpred shift SDF into a reference database copy.

The derived SDF (see ``scripts/build_shift_sdf.py``) carries, per record, aligned
single-line lists ``SHIFTPRED_ATOMS`` (1-based molfile atom numbers),
``SHIFTPRED_SHIFTS``, ``SHIFTPRED_SIGMA``, ``SHIFTPRED_STATUS``,
``SHIFTPRED_SUPPORT`` and ``CARBON_H_COUNT``. :func:`replace_coconut_shifts`
replaces every COCONUT shift row of a database *copy* with these values and
records the provenance in ``schema_meta``. NMRShiftDB rows, compounds and
``bond_pair_stats`` stay untouched; the schema version label is never changed.
"""

from __future__ import annotations

import gzip
import os
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ailsa.database.finder import DatabaseFinder
from ailsa.database.schema import clear_rebuild_pending, migrate_shifts_add_shiftpred_columns


class ShiftImportError(Exception):
    """Validation failure while reading or importing the derived SDF."""


@dataclass
class DerivedRecord:
    """One record of the derived SDF."""

    name: str
    atoms: list[int]
    shifts: list[float]
    sigmas: list[float | None]
    statuses: list[str]
    supports: list[int | None]
    h_counts: list[int | None]
    elements: list[str] = field(default_factory=list)  # symbol of atom i+1


@dataclass
class ImportReport:
    """Accounting of one import run."""

    records_read: int = 0
    records_unmatched: int = 0
    rows_deleted: int = 0
    rows_inserted: int = 0
    compounds_without_shifts: int = 0
    rows_by_status: dict[str, int] = field(default_factory=dict)
    nmrshiftdb_rows_before: int = 0
    nmrshiftdb_rows_after: int = 0
    bond_pair_rows_before: int = 0
    bond_pair_rows_after: int = 0
    provenance_keys_written: list[str] = field(default_factory=list)


def _open_text(path: Path):  # type: ignore[no-untyped-def]
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, encoding="utf-8")


def _split(value: str) -> list[str]:
    return value.split(";") if value else []


def _opt_float(text: str) -> float | None:
    return float(text) if text.strip() else None


def _opt_int(text: str) -> int | None:
    return int(text) if text.strip() else None


def _build_record(lines: list[str]) -> DerivedRecord:
    """Parse one SDF record (lines without the ``$$$$`` terminator)."""
    props: dict[str, str] = {}
    end_idx = next((i for i, ln in enumerate(lines) if ln.startswith("M  END")), None)
    if end_idx is None or len(lines) < 4:
        raise ShiftImportError(f"record '{lines[0].strip() if lines else ''}': no molblock end")
    title = lines[0].strip()

    i = end_idx + 1
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("> <") and ">" in ln[3:]:
            key = ln[3 : ln.index(">", 3)]
            i += 1
            value_lines = []
            while i < len(lines) and lines[i].strip() != "":
                value_lines.append(lines[i])
                i += 1
            props[key] = "\n".join(value_lines)
        i += 1

    name = props.get("COCONUT_ID", title).strip()
    counts = lines[3]
    try:
        n_atoms = int(counts[0:3])
    except ValueError as exc:
        raise ShiftImportError(f"record {name}: bad counts line") from exc
    elements = [lines[4 + k].split()[3] for k in range(n_atoms)]

    try:
        atoms = [int(x) for x in _split(props.get("SHIFTPRED_ATOMS", ""))]
        shifts = [float(x) for x in _split(props.get("SHIFTPRED_SHIFTS", ""))]
        sigmas = [_opt_float(x) for x in _split(props.get("SHIFTPRED_SIGMA", ""))]
        statuses = _split(props.get("SHIFTPRED_STATUS", ""))
        supports = [_opt_int(x) for x in _split(props.get("SHIFTPRED_SUPPORT", ""))]
        hcounts = [_opt_int(x) for x in _split(props.get("CARBON_H_COUNT", ""))]
    except ValueError as exc:
        raise ShiftImportError(f"record {name}: non-numeric list entry ({exc})") from exc

    lengths = {
        len(atoms),
        len(shifts),
        len(sigmas),
        len(statuses),
        len(supports),
        len(hcounts),
    }
    if len(lengths) != 1:
        raise ShiftImportError(
            f"record {name}: aligned lists differ in length "
            f"(atoms {len(atoms)}, shifts {len(shifts)}, sigma {len(sigmas)}, "
            f"status {len(statuses)}, support {len(supports)}, h_count {len(hcounts)})"
        )
    return DerivedRecord(name, atoms, shifts, sigmas, statuses, supports, hcounts, elements)


def read_derived_sdf(path: str | Path) -> Iterator[DerivedRecord]:
    """Iterate over the records of a derived SDF (plain or ``.gz``)."""
    buf: list[str] = []
    with _open_text(Path(path)) as fh:
        for raw in fh:
            line = raw.rstrip("\n").rstrip("\r")
            if line.startswith("$$$$"):
                if buf:
                    yield _build_record(buf)
                buf = []
            else:
                buf.append(line)
    if any(ln.strip() for ln in buf):
        yield _build_record(buf)


def live_db_refusal(db_path: str | Path) -> str | None:
    """Why a rebuild step must not write ``db_path``, or None when it is a separate copy.

    Refuses the live reference database, also reached through a symlink or another hard-linked
    name (``os.path.samefile``), and any file with more than one hard link: writing through one
    name changes every other name too, e.g. a baseline database kept for comparisons.
    """
    path = Path(db_path)
    if not path.exists():
        return None
    live = DatabaseFinder.find_derep_database()
    if live is not None and Path(live).exists() and os.path.samefile(path, live):
        return (
            f"refusing to write the live reference database {live}; "
            "build on a copy and swap it in afterwards"
        )
    links = path.stat().st_nlink
    if links > 1:
        return (
            f"refusing to write {path}: it has {links} hard links, so writing it would also "
            "change the other names (for example a baseline database). Make a real copy "
            "(cp, not ln) and build on that"
        )
    return None


def replace_coconut_shifts(
    db_path: str | Path,
    sdf_path: str | Path,
    provenance: dict[str, str],
    batch_size: int = 50000,
    *,
    max_unmatched: int = 0,
    allow_partial: bool = False,
) -> ImportReport:
    """Replace all COCONUT shift rows of a database copy with the derived values.

    The import is refused (and rolled back) unless the derived SDF covers the database: no
    record name twice, at most ``max_unmatched`` records without a COCONUT compound, and no more
    compounds left without shifts than the merge skipped (``coconut_shiftpred_skipped``). A
    provenance marked ``partial`` (a ``--limit-records`` smoke merge) needs ``allow_partial``.

    Args:
        db_path: Database copy to modify (the live reference DB is refused).
        sdf_path: Derived shift SDF.
        provenance: Keys and values written verbatim into ``schema_meta``.
        batch_size: Rows per ``executemany`` call.
        max_unmatched: Derived records allowed to match no COCONUT compound.
        allow_partial: Accept a partial derived SDF (smoke runs on scratch copies only).

    Returns:
        Accounting of the import.

    Raises:
        ShiftImportError: on any validation failure (database left unchanged).
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        raise ShiftImportError(f"database not found: {db_path}")
    partial = str(provenance.get("partial", "")).strip().lower() == "true"
    if partial and not allow_partial:
        raise ShiftImportError(
            "the provenance marks a partial derived SDF (a --limit-records smoke merge); "
            "it would leave most COCONUT compounds without shifts. Merge the full source, "
            "or pass --allow-partial for a scratch copy"
        )
    refusal = live_db_refusal(db_path)
    if refusal is not None:
        raise ShiftImportError(refusal)

    report = ImportReport()
    conn = sqlite3.connect(str(db_path))
    try:
        migrate_shifts_add_shiftpred_columns(conn)
        version_before = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()

        rows = conn.execute("SELECT id, name FROM compounds WHERE source = 'coconut'").fetchall()
        id_by_name: dict[str, int] = {}
        for cid, name in rows:
            if name in id_by_name:
                raise ShiftImportError(f"COCONUT compound name not unique: {name}")
            id_by_name[name] = cid

        report.nmrshiftdb_rows_before = conn.execute(
            "SELECT COUNT(*) FROM shifts WHERE compound_id IN "
            "(SELECT id FROM compounds WHERE source != 'coconut')"
        ).fetchone()[0]
        report.bond_pair_rows_before = conn.execute(
            "SELECT COUNT(*) FROM bond_pair_stats"
        ).fetchone()[0]

        conn.execute("BEGIN")
        try:
            report.rows_deleted = conn.execute(
                "DELETE FROM shifts WHERE compound_id IN "
                "(SELECT id FROM compounds WHERE source = 'coconut')"
            ).rowcount

            batch: list[tuple[object, ...]] = []
            matched: set[int] = set()
            sql = (
                "INSERT INTO shifts (compound_id, atom_index, shift_ppm, hydrogen_count, "
                "sigma, status, support) VALUES (?, ?, ?, ?, ?, ?, ?)"
            )
            for rec in read_derived_sdf(sdf_path):
                report.records_read += 1
                cid = id_by_name.get(rec.name)
                if cid is None:
                    report.records_unmatched += 1
                    continue
                if cid in matched:
                    raise ShiftImportError(
                        f"record {rec.name} appears more than once in the derived SDF; "
                        "its shifts would be inserted twice. Rolled back"
                    )
                matched.add(cid)
                for k, atom in enumerate(rec.atoms):
                    if atom < 1 or atom > len(rec.elements):
                        raise ShiftImportError(f"record {rec.name}: atom {atom} out of range")
                    if rec.elements[atom - 1] != "C":
                        raise ShiftImportError(
                            f"record {rec.name}: atom {atom} is "
                            f"{rec.elements[atom - 1]}, not carbon"
                        )
                    batch.append(
                        (
                            cid,
                            atom,
                            rec.shifts[k],
                            rec.h_counts[k],
                            rec.sigmas[k],
                            rec.statuses[k],
                            rec.supports[k],
                        )
                    )
                    report.rows_inserted += 1
                    st = rec.statuses[k]
                    report.rows_by_status[st] = report.rows_by_status.get(st, 0) + 1
                    if len(batch) >= batch_size:
                        conn.executemany(sql, batch)
                        batch.clear()
            if batch:
                conn.executemany(sql, batch)
            report.compounds_without_shifts = len(id_by_name) - len(matched)
            if report.records_unmatched > max_unmatched:
                raise ShiftImportError(
                    f"{report.records_unmatched} derived records match no COCONUT compound of "
                    f"the database (allowed: {max_unmatched}); wrong SDF or wrong database? "
                    "Rolled back. If the number is expected, pass --max-unmatched N"
                )
            skipped = provenance.get("coconut_shiftpred_skipped")
            if skipped is not None and not partial:
                try:
                    n_skipped = int(str(skipped))
                except ValueError as exc:
                    raise ShiftImportError(
                        f"provenance coconut_shiftpred_skipped is not a number: {skipped!r}"
                    ) from exc
                if report.compounds_without_shifts > n_skipped:
                    raise ShiftImportError(
                        f"{report.compounds_without_shifts} COCONUT compounds would be left "
                        f"without shifts, but the merge skipped only {n_skipped} records: the "
                        "derived SDF does not cover the database. Rolled back"
                    )

            report.nmrshiftdb_rows_after = conn.execute(
                "SELECT COUNT(*) FROM shifts WHERE compound_id IN "
                "(SELECT id FROM compounds WHERE source != 'coconut')"
            ).fetchone()[0]
            report.bond_pair_rows_after = conn.execute(
                "SELECT COUNT(*) FROM bond_pair_stats"
            ).fetchone()[0]
            if report.nmrshiftdb_rows_after != report.nmrshiftdb_rows_before:
                raise ShiftImportError("NMRShiftDB shift row count changed; rolled back")
            if report.bond_pair_rows_after != report.bond_pair_rows_before:
                raise ShiftImportError("bond_pair_stats row count changed; rolled back")

            for key, value in provenance.items():
                conn.execute(
                    "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
                    (key, str(value)),
                )
                report.provenance_keys_written.append(key)
            if not partial:
                clear_rebuild_pending(conn, "shifts")
            version_after = conn.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            if version_after != version_before:
                raise ShiftImportError("schema_version changed; rolled back")
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()
    return report
