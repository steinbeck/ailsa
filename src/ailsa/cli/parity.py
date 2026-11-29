"""ailsa parity: compare toolchain and data between hosts (EVAL-03).

Nothing heavy is imported at module level.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click

_FORMAT = click.Choice(["text", "json"])
_PATH = click.Path(path_type=Path)
_MAX_VALUE = 120


@click.group()
def parity() -> None:
    """Parity check between hosts: fingerprint the toolchain and data, compare, fail loudly."""


def _short(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, default=str)
    return text if len(text) <= _MAX_VALUE else text[: _MAX_VALUE - 3] + "..."


def _local_options(f: Any) -> Any:
    for decorator in reversed(
        [
            click.option("--database", type=_PATH, default=None, help="Reference DB path."),
            click.option("--fragments", type=_PATH, default=None, help="Fragment DB path."),
            click.option("--claude-bin", default=None, help="Claude Code binary."),
            click.option("--lsd", default=None, help="LSD binary."),
            click.option("--outlsd", default=None, help="outlsd binary."),
            click.option("--deep", is_flag=True, help="Also hash the whole reference DB."),
        ]
    ):
        f = decorator(f)
    return f


@parity.command()
@_local_options
@click.option("--format", "fmt", type=_FORMAT, default="json", show_default=True)
def fingerprint(
    database: Path | None,
    fragments: Path | None,
    claude_bin: str | None,
    lsd: str | None,
    outlsd: str | None,
    deep: bool,
    fmt: str,
) -> None:
    """Print this host's fingerprint (toolchain, libraries, skill, databases)."""
    from ailsa.record import parity as core

    fp = core.fingerprint(
        database=database,
        fragments=fragments,
        claude_bin=claude_bin,
        lsd=lsd,
        outlsd=outlsd,
        deep=deep,
    )
    if fmt == "json":
        click.echo(json.dumps(fp, indent=2, sort_keys=True, default=str))
    else:
        for key, value in sorted(core._flatten(fp).items()):
            click.echo(f"{key}: {_short(value)}")


@parity.command()
@click.option("--remote", "alias", required=True, help="SSH alias of the compute host.")
@click.option("--remote-ailsa", required=True, help="Absolute path of ailsa on the host.")
@_local_options
@click.option("--remote-database", default=None)
@click.option("--remote-fragments", default=None)
@click.option("--remote-claude-bin", default=None)
@click.option("--remote-lsd", default=None)
@click.option("--remote-outlsd", default=None)
@click.option("--waive", "waive", multiple=True, help="Field whose difference is accepted.")
@click.option("--out", type=_PATH, default=None, help="Also write the JSON result here.")
@click.option("--format", "fmt", type=_FORMAT, default="text", show_default=True)
def check(
    alias: str,
    remote_ailsa: str,
    database: Path | None,
    fragments: Path | None,
    claude_bin: str | None,
    lsd: str | None,
    outlsd: str | None,
    deep: bool,
    remote_database: str | None,
    remote_fragments: str | None,
    remote_claude_bin: str | None,
    remote_lsd: str | None,
    remote_outlsd: str | None,
    waive: tuple[str, ...],
    out: Path | None,
    fmt: str,
) -> None:
    """Compare this host with the compute host. Exit 0 equal, 1 differences, 2 probe failed."""
    from ailsa.record import parity as core

    local: dict[str, Any] | None = None
    remote: dict[str, Any] | None = None
    probe_error: str | None = None
    try:
        local = core.fingerprint(
            database=database,
            fragments=fragments,
            claude_bin=claude_bin,
            lsd=lsd,
            outlsd=outlsd,
            deep=deep,
        )
    except Exception as exc:  # noqa: BLE001 - a failed probe is exit 2, never "equal"
        probe_error = f"local fingerprint failed: {type(exc).__name__}: {exc}"
    if probe_error is None:
        remote_args: list[str] = []
        for flag, value in (
            ("--database", remote_database),
            ("--fragments", remote_fragments),
            ("--claude-bin", remote_claude_bin),
            ("--lsd", remote_lsd),
            ("--outlsd", remote_outlsd),
        ):
            if value:
                remote_args += [flag, value]
        if deep:
            remote_args.append("--deep")
        try:
            remote = core.check_remote(alias, remote_ailsa, remote_args=remote_args)
        except core.ProbeError as exc:
            probe_error = str(exc)
    if probe_error is None and local is not None and remote is not None:
        # A section that failed soft on either host is a failed probe, never "equal".
        errs = core.probe_errors(local, "local") + core.probe_errors(remote, "remote")
        if errs:
            probe_error = "; ".join(errs)

    diffs: list[core.Difference] = []
    warns: list[core.Difference] = []
    if local is not None and remote is not None:
        try:
            diffs = core.compare(local, remote, waive=waive)
        except ValueError as exc:
            raise click.UsageError(str(exc)) from exc
        warns = core.warnings(local, remote)
    code = core.result_exit_code(diffs, probe_error)

    def rows(items: list[core.Difference]) -> list[dict[str, Any]]:
        out_rows: list[dict[str, Any]] = []
        for d in items:
            row: dict[str, Any] = {"field": d.field, "local": d.local, "remote": d.remote}
            if d.message:
                row["message"] = d.message
            out_rows.append(row)
        return out_rows

    def note(d: core.Difference) -> str:
        return f" ({d.message})" if d.message else ""

    fails = [d for d in diffs if d.severity == "FAIL"]
    waived = [d for d in diffs if d.severity == "WAIVED"]
    result = {
        "exit_code": code,
        "fail": rows(fails),
        "waived": rows(waived),
        "warn": [{"field": d.field, "message": d.message} for d in warns],
        "local": local,
        "remote": remote,
        "probe_error": probe_error,
    }
    if out is not None:
        out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str), encoding="utf-8")
    if fmt == "json":
        click.echo(json.dumps(result, indent=2, sort_keys=True, default=str))
    else:
        for d in fails:
            click.echo(
                f"FAIL {d.field}: local={_short(d.local)} remote={_short(d.remote)}{note(d)}"
            )
        for d in waived:
            click.echo(
                f"WAIVED {d.field}: local={_short(d.local)} remote={_short(d.remote)}{note(d)}"
            )
        for d in warns:
            click.echo(f"WARN {d.field}: {d.message}")
        if probe_error:
            click.echo(f"parity: probe failed: {probe_error}")
        else:
            click.echo(f"parity: {len(fails)} FAIL, {len(waived)} WAIVED, {len(warns)} WARN")
    raise SystemExit(code)
