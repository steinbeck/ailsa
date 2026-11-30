"""ailsa sanitise: copy a dataset with compound names removed, and prove none remain.

Names are never passed on the command line: they come from a names file that must lie
outside the dataset and its copy. Output never contains a listed name; findings show the
path with the name masked as [token K], the byte offset, the token number and the
encoding. Nothing heavy is imported at module level.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click

_FORMAT = click.Choice(["text", "json"])
_NAMES_HELP = (
    "File with one name per line (# comments allowed). Names are never given on the "
    "command line; the file must lie outside the dataset and its copy."
)
_PREFIX_HELP = "Also match the first N characters of each longer name."


@click.group()
def sanitise() -> None:
    """Copy a dataset with compound names removed, and prove none remain.

    The agent decides which names, synonyms, codes and truncated forms identify the
    compound and writes them into a names file; these commands do the mechanical work
    and the final check. Exit 0 clean, 1 a name remains, 2 usage error or something
    could not be read.
    """


def _inside(child: Path, parent: Path) -> bool:
    child, parent = child.resolve(), parent.resolve()
    return child == parent or parent in child.parents


def _check_dict(result: Any) -> dict[str, Any]:
    return {
        "clean": result.clean,
        "files_scanned": result.files_scanned,
        "paths_scanned": result.paths_scanned,
        "archives_scanned": result.archives_scanned,
        "findings": [
            {
                "path": f.path,
                "kind": f.kind,
                "offset": f.offset,
                "token": f.token,
                "encoding": f.encoding,
            }
            for f in result.findings
        ],
        "errors": [{"path": e.path, "message": e.message} for e in result.errors],
    }


def _echo_check(check: dict[str, Any]) -> None:
    for f in check["findings"]:
        click.echo(
            f"{f['path']} [{f['kind']}] offset {f['offset']} token {f['token']} ({f['encoding']})"
        )
    for e in check["errors"]:
        click.echo(f"ERROR {e['path']}: {e['message']}")
    click.echo(
        f"sanitise check: {len(check['findings'])} finding(s), {len(check['errors'])} error(s); "
        f"{check['files_scanned']} files, {check['paths_scanned']} paths, "
        f"{check['archives_scanned']} archives scanned"
    )


def _fail(message: str) -> None:
    click.echo(f"Error: {message}", err=True)
    raise SystemExit(2)


def _matcher(names_file: Path, forbidden: list[Path], min_prefix: int | None) -> Any:
    from ailsa.sanitise.tokens import SanitiseUsageError, TokenMatcher, load_tokens

    try:
        for tree in forbidden:
            if _inside(names_file, tree):
                raise SanitiseUsageError(
                    "the names file lies inside the dataset or its copy; keep it outside"
                )
        return TokenMatcher(load_tokens(names_file), min_prefix=min_prefix)
    except SanitiseUsageError as exc:
        _fail(str(exc))
    raise AssertionError("unreachable")  # pragma: no cover


@sanitise.command()
@click.argument("src", type=click.Path(path_type=Path))
@click.option(
    "--names-file", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help=_NAMES_HELP,
)
@click.option("--out", "dst", required=True, type=click.Path(path_type=Path),
              help="New directory for the sanitised copy (must not exist).")
@click.option("--min-prefix", type=int, default=None, help=_PREFIX_HELP)
@click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)
def run(src: Path, names_file: Path, dst: Path, min_prefix: int | None, fmt: str) -> None:
    """Copy SRC to a new directory with names removed, then run the final check on it.

    SRC is never modified. Structure and audit files are left out, symlinks are not
    copied, path components that contain a name are renamed, text files are redacted.
    Archives and documents the check cannot see into completely are left out and listed
    (left_out_uncheckable). Exit 0 clean, 1 a name remains, 2 usage error or something
    could not be read.
    """
    from ailsa.sanitise.redact import sanitise_copy
    from ailsa.sanitise.scan import scan_tree
    from ailsa.sanitise.tokens import SanitiseUsageError

    matcher = _matcher(names_file, [src, dst], min_prefix)
    try:
        report = sanitise_copy(src, dst, matcher)
    except SanitiseUsageError as exc:
        _fail(str(exc))
    except OSError as exc:
        _fail(f"copy failed ({type(exc).__name__})")
    result = scan_tree(dst, matcher)
    check = _check_dict(result)
    if fmt == "json":
        payload: dict[str, Any] = {
            "out": matcher.mask(str(dst)),
            "copied": report.copied,
            "skipped_structure_files": report.skipped_structure_files,
            "skipped_audit_files": report.skipped_audit_files,
            "skipped_symlinks": report.skipped_symlinks,
            "renamed": report.renamed,
            "redacted_files": report.redacted_files,
            "left_out_uncheckable": report.left_out_uncheckable,
            "check": check,
        }
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        click.echo(
            f"copied {report.copied} files to {matcher.mask(str(dst))}; "
            f"left out {report.skipped_structure_files} structure and "
            f"{report.skipped_audit_files} audit files, {report.skipped_symlinks} symlinks, "
            f"{len(report.left_out_uncheckable)} files the check cannot see into; "
            f"renamed {report.renamed} path names; redacted {report.redacted_files} text files"
        )
        for item in report.left_out_uncheckable:
            reasons = "; ".join(str(r) for r in item["reasons"])
            click.echo(f"LEFT OUT {item['path']}: {reasons}")
        _echo_check(check)
    raise SystemExit(result.exit_code())


@sanitise.command()
@click.argument("path", type=click.Path(path_type=Path))
@click.option(
    "--names-file", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help=_NAMES_HELP,
)
@click.option("--min-prefix", type=int, default=None, help=_PREFIX_HELP)
@click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)
def check(path: Path, names_file: Path, min_prefix: int | None, fmt: str) -> None:
    """Scan PATH for every listed name (contents, archives, file names, symlinks).

    PDF streams and PNG text chunks are decoded; content the check cannot decode is an
    error starting with "not checkable:". Exit 0 clean, 1 a name remains, 2 usage error or
    something could not be read or checked.
    """
    from ailsa.sanitise.scan import scan_tree

    matcher = _matcher(names_file, [path], min_prefix)
    result = scan_tree(path, matcher)
    check_result = _check_dict(result)
    if fmt == "json":
        click.echo(json.dumps(check_result, indent=2, sort_keys=True))
    else:
        _echo_check(check_result)
    raise SystemExit(result.exit_code())
