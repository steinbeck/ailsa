"""CLI commands for database management."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
import zipfile
from pathlib import Path

import click
import requests
from click.core import ParameterSource

from ailsa.database import DatabaseImporter, DatabaseManager
from ailsa.database.finder import DatabaseFinder

# Pre-built database from Figshare.
# Use the canonical ndownloader host: it 302-redirects to a presigned S3 URL
# for the archive. The figshare.com/ndownloader/... path instead returns
# HTTP 202 ("Accepted", body empty) while the file is staged, which
# requests treats as success -> a 0-byte download.
DATABASE_DOI = "10.6084/m9.figshare.31073554"
DATABASE_URL = "https://ndownloader.figshare.com/files/72269005"
DATABASE_SIZE_MB = 987  # Compressed size
FIGSHARE_API_URL = "https://api.figshare.com/v2/articles/31073554"
DATABASE_ARCHIVE_NAME = "ailsa-derep.db.zip"
# md5 of the prepared current archive (ailsa-derep.db.zip). Used whenever the figshare API
# gives no checksum, so nothing is ever extracted unverified. This is the md5 of the
# figshare version-6 archive (staged, not yet published). DATABASE_URL still names the
# version-5 file (id 72269005) until the owner publishes version 6, so the md5 check fails
# loudly (never silently accepts the old archive) until the URL is switched to the new file.
DATABASE_MD5 = "d13ad76a9012df8f0a66ad81e804bac9"  # rebuilt version-6 archive
# PKG-05: the default output/lookup path uses the new filename, but an
# existing data/reference/lucy-ng-derep.db keeps resolving — see
# DatabaseFinder.resolve_default_derep_path() and its uses below.
DEFAULT_DB_PATH = DatabaseFinder.DEFAULT_DB_PATH


@click.group()
def database() -> None:
    """Database management commands."""


def _resolve_download() -> tuple[str, str, int | None]:
    """Ask the figshare API for the current archive.

    Returns (download_url, expected_md5, size_in_bytes); the md5 is never
    missing. Only the file named DATABASE_ARCHIVE_NAME is taken: an item
    that lists other files but not this one is an error (ClickException).
    When the API cannot be used, a one-line note goes to stderr and the
    fixed URL is returned with the pinned DATABASE_MD5; the same pinned
    md5 applies when the API entry carries no checksum.
    """
    fallback = (DATABASE_URL, DATABASE_MD5, None)
    note = "using the fixed download URL, verified against the pinned md5."
    try:
        response = requests.get(FIGSHARE_API_URL, timeout=30)
        if response.status_code != 200:
            click.echo(
                f"Note: figshare API returned HTTP {response.status_code}; {note}", err=True
            )
            return fallback
        files = [f for f in response.json().get("files", []) if isinstance(f, dict)]
    except (requests.RequestException, ValueError, AttributeError) as e:
        click.echo(f"Note: figshare API not usable ({e}); {note}", err=True)
        return fallback
    named = [f for f in files if f.get("name") == DATABASE_ARCHIVE_NAME]
    if len(named) != 1:
        listed = ", ".join(sorted(str(f.get("name")) for f in files)) or "none"
        raise click.ClickException(
            f"The figshare item lists {len(named)} files named {DATABASE_ARCHIVE_NAME} "
            f"(files: {listed}); refusing to pick another archive."
        )
    chosen = named[0]
    url = chosen.get("download_url")
    if not url:
        click.echo(f"Note: figshare API entry has no download_url; {note}", err=True)
        return fallback
    size = chosen.get("size")
    return (
        str(url),
        str(chosen.get("computed_md5") or DATABASE_MD5),
        int(size) if size else None,
    )


def _extract_db(zip_path: Path, output: Path) -> None:
    """Extract the archive's single .db member to a temporary file next to
    ``output`` and replace ``output`` only after the copy succeeded, so a
    failed extraction leaves an existing database untouched."""
    import os
    import tempfile

    with zipfile.ZipFile(zip_path) as zf:
        members = [
            name
            for name in zf.namelist()
            if name.endswith(".db") and not name.startswith("__MACOSX")
        ]
        if len(members) != 1:
            raise click.ClickException(
                f"The archive holds {len(members)} .db files "
                f"({', '.join(members) or 'none'}); expected exactly one."
            )
        fd, tmp_name = tempfile.mkstemp(
            dir=output.parent, prefix=f".{output.name}.", suffix=".part"
        )
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as f_out, zf.open(members[0]) as f_in:
                shutil.copyfileobj(f_in, f_out)
            os.replace(tmp, output)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise


@database.command()
@click.option(
    "--nmrshiftdb",
    type=click.Path(exists=True, path_type=Path),
    help="Path to NMRShiftDB SD file",
)
@click.option(
    "--coconut",
    type=click.Path(exists=True, path_type=Path),
    help="Path to COCONUT SD file",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=Path(DatabaseFinder.NEW_DB_NAME),
    help=f"Output database path (default: {DatabaseFinder.NEW_DB_NAME})",
)
@click.option(
    "--batch-size",
    default=1000,
    type=int,
    help="Batch size for inserts (default: 1000)",
)
@click.option(
    "--limit",
    "-n",
    type=int,
    default=None,
    help="Limit number of compounds to import (for testing)",
)
def build(
    nmrshiftdb: Path | None,
    coconut: Path | None,
    output: Path,
    batch_size: int,
    limit: int | None,
) -> None:
    """Build compound database from SDF files.

    Import compounds from NMRShiftDB and/or COCONUT SDF files into
    a SQLite database for fast formula-based lookup.

    Examples:

        ailsa database build --nmrshiftdb data/reference/nmrshiftdb2withsignals.sd

        ailsa database build --coconut data/reference/predicted_coconut.sdf -o coconut.db

        ailsa database build --nmrshiftdb nmrshiftdb.sd --coconut coconut.sdf -o all.db
    """
    if not nmrshiftdb and not coconut:
        raise click.UsageError("At least one of --nmrshiftdb or --coconut is required")

    click.echo(f"Creating database: {output}")
    if limit:
        click.echo(f"  Limit: {limit:,} compounds per source")

    with DatabaseManager(output) as db:
        db.create_tables()
        importer = DatabaseImporter(db)

        if nmrshiftdb:
            click.echo(f"\nImporting NMRShiftDB from: {nmrshiftdb}")

            def nmrshiftdb_progress(current: int, total: int) -> None:
                if current % 1000 == 0 or current == total:
                    pct = (current / total) * 100 if total > 0 else 0
                    click.echo(f"  Progress: {current:,}/{total:,} ({pct:.1f}%)", nl=False)
                    click.echo("\r", nl=False)

            result = importer.import_nmrshiftdb(
                nmrshiftdb,
                batch_size=batch_size,
                progress_callback=nmrshiftdb_progress,
                limit=limit,
            )
            click.echo(f"  {result}")

            if result.errors:
                click.echo(f"  First few errors: {result.errors[:3]}")

        if coconut:
            click.echo(f"\nImporting COCONUT from: {coconut}")
            click.echo("  (This may take several minutes for large files...)")

            last_reported = [0]  # Use list to allow mutation in closure

            def coconut_progress(current: int, total: int) -> None:
                # Report every 10000 compounds
                if current - last_reported[0] >= 10000:
                    pct = (current / total) * 100 if total > 0 else 0
                    click.echo(f"  Progress: {current:,}/{total:,} (~{pct:.1f}%)")
                    last_reported[0] = current

            result = importer.import_coconut(
                coconut,
                batch_size=batch_size,
                progress_callback=coconut_progress,
                limit=limit,
            )
            click.echo(f"  {result}")

            if result.errors:
                click.echo(f"  First few errors: {result.errors[:3]}")

        # Final stats
        click.echo(f"\nDatabase complete: {output}")
        click.echo(f"  Total compounds: {db.get_compound_count():,}")
        click.echo(f"  Unique formulas: {db.get_formula_count():,}")


@database.command()
@click.argument(
    "db_path",
    required=False,
    default=None,
    type=click.Path(exists=True, path_type=Path),
)
def info(db_path: Path | None) -> None:
    """Show database statistics.

    Display information about a compound database including
    total compounds, unique formulas, and source breakdown.

    With no argument, auto-detects the database (new or legacy filename,
    PKG-05). An explicit path works with either filename too.

    Examples:

        ailsa database info

        ailsa database info data/reference/lucy-ng-derep.db
    """
    if db_path is None:
        resolved = DatabaseFinder.find_derep_database()
        if resolved is None:
            raise click.ClickException(
                "No reference database found (looked for "
                f"{DatabaseFinder.NEW_DB_NAME} and {DatabaseFinder.LEGACY_DB_NAME}). "
                "Run 'ailsa database download'."
            )
        db_path = resolved

    with DatabaseManager(db_path) as db:
        compound_count = db.get_compound_count()
        formula_count = db.get_formula_count()

        click.echo(f"Database: {db_path}")
        click.echo(f"  Schema version: {db.get_schema_version()}")
        click.echo(f"  Total compounds: {compound_count:,}")
        click.echo(f"  Unique formulas: {formula_count:,}")

        # Get source breakdown
        cursor = db.connection.cursor()
        cursor.execute(
            "SELECT source, COUNT(*) FROM compounds GROUP BY source ORDER BY COUNT(*) DESC"
        )
        sources = cursor.fetchall()

        if sources:
            click.echo("  Sources:")
            for source, count in sources:
                click.echo(f"    {source or 'unknown'}: {count:,}")

        _echo_provenance(db.connection)
        _echo_coconut_removed(db.connection)


PROVENANCE_KEYS = (
    "shifts_source",
    "shiftpred_version",
    "shiftpred_tier",
    "shiftpred_commit",
    "shiftpred_model_sha256",
    "shiftpred_support_sha256",
    "shiftpred_conformal_sha256",
    "shiftpred_solvent",
    "shiftpred_support_semantics",
    "coconut_structure_source",
    "coconut_release",
    "coconut_dump_url",
    "coconut_dump_sha256",
    "coconut_dump_bytes",
    "coconut_entries_approved",
    "coconut_entries_removed",
    "coconut_entries_removed_flagged",
    "coconut_entries_removed_damaged",
    "coconut_entries_in_db",
    "coconut_removal_list_sha256",
    "coconut_removal_snapshot_utc",
    "coconut_rdkit_version",
    "coconut_shiftpred_skipped",
    "shifts_built_utc",
    "hose_stats_source",
    "hose_stats_variant",
    "hose_stats_built_utc",
)


def _echo_provenance(conn: sqlite3.Connection) -> None:
    """Print the shift provenance keys stored in schema_meta, if any."""
    try:
        meta = dict(conn.execute("SELECT key, value FROM schema_meta").fetchall())
    except sqlite3.OperationalError:
        return
    pending = meta.get("coconut_rebuild_pending")
    if pending:
        click.echo(f"  INCOMPLETE BUILD: cleared by import-coconut, not rebuilt yet: {pending}")
    # Every key written from provenance.json is shown, known keys first.
    keys = [k for k in PROVENANCE_KEYS if k in meta]
    keys += sorted(
        k for k in meta if k.startswith("shiftpred_") and k not in PROVENANCE_KEYS
    )
    if not keys:
        return
    click.echo("  Shift provenance:")
    for key in keys:
        click.echo(f"    {key}: {meta[key]}")


def _echo_coconut_removed(conn: sqlite3.Connection) -> None:
    """Print the removal counts of the ``coconut_removed`` table, if present."""
    try:
        total = conn.execute("SELECT COUNT(DISTINCT coconut_id) FROM coconut_removed").fetchone()
        by_issue = conn.execute(
            "SELECT issue, COUNT(DISTINCT coconut_id) FROM coconut_removed "
            "GROUP BY issue ORDER BY issue"
        ).fetchall()
    except sqlite3.OperationalError:
        return
    click.echo(f"  COCONUT entries removed before import: {total[0]:,}")
    for issue, n in by_issue:
        click.echo(f"    issue {issue}: {n:,}")


@database.command("import-shiftpred")
@click.option(
    "--db",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Database COPY to modify (the live reference database is refused).",
)
@click.option(
    "--sdf",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Derived shift SDF (plain or .gz).",
)
@click.option(
    "--provenance",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="provenance.json written by the SDF merge; stored in schema_meta.",
)
@click.option(
    "--max-unmatched",
    type=click.IntRange(min=0),
    default=0,
    show_default=True,
    help="Derived records allowed to match no COCONUT compound of the database.",
)
@click.option(
    "--allow-partial",
    is_flag=True,
    help="Accept a partial derived SDF (--limit-records smoke merge); scratch copies only.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format (default: text).",
)
def import_shiftpred(
    db: Path,
    sdf: Path,
    provenance: Path,
    max_unmatched: int,
    allow_partial: bool,
    output_format: str,
) -> None:
    """Replace all COCONUT shifts of a database copy with shiftpred values.

    Stores sigma, status and support per shift and the provenance in
    schema_meta. NMRShiftDB shifts, compounds, bond pair statistics and the
    schema version are left unchanged. Run on the compute host for the full DB.

    The import is refused and rolled back unless the derived SDF covers the
    database: no record twice, no more unmatched records than --max-unmatched,
    no more compounds without shifts than the merge skipped, and no partial
    (smoke) provenance without --allow-partial.
    """
    import dataclasses
    import json

    from ailsa.database.shiftpred_import import ShiftImportError, replace_coconut_shifts

    try:
        prov = json.loads(provenance.read_text())
        if not isinstance(prov, dict):
            raise click.ClickException("provenance file must hold a JSON object")
        report = replace_coconut_shifts(
            db,
            sdf,
            {k: str(v) for k, v in prov.items()},
            max_unmatched=max_unmatched,
            allow_partial=allow_partial,
        )
    except (ShiftImportError, ValueError, OSError, sqlite3.Error) as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        click.echo(json.dumps(dataclasses.asdict(report), indent=2))
        return
    click.echo(f"Records read:              {report.records_read:,}")
    click.echo(f"Records not in database:   {report.records_unmatched:,}")
    click.echo(f"Shift rows deleted:        {report.rows_deleted:,}")
    click.echo(f"Shift rows inserted:       {report.rows_inserted:,}")
    click.echo(f"Compounds without shifts:  {report.compounds_without_shifts:,}")
    for status, n in sorted(report.rows_by_status.items()):
        click.echo(f"  status {status}: {n:,}")
    click.echo(f"Provenance keys written:   {len(report.provenance_keys_written)}")


@database.command("import-coconut")
@click.option(
    "--db",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Database COPY to modify (the live reference database is refused).",
)
@click.option(
    "--clean",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Clean COCONUT table (gzip TSV) from scripts/build_coconut_removal_list.py build",
)
@click.option(
    "--removed",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Removal table (gzip TSV) from the same run",
)
@click.option(
    "--provenance",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="db-provenance.json of the same run; stored in schema_meta.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format (default: text).",
)
def import_coconut(
    db: Path,
    clean: Path,
    removed: Path,
    provenance: Path,
    output_format: str,
) -> None:
    """Replace the COCONUT compounds of a database copy with the cleaned set.

    Swaps the COCONUT compound set for the cleaned December 2026 set and fills
    the coconut_removed table. COCONUT shifts, hose_stats and bond_pair_stats
    are cleared: rebuild the statistics afterwards (generate-hose-stats with
    merge_hose_stats.py, then generate-bond-pairs) and import the shifts of the
    new compounds with import-shiftpred. NMRShiftDB rows and the schema version
    stay unchanged. Everything runs in one transaction.

    The three inputs must come from the same build run: the removal table must
    have the checksum and the clean table the size the provenance names, and no
    entry may be both clean and removed.
    """
    import dataclasses
    import json

    from ailsa.database.coconut_replace import CoconutReplaceError, replace_coconut_compounds

    try:
        prov = json.loads(provenance.read_text())
        if not isinstance(prov, dict):
            raise click.ClickException("provenance file must hold a JSON object")
        report = replace_coconut_compounds(
            db, clean, removed, {k: str(v) for k, v in prov.items()}
        )
    except (CoconutReplaceError, ValueError, OSError, sqlite3.Error) as exc:
        raise click.ClickException(str(exc)) from exc

    if output_format == "json":
        click.echo(json.dumps(dataclasses.asdict(report), indent=2))
        return
    click.echo(f"COCONUT compounds deleted:  {report.coconut_compounds_deleted:,}")
    click.echo(f"COCONUT shift rows deleted: {report.coconut_shift_rows_deleted:,}")
    click.echo(f"HOSE rows deleted:          {report.hose_rows_deleted:,}")
    click.echo(f"Bond-pair rows deleted:     {report.bond_pair_rows_deleted:,}")
    click.echo(f"Compounds inserted:         {report.compounds_inserted:,}")
    click.echo(f"Removal rows inserted:      {report.removed_rows_inserted:,}")
    click.echo(f"Provenance keys written:    {len(report.provenance_keys_written)}")



@database.command()
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=DEFAULT_DB_PATH,
    help=f"Output path (default: {DEFAULT_DB_PATH})",
)
@click.option(
    "--force",
    "-f",
    is_flag=True,
    help="Overwrite existing database",
)
def download(output: Path, force: bool) -> None:
    """Download pre-built compound database from Figshare.

    Downloads the ailsa compound database containing 1.11M compounds
    (COCONUT + NMRShiftDB) with 13C NMR shifts and 8.0M HOSE statistics
    for 13C shift prediction.

    The COCONUT 13C shifts are predicted, not measured; the NMRShiftDB
    shifts are experimental. COCONUT structures: COCONUT 2.0, December
    2026 release (Chandrasekhar et al., Nucleic Acids Res. 53, D634
    (2025), doi:10.1093/nar/gkae1063; https://coconut.naturalproducts.net,
    full SQL dump
    https://coconut.s3.uni-jena.de/prod/downloads/2026-12/coconut-dump-12-2026.sql;
    licence: CC0 as stated on the COCONUT download page).
    COCONUT 13C shifts: predicted with shiftpred 1.2.0 (accurate tier,
    https://github.com/steinbeck/shiftpred), not measured.

    DOI: 10.6084/m9.figshare.31073554

    With no --output, the default path is data/reference/ailsa-derep.db;
    an existing data/reference/lucy-ng-derep.db (PKG-05, pre-rename
    installs) is used in place instead, so nothing is re-downloaded or
    duplicated. --force on a legacy-only install overwrites that legacy
    file rather than creating a second ~4 GB copy under the new name. An
    explicit --output is always honoured as given.

    Examples:

        ailsa database download

        ailsa database download -o my_database.db

        ailsa database download --force
    """
    if click.get_current_context().get_parameter_source("output") == ParameterSource.DEFAULT:
        output = DatabaseFinder.resolve_default_derep_path()

    zip_path = output.with_suffix(".db.zip")

    # Check if already exists
    if output.exists() and not force:
        click.echo(f"Database already exists: {output}")
        click.echo("Use --force to overwrite, or run 'ailsa database info' to check it.")
        return

    # Create parent directory if needed
    output.parent.mkdir(parents=True, exist_ok=True)

    click.echo("Downloading compound database from Figshare...")
    click.echo(f"  DOI: {DATABASE_DOI}")
    download_url, expected_md5, api_size = _resolve_download()
    size_mb = round(api_size / 1e6) if api_size else DATABASE_SIZE_MB
    click.echo(f"  Size: ~{size_mb} MB (compressed)")

    # Download with progress
    try:
        response = requests.get(download_url, stream=True)
        response.raise_for_status()

        total_size = int(response.headers.get("content-length", 0))
        downloaded = 0
        chunk_size = 1024 * 1024  # 1 MB chunks

        with open(zip_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=chunk_size):
                f.write(chunk)
                downloaded += len(chunk)
                if total_size:
                    pct = (downloaded / total_size) * 100
                    mb_done = downloaded / 1e6
                    mb_total = total_size / 1e6
                    msg = f"\r  Progress: {mb_done:.0f}/{mb_total:.0f} MB ({pct:.0f}%)"
                    click.echo(msg, nl=False)

        click.echo()  # Newline after progress

    except requests.RequestException as e:
        click.echo(f"\nError downloading: {e}", err=True)
        if zip_path.exists():
            zip_path.unlink()
        raise click.Abort() from e

    # Always verified: the md5 comes from the figshare API or the pinned DATABASE_MD5.
    digest = hashlib.md5()  # noqa: S324 - integrity check against figshare's md5
    with open(zip_path, "rb") as f_zip:
        for block in iter(lambda: f_zip.read(1024 * 1024), b""):
            digest.update(block)
    actual_md5 = digest.hexdigest()
    if actual_md5 != expected_md5:
        raise click.ClickException(
            f"Checksum mismatch for {zip_path}: expected md5 {expected_md5}, "
            f"got {actual_md5}. Nothing was extracted."
        )

    # Extract (Figshare serves the database as a .zip containing the .db)
    click.echo("  Extracting...")
    try:
        _extract_db(zip_path, output)
    except zipfile.BadZipFile as e:
        click.echo(f"Error extracting: {e}; the existing database is unchanged.", err=True)
        raise click.Abort() from e
    except OSError as e:
        raise click.ClickException(
            f"Extraction failed ({e}); the existing database is unchanged."
        ) from e

    # Clean up archive
    zip_path.unlink()

    # Verify
    click.echo(f"\nDatabase downloaded: {output}")
    with DatabaseManager(output) as db:
        click.echo(f"  Compounds: {db.get_compound_count():,}")
        click.echo(f"  Formulas: {db.get_formula_count():,}")


@database.command("generate-hose-stats")
@click.option(
    "--db",
    type=click.Path(path_type=Path),
    default=DEFAULT_DB_PATH,
    help=f"Path to database (default: {DEFAULT_DB_PATH})",
)
@click.option(
    "--sdf",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Path to COCONUT SDF file (uses correct atom indexing)",
)
@click.option(
    "--max-radius",
    default=6,
    type=click.IntRange(1, 6),
    help="Maximum HOSE code radius (default: 6)",
)
@click.option(
    "--chunk-size",
    default=10000,
    type=int,
    help="Compounds per chunk for resumable mode (default: 10000)",
)
@click.option(
    "--log-file",
    type=click.Path(path_type=Path),
    default=None,
    help="Log file for detached operation (nohup)",
)
@click.option(
    "--resume/--no-resume",
    default=True,
    help="Resume from checkpoint if exists (default: --resume)",
)
@click.option(
    "--fresh",
    is_flag=True,
    help="Clear existing stats, their provenance and the checkpoint before starting "
    "(SDF mode refuses to add to rows of another build without it)",
)
@click.option(
    "--legacy",
    is_flag=True,
    help="Use legacy in-memory generator (not recommended for large DBs)",
)
@click.option(
    "--shift-source",
    type=click.Choice(["cnmr", "shiftpred"]),
    default="cnmr",
    help="SDF mode: shifts from the CNMR_SHIFTS field (default) or from the "
    "derived shiftpred SDF (SHIFTPRED_* properties).",
)
@click.option(
    "--status-filter",
    type=click.Choice(["all", "ok"]),
    default="all",
    help="shiftpred source: use all values (default) or only well-supported "
    "('ok') values.",
)
def generate_hose_stats(
    db: Path,
    sdf: Path | None,
    max_radius: int,
    chunk_size: int,
    log_file: Path | None,
    resume: bool,
    fresh: bool,
    legacy: bool,
    shift_source: str,
    status_filter: str,
) -> None:
    """Generate HOSE code statistics from database compounds or SDF file.

    Processes all compounds, generates HOSE codes for each carbon with a
    known shift (at radii 1 through max-radius), and computes aggregated
    statistics (mean, std, count) per HOSE code.

    This populates the hose_stats table for database-backed 13C shift prediction.

    RECOMMENDED: Use --sdf to read directly from the COCONUT SDF file, which
    ensures correct atom indexing (COCONUT uses 1-based indices).

    \b
        ailsa database generate-hose-stats --sdf data/reference/predicted_coconut.sdf

    The default mode uses a resumable, chunked generator that:

    \b
    - Processes compounds in chunks (--chunk-size)
    - Saves checkpoints after each chunk for resume capability
    - Supports file-based logging for detached operation (nohup)
    - Uses O(1) memory per HOSE code via Welford's algorithm

    For production runs on large databases:

    \b
        nohup ailsa database generate-hose-stats --sdf file.sdf --log-file hose.log &
        tail -f hose.log  # Monitor progress

    To resume after interruption:

    \b
        ailsa database generate-hose-stats --sdf file.sdf  # Automatically resumes

    To start fresh (clear existing data):

    \b
        ailsa database generate-hose-stats --sdf file.sdf --fresh

    Examples:

    \b
        ailsa database generate-hose-stats --sdf data/reference/predicted_coconut.sdf
        ailsa database generate-hose-stats --sdf file.sdf --max-radius 4
        ailsa database generate-hose-stats --sdf file.sdf --chunk-size 5000 --log-file gen.log
        ailsa database generate-hose-stats --sdf file.sdf --fresh --no-resume
    """
    import time

    from ailsa.prediction.hose import HOSEGEN_AVAILABLE

    if shift_source == "shiftpred" and not sdf:
        raise click.UsageError("--shift-source shiftpred needs --sdf (the derived SDF).")
    if status_filter == "ok" and shift_source != "shiftpred":
        raise click.UsageError("--status-filter ok needs --shift-source shiftpred.")
    if legacy and (shift_source != "cnmr" or status_filter != "all"):
        raise click.UsageError("--shift-source/--status-filter do not work with --legacy.")
    if sdf and sdf.suffix.lower() == ".gz":
        # RDKit's SDMolSupplier reads a gzipped file as zero molecules, without an error
        raise click.UsageError(
            f"--sdf {sdf} is compressed; RDKit cannot read gzip. Unpack it first "
            f"(gunzip -k {sdf.name}) and pass the .sdf."
        )
    if shift_source == "shiftpred":
        # a shiftpred build rewrites hose_stats for hours: only ever on a named copy
        from ailsa.database.shiftpred_import import live_db_refusal

        if click.get_current_context().get_parameter_source("db") == ParameterSource.DEFAULT:
            raise click.UsageError(
                "--shift-source shiftpred needs an explicit --db: a copy of the reference "
                "database (the live database is refused)."
            )
        refusal = live_db_refusal(db)
        if refusal is not None:
            raise click.UsageError(refusal)

    if not HOSEGEN_AVAILABLE:
        click.echo("Error: hosegen library not available.", err=True)
        click.echo("Install with: pip install git+https://github.com/Ratsemaat/HOSE_code_generator.git --no-deps", err=True)
        raise click.Abort()

    # PKG-05: an explicit --db is honoured as given; the default picks up an
    # existing legacy-named database in place of the new default path.
    if click.get_current_context().get_parameter_source("db") == ParameterSource.DEFAULT:
        db = DatabaseFinder.resolve_default_derep_path()

    start_time = time.time()

    if sdf:
        # SDF mode - read directly from SDF file with correct atom indexing
        from ailsa.prediction import SDFHOSEStatsGenerator
        from ailsa.prediction.stats_generator import HOSEStatsBuildError

        if not log_file:
            click.echo("Generating HOSE statistics from SDF file...")
            click.echo(f"  SDF file: {sdf}")
            click.echo(f"  Database: {db}")
            click.echo(f"  Max radius: {max_radius}")
            click.echo(f"  Chunk size: {chunk_size:,}")
            click.echo(f"  Resume: {resume}")
            if fresh:
                click.echo("  Fresh start: clearing existing data")

        # Create database if it doesn't exist
        with DatabaseManager(db) as db_manager:
            # create_tables() keeps an existing schema label (the deployed database says 7)
            db_manager.create_tables()

            generator = SDFHOSEStatsGenerator(
                db_manager,
                sdf,
                max_radius=max_radius,
                shift_source=shift_source,
                status_filter=status_filter,
            )

            if not log_file:
                from rdkit import Chem
                supplier = Chem.SDMolSupplier(str(sdf))
                click.echo(f"  Molecules in SDF: {len(supplier):,}")

            try:
                result = generator.run(
                    chunk_size=chunk_size,
                    log_file=log_file,
                    resume=resume,
                    fresh=fresh,
                )
            except HOSEStatsBuildError as exc:
                raise click.ClickException(str(exc)) from exc

            elapsed = time.time() - start_time
            elapsed_min = elapsed / 60

            if not log_file:
                click.echo(f"\nGenerated {result.total_stats:,} statistics from {result.compounds_processed:,} compounds")
                if result.compounds_failed > 0:
                    click.echo(f"  Compounds failed: {result.compounds_failed:,}")
                click.echo(f"  Shifts processed: {result.shifts_processed:,}")
                click.echo(f"  Time: {elapsed_min:.1f} min")
            else:
                click.echo(f"Generation complete. See {log_file} for details.")

    elif legacy:
        # Legacy in-memory mode
        from ailsa.prediction import HOSEStatsGenerator

        click.echo("Generating HOSE statistics (legacy mode)...")
        click.echo(f"  Database: {db}")
        click.echo(f"  Max radius: {max_radius}")

        with DatabaseManager(db) as db_manager:
            compound_count = db_manager.get_compound_count()
            click.echo(f"  Compounds to process: {compound_count:,}")

            generator = HOSEStatsGenerator(db_manager, max_radius=max_radius)
            count = generator.populate_database(progress=True, batch_size=chunk_size)

            elapsed = time.time() - start_time
            elapsed_min = elapsed / 60

            click.echo(f"\nGenerated {count:,} statistics from {generator.compounds_processed:,} compounds")
            if generator.compounds_failed > 0:
                click.echo(f"  Compounds failed (invalid SMILES): {generator.compounds_failed:,}")
            click.echo(f"  Shifts processed: {generator.shifts_processed:,}")
            click.echo(f"  Time: {elapsed_min:.1f} min")
    else:
        # Resumable chunked mode (default)
        from ailsa.prediction import ResumableHOSEStatsGenerator

        if not log_file:
            click.echo("Generating HOSE statistics (resumable mode)...")
            click.echo(f"  Database: {db}")
            click.echo(f"  Max radius: {max_radius}")
            click.echo(f"  Chunk size: {chunk_size:,}")
            click.echo(f"  Resume: {resume}")
            if fresh:
                click.echo("  Fresh start: clearing existing data")

        with DatabaseManager(db) as db_manager:
            # Ensure checkpoint table exists
            db_manager.create_tables()

            if not log_file:
                compound_count = db_manager.get_compound_count()
                click.echo(f"  Compounds to process: {compound_count:,}")

            generator = ResumableHOSEStatsGenerator(db_manager, max_radius=max_radius)
            result = generator.run(
                chunk_size=chunk_size,
                log_file=log_file,
                resume=resume,
                fresh=fresh,
            )

            elapsed = time.time() - start_time
            elapsed_min = elapsed / 60

            if not log_file:
                click.echo(f"\nGenerated {result.total_stats:,} statistics from {result.compounds_processed:,} compounds")
                if result.compounds_failed > 0:
                    click.echo(f"  Compounds failed (invalid SMILES): {result.compounds_failed:,}")
                click.echo(f"  Shifts processed: {result.shifts_processed:,}")
                click.echo(f"  Time: {elapsed_min:.1f} min")
            else:
                # Minimal output when using log file (for nohup)
                click.echo(f"Generation complete. See {log_file} for details.")




@database.command("generate-bond-pairs")
@click.option(
    "--db",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
    help="Path to the reference database to fill (required, no default).",
)
@click.option(
    "--replace",
    is_flag=True,
    help="Rebuild bond_pair_stats even if it already holds data.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format (default: text).",
)
def generate_bond_pairs(db: Path, replace: bool, output_format: str) -> None:
    """Populate bond_pair_stats (hetero-hetero bond frequencies per formula)
    from the compounds table; run on the compute host for the full DB (minutes).
    """
    import json
    import time

    from ailsa.database.schema import (
        CREATE_BOND_PAIR_FORMULA_INDEX,
        CREATE_BOND_PAIR_STATS_TABLE,
        clear_rebuild_pending,
    )
    from ailsa.prediction.bond_pair_generator import BondPairStatsGenerator

    start = time.time()
    with DatabaseManager(db) as mgr:
        conn = mgr.connection
        version_before = mgr.get_schema_version()

        has_compounds = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'compounds'"
        ).fetchone()
        if has_compounds is None or (
            conn.execute(
                "SELECT 1 FROM compounds WHERE smiles IS NOT NULL AND smiles != '' LIMIT 1"
            ).fetchone()
            is None
        ):
            raise click.ClickException(
                "The database has no compounds with a SMILES string; nothing to build from."
            )

        # Never create_tables(): it would rewrite schema_meta.schema_version.
        conn.execute(CREATE_BOND_PAIR_STATS_TABLE)
        conn.execute(CREATE_BOND_PAIR_FORMULA_INDEX)
        conn.commit()

        if conn.execute("SELECT 1 FROM bond_pair_stats LIMIT 1").fetchone() is not None:
            if not replace:
                raise click.ClickException(
                    "bond_pair_stats already holds data; pass --replace to rebuild it."
                )

        # Build everything first (reads only), then delete and insert in one
        # transaction: a failed or killed build leaves the old rows in place.
        generator = BondPairStatsGenerator(mgr)
        records = generator.build_records(progress=False)
        if not records:
            raise click.ClickException(
                "no bond pairs produced from the compounds table: "
                "refusing to report success; bond_pair_stats is unchanged."
            )
        try:
            conn.execute("DELETE FROM bond_pair_stats")
            rows = mgr.insert_bond_pair_stats_batch(records, commit=False)
            clear_rebuild_pending(conn, "bond_pair_stats")
            conn.commit()
        except BaseException:
            conn.rollback()
            raise

        version_after = mgr.get_schema_version()
        if version_after != version_before:
            raise click.ClickException(
                f"schema_version changed ({version_before} -> {version_after}); "
                "this must not happen."
            )

        formulas = conn.execute(
            "SELECT COUNT(DISTINCT formula_normalized) FROM bond_pair_stats"
        ).fetchone()[0]
        seconds = round(time.time() - start, 1)
        summary = {
            "rows": rows,
            "compounds_processed": generator.compounds_processed,
            "compounds_failed": generator.compounds_failed,
            "formulas": formulas,
            "schema_version": version_after,
            "seconds": seconds,
        }

    if output_format == "json":
        click.echo(json.dumps(summary))
    else:
        click.echo(f"Rows inserted: {rows:,}")
        click.echo(f"Compounds processed: {summary['compounds_processed']:,}")
        click.echo(f"Compounds failed to parse: {summary['compounds_failed']:,}")
        click.echo(f"Distinct formulas: {formulas:,}")
        click.echo(f"Elapsed: {seconds} s")
