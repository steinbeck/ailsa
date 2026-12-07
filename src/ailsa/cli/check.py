"""ailsa check: verify every capability a CASE run needs.

Nothing heavy is imported at module level.
"""

from __future__ import annotations

import json

import click


@click.command()
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
    help="Output format.",
)
@click.option(
    "--require-accurate",
    is_flag=True,
    default=False,
    help=(
        "Fail unless the shiftpred accurate tier loads and predicts; "
        "the AILSA skill ranks with it."
    ),
)
def check(fmt: str, require_accurate: bool) -> None:
    """Verify every capability a CASE run needs.

    Exit 0 ready, 1 a required capability is missing, 2 a probe failed.
    """
    from ailsa import readiness

    items, probe_failed = readiness.run_checks(require_accurate=require_accurate)
    code = readiness.exit_code(items, probe_failed)
    if fmt == "json":
        payload = {
            "ok": code == 0,
            "exit_code": code,
            "checks": [i.to_dict() for i in items],
        }
        click.echo(json.dumps(payload, indent=2, sort_keys=True))
        raise SystemExit(code)

    for i in items:
        click.echo(f"{i.status.upper():<4}  {i.id}  {i.detail}")
    failed = [i for i in items if i.status == "fail"]
    for i in failed:
        if i.fix:
            click.echo(f"Fix: {i.id}: {i.fix}")
    if code == 0:
        click.echo("Ready.")
    else:
        n = sum(1 for i in items if i.required and i.status == "fail")
        click.echo(f"NOT READY: {n} required check(s) failed.")
    raise SystemExit(code)
