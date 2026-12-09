"""CLI commands for LSD structure elucidation."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import click
import jsonschema

from ailsa.lsd import LSDRunner, LSDSolutionAnalyzer
from ailsa.lsd.parser import LSDOutputParser
from ailsa.lsd.runner import LSDResult
from ailsa.prediction.resolver import resolve_c13_predictor
from ailsa.processing import AdaptivePeakPicker
from ailsa.ranking import SolutionRanker
from ailsa.ranking.margin import margin_block, margin_line
from ailsa.readers import BrukerReader


@click.group()
def lsd() -> None:
    """LSD structure elucidation."""
    pass


@lsd.command("check")
def lsd_check() -> None:
    """Check if LSD and outlsd are installed and available."""
    lsd_ok = LSDRunner.is_available()
    outlsd_ok = LSDRunner.is_outlsd_available()

    if lsd_ok:
        click.echo("LSD: available")
    else:
        click.echo("LSD: not found", err=True)

    if outlsd_ok:
        click.echo("outlsd: available (SMILES conversion enabled)")
    else:
        click.echo("outlsd: not found (solutions cannot be converted to SMILES)", err=True)

    if not lsd_ok or not outlsd_ok:
        raise SystemExit(1)


def _begin_record(
    input_file: str,
    purpose: str,
    parent: str | None,
    timeout: int,
    host: str | None = None,
    output_dir: str | None = None,
) -> tuple[object | None, object | None]:
    """Register the input in the active run, if any. Returns (record, run)."""
    from ailsa.record.resolve import current_run_for_tool

    run = current_run_for_tool("lsd run")
    if run is None:
        return None, None
    from ailsa.record.lsdrec import begin_solver_run

    try:
        record = begin_solver_run(
            run,
            input_file=input_file,
            purpose=purpose,
            parent=parent,
            timeout_s=timeout,
            host=host,
            remote=host is not None,
            output_dir=Path(output_dir) if output_dir else Path(input_file).parent,
        )
    except ValueError as exc:
        if parent is not None and "parent" in str(exc):
            click.echo(f"Error: {exc}", err=True)
            raise SystemExit(1) from exc
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return None, run
    except Exception as exc:  # a record problem never changes the solver result
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return None, run
    return record, run


def _finish_record(
    record: object,
    result: object,
    output_dir: Path,
    remote: object | None = None,
    runner: LSDRunner | None = None,
) -> dict[str, object] | None:
    from ailsa.record.env import probe_lsd, probe_outlsd
    from ailsa.record.lsdrec import finish_solver_run

    try:
        if remote is not None:
            info = finish_solver_run(
                record,  # type: ignore[arg-type]
                result,
                output_dir=output_dir,
                lsd_info=remote.lsd,  # type: ignore[attr-defined]
                outlsd_info=remote.outlsd,  # type: ignore[attr-defined]
                host=remote.host,  # type: ignore[attr-defined]
            )
        else:
            # REC-31: identify the binaries the runner executed, not the first one on PATH.
            info = finish_solver_run(
                record,  # type: ignore[arg-type]
                result,
                output_dir=output_dir,
                lsd_info=probe_lsd(runner.lsd_path if runner is not None else None),
                outlsd_info=probe_outlsd(runner.outlsd_path if runner is not None else None),
            )
    except Exception as exc:
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return None
    click.echo(
        f"Recorded as {info['iteration']} ({record.purpose})",  # type: ignore[attr-defined]
        err=True,
    )
    return info


def _echo_outcome(info: dict[str, object] | None, outcome: str) -> None:
    """Text mode shows the outcome only in a run, so output outside a run stays as it was."""
    if info is not None:
        click.echo(f"  Outcome: {outcome}")


def _solve_on_host(
    host: str,
    input_file: str,
    output_dir: str | None,
    timeout: int,
    record: object | None,
) -> tuple[LSDResult, object | None]:
    """Solve on a compute host. Returns (LSDResult, RemoteResult | None).

    A failure to reach the host or to stage the input records a ``not_run`` solve (when in a
    run) and exits 1.
    """
    from ailsa.record.remote import RemoteError, RemoteUnreachable, solve_remote

    src = Path(input_file)
    out = Path(output_dir) if output_dir else src.parent
    try:
        remote = solve_remote(host, src, out, timeout_s=timeout)
    except (RemoteError, ValueError) as exc:
        if isinstance(exc, RemoteUnreachable):
            message = f"cannot reach host {host}"
        else:
            message = str(exc)
        if record is not None:
            failed = LSDResult(
                success=False,
                solution_count=0,
                stderr=message,
                return_code=-1,
                input_file=src,
                output_dir=out,
                outcome="not_run",
                error_line=message,
                smiles_absent_reason="not_run",
            )
            _finish_record(
                record,
                failed,
                out,
                _NoTools(host),
            )
        click.echo(f"Error: {message}", err=True)
        raise SystemExit(1) from exc
    files = sorted(out.glob("*.sol")) + sorted(out.glob("*.smi"))
    result = LSDResult(
        success=remote.outcome in ("solutions", "limit_reached"),
        solution_count=remote.count,
        output_files=files,
        stdout=remote.stdout,
        stderr=remote.stderr,
        return_code=remote.exit_code if remote.exit_code is not None else -1,
        input_file=src,
        output_dir=out,
        elapsed_s=remote.elapsed_s,
        timed_out=remote.timed_out,
        partial_count=remote.partial_count,
        limit=remote.limit,
        outcome=remote.outcome,
        error_line=remote.error_line,
        smiles_absent_reason=remote.smiles_absent_reason,
        lsd_version=remote.lsd.get("version"),
        lsd_sha256=remote.lsd.get("sha256"),
        found_count=remote.count,
    )
    return result, remote


class _NoTools:
    """Stand-in remote result for a solve that never ran: host only, no binary identity."""

    def __init__(self, host: str) -> None:
        self.host = host
        self.lsd: dict[str, object] | None = None
        self.outlsd: dict[str, object] | None = None


def _solver_gate(input_file: str, purpose: str) -> tuple[Path | None, str | None, str]:
    """Gate 1: in a frontier run the solver starts only on a file the devil's advocate approved.

    Returns (run_dir, sha256, path) when the gate applies, else (None, None, ""). A read error
    fails open with one gate_error warning; a refusal exits with code 3.
    """
    from ailsa.record import gates
    from ailsa.record.fsutil import sha256_bytes
    from ailsa.record.resolve import current_run_for_tool

    try:
        ref = current_run_for_tool("lsd run")
        if ref is None or not gates.frontier_run(ref.run_dir):
            return None, None, ""
        run_dir = Path(ref.run_dir)
    except Exception:
        return None, None, ""
    path = str(Path(input_file).resolve())
    try:
        sha = sha256_bytes(Path(input_file).read_bytes())
        approved = gates.approval_for(run_dir, sha)
    except Exception as exc:
        gates.warn(run_dir, "gate_error", f"solver gate skipped: {type(exc).__name__}")
        return None, None, ""
    if approved is None:
        gates.refuse(
            run_dir,
            gates.GATE_SOLVER_INPUT,
            "no approval by the devil's advocate for this file content "
            f"(sha256 {sha[:12]}); send it to `devils-advocate` for review and run the solver "
            "after its approval; any edit needs a new review",
            lsd_sha256=sha,
            path=path,
            purpose=purpose,
        )
    return run_dir, sha, path


def _solver_gate_after(
    run_dir: Path, sha: str, path: str, purpose: str, record: object | None
) -> None:
    """Close the hash race: the registered content must be the approved content."""
    from ailsa.record import gates
    from ailsa.record.fsutil import sha256_bytes

    registered = getattr(record, "lsd_sha256", None) if record is not None else None
    try:
        current: str | None = sha256_bytes(Path(path).read_bytes())
    except Exception as exc:
        gates.warn(run_dir, "gate_error", f"solver gate re-hash skipped: {type(exc).__name__}")
        current = None
    if current is not None and current != sha:
        registered = current
    if registered is not None and registered != sha:
        gates.refuse(
            run_dir,
            gates.GATE_SOLVER_INPUT,
            f"the file changed after the approval check (sha256 {sha[:12]} vs "
            f"{str(registered)[:12]}); request a new review",
            lsd_sha256=sha,
            path=path,
            purpose=purpose,
        )
    gates.record_decision(
        run_dir,
        gates.GATE_SOLVER_INPUT,
        "passed",
        lsd_sha256=sha,
        path=path,
        purpose=purpose,
        iteration=getattr(record, "iteration", None) if record is not None else None,
    )


@lsd.command("run")
@click.argument("input_file", type=click.Path(exists=True))
@click.option(
    "--timeout",
    type=int,
    default=60,
    help="Timeout in seconds.",
)
@click.option(
    "--output-dir",
    "-o",
    type=click.Path(),
    default=None,
    help="Directory for solution files.",
)
@click.option(
    "--purpose",
    type=click.Choice(["main", "family", "diagnostic", "control"]),
    default="main",
    help="Why this solve is run (recorded in a run).",
)
@click.option(
    "--parent",
    default=None,
    help="Iteration this input derives from (default: the latest main iteration).",
)
@click.option(
    "--host",
    "host",
    default=None,
    help="Run the solve on this compute host (SSH alias) and record it here.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format.",
)
def lsd_run(
    input_file: str,
    timeout: int,
    output_dir: str | None,
    purpose: str,
    parent: str | None,
    host: str | None,
    output_format: str,
) -> None:
    """Run LSD on an input file.

    INPUT_FILE is the path to the LSD input file.
    """
    remote = None
    if host is not None:
        from ailsa.record.remote import validate_alias

        try:
            host = validate_alias(host)
        except ValueError as exc:
            click.echo(f"Error: {exc}", err=True)
            raise SystemExit(1) from exc
    elif not LSDRunner.is_available():
        click.echo("Error: LSD is not installed or not in PATH", err=True)
        raise SystemExit(1)

    gate_run, gate_sha, gate_path = _solver_gate(input_file, purpose)
    record, _run = _begin_record(input_file, purpose, parent, timeout, host, output_dir)
    if record is not None:
        click.echo(
            f"Solver round {record.iteration} started "  # type: ignore[attr-defined]
            f"({record.purpose}, time limit {timeout} s)",  # type: ignore[attr-defined]
            err=True,
        )
    if gate_run is not None and gate_sha is not None:
        _solver_gate_after(gate_run, gate_sha, gate_path, purpose, record)

    runner: LSDRunner | None = None
    if host is not None:
        result, remote = _solve_on_host(
            host, input_file, output_dir, timeout, record
        )
    else:
        # Run LSD
        runner = LSDRunner()
        result = runner.run_file(
            input_file=Path(input_file),
            output_dir=Path(output_dir) if output_dir else None,
            timeout=timeout,
        )

    info = None
    if record is not None:
        info = _finish_record(
            record,
            result,
            result.output_dir or Path(input_file).parent,
            remote,
            runner,
        )

    # The time-limit wording is part of the run record's output; outside a run the text stays
    # exactly as it was before the record existed (D-07). JSON only gains keys.
    stopped_at_limit = result.outcome == "timeout" and _run is not None
    partial = result.partial_count if result.partial_count is not None else 0

    if output_format == "json":
        data: dict[str, object] = {
            "success": result.success,
            "solution_count": result.solution_count,
            "return_code": result.return_code,
            "output_files": [str(f) for f in result.output_files],
            "stderr": result.stderr,
            "outcome": result.outcome,
            "partial_count": result.partial_count,
            "elapsed_s": round(result.elapsed_s, 3),
        }
        if info is not None:
            data["iteration"] = info["iteration"]
        if host is not None:
            data["host"] = host
        click.echo(json.dumps(data, indent=2))
    else:
        if stopped_at_limit:
            click.echo(
                f"LSD stopped at the time limit: {partial} structures found so far"
            )
            _echo_outcome(info, result.outcome)
            if result.success and result.output_files:
                click.echo("  Output files:")
                for f in result.output_files:
                    click.echo(f"    - {f}")
        elif result.success:
            click.echo("LSD completed successfully")
            click.echo(f"  Solutions found: {result.solution_count}")
            _echo_outcome(info, result.outcome)
            if result.output_files:
                click.echo("  Output files:")
                for f in result.output_files:
                    click.echo(f"    - {f}")
        elif "No solution found" in f"{result.stdout}\n{result.stderr}":
            # Not a failure: the constraints admit no structure
            click.echo("LSD completed: no structure fits the constraints")
            click.echo("  Solutions found: 0")
            _echo_outcome(info, result.outcome)
        else:
            click.echo(f"LSD failed (return code: {result.return_code})")
            if result.stderr:
                click.echo(f"  Error: {result.stderr[:500]}")
            _echo_outcome(info, result.outcome)


@lsd.command("wait")
@click.option("--iteration", default=None, help="Wait only for this solver round (e.g. it02).")
@click.option(
    "--max-wait",
    type=click.FloatRange(1, 570),
    default=100.0,
    show_default=True,
    help="Seconds to wait at most (1 to 570).",
)
@click.option(
    "--poll",
    type=click.FloatRange(0.1, 60),
    default=5.0,
    show_default=True,
    help="Poll seconds (0.1 to 60).",
)
@click.option(
    "--grace",
    type=click.FloatRange(min=0),
    default=30.0,
    show_default=True,
    help="Seconds to watch for a round that has not been registered yet.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format.",
)
def lsd_wait(
    iteration: str | None,
    max_wait: float,
    poll: float,
    grace: float,
    output_format: str,
) -> None:
    """Wait for running solver rounds of the active run and report their state.

    Blocks until every running round (or the one named by --iteration) has finished, or
    --max-wait seconds have passed; one call stays under the Bash tool's time limit, so
    repeat it while the state is pending. It reports per round the elapsed time, the
    round's own time limit and whether the recorded process is still alive; it computes
    nothing and writes nothing into the record.
    """
    import json

    from ailsa.record.resolve import current_run_for_tool
    from ailsa.record.solverwait import UnknownIteration, wait_for_solver

    run = current_run_for_tool("lsd wait")
    if run is None:
        click.echo("Error: no active run", err=True)
        raise SystemExit(1)
    try:
        result = wait_for_solver(
            run.run_dir,
            iteration=iteration,
            max_wait_s=max_wait,
            poll_s=poll,
            grace_s=grace,
        )
    except UnknownIteration as exc:
        click.echo(f"Error: {exc}", err=True)
        raise SystemExit(1) from exc
    except Exception as exc:
        click.echo(f"Error: cannot read the run record: {exc}", err=True)
        raise SystemExit(1) from exc
    if output_format == "json":
        click.echo(json.dumps(result.as_dict(), indent=2))
        return
    click.echo(f"state: {result.state}")
    for r in result.rounds:
        line = (
            f"{r['iteration']} ({r.get('purpose')}) {r.get('path')}: {r['status']}, "
            f"elapsed {r['elapsed_s']} s, limit {r['timeout_s']} s, "
            f"past limit {r['past_time_limit']}, process {r['process']}"
        )
        if r["status"] == "finished":
            line += f", outcome {r.get('outcome')}, count {r.get('count')}"
        click.echo(line)
    if result.state == "pending":
        click.echo("still running: call ailsa lsd wait again")


@lsd.command("import")
@click.argument("iteration_dir", type=click.Path(exists=True, file_okay=False))
@click.option(
    "--input",
    "input_file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="LSD input file (default: the single *.lsd in the folder).",
)
@click.option(
    "--purpose",
    type=click.Choice(["main", "family", "diagnostic", "control"]),
    default="main",
    help="Why this solve was run.",
)
@click.option("--parent", default=None, help="Iteration this input derives from.")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format.",
)
def lsd_import(
    iteration_dir: str,
    input_file: str | None,
    purpose: str,
    parent: str | None,
    output_format: str,
) -> None:
    """Register solver output produced elsewhere in the active run, marked imported.

    ITERATION_DIR holds the LSD input and what the solver left behind.
    """
    from ailsa.record.resolve import current_run_for_tool

    run = current_run_for_tool("lsd import")
    if run is None:
        click.echo("Error: lsd import needs an active run", err=True)
        raise SystemExit(1)
    folder = Path(iteration_dir)
    if input_file is None:
        found = sorted(folder.glob("*.lsd"))
        if len(found) != 1:
            click.echo(
                f"Error: expected exactly one .lsd file in {folder}, found {len(found)}; "
                "use --input",
                err=True,
            )
            raise SystemExit(1)
        input_file = str(found[0])
    from ailsa.record.lsdrec import import_solver_outputs

    try:
        info = import_solver_outputs(
            run, folder, input_file=input_file, purpose=purpose, parent=parent
        )
    except Exception as exc:
        click.echo(f"Error: {exc}", err=True)
        raise SystemExit(1) from exc
    if output_format == "json":
        click.echo(
            json.dumps(
                {
                    "iteration": info["iteration"],
                    "outcome": info["outcome"],
                    "count": info["count"],
                    "provenance": "imported",
                },
                indent=2,
            )
        )
    else:
        click.echo(f"Imported as {info['iteration']} ({info['outcome']}, {info['count']} solutions)")


def _get_default_table_path() -> Path:
    """Get the default HOSE lookup table path."""
    import ailsa

    package_dir = Path(ailsa.__file__).parent

    # Check project data directory (development install)
    # package_dir = .../ailsa/src/ailsa → project_root = .../ailsa
    project_root = package_dir.parent.parent
    project_table = project_root / "data" / "reference" / "hose_nmrshiftdb.json.gz"
    if project_table.exists():
        return project_table

    # Check package data (pip install)
    package_table = package_dir / "data" / "hose_nmrshiftdb.json.gz"
    if package_table.exists():
        return package_table

    # Check user home directory
    home_table = Path.home() / ".lucy" / "hose_nmrshiftdb.json.gz"
    if home_table.exists():
        return home_table

    raise FileNotFoundError(
        "HOSE lookup table not found. "
        "Build with: ailsa predict build-table --source nmrshiftdb"
    )


def _get_schema_path() -> Path:
    """Get the constraint inventory v2 JSON Schema path.

    Resolution order:
    1. Bundled within the installed package (src/ailsa/data/schemas/) — works for
       regular pip installs where the schemas/ repo-root directory is not present.
    2. Repo root schemas/ directory — works for editable installs and development.

    This ensures the CLI works when invoked from any directory (e.g. analysis/iteration_NN/)
    and for any install mode.
    """
    import ailsa

    package_dir = Path(ailsa.__file__).parent

    # 1. Bundled within the installed package (pip install)
    bundled = package_dir / "data" / "schemas" / "constraint_inventory_v2.json"
    if bundled.exists():
        return bundled

    # 2. Repo root (editable install / development)
    # src/ailsa -> src -> repo_root
    project_root = package_dir.parent.parent
    repo_schema = project_root / "schemas" / "constraint_inventory_v2.json"
    if repo_schema.exists():
        return repo_schema

    raise FileNotFoundError(
        "Schema not found. Re-install the package or check the schemas/ directory."
    )


def _extract_inventory_block(content: str) -> str | None:
    """Extract JSON from between v2 inventory delimiters, stripping '; ' prefix.

    Returns the extracted JSON string, or None if no v2 inventory block is found
    or if the block is malformed (START delimiter present but END delimiter missing).

    Lines that are exactly ';' (blank comment lines) are mapped to empty strings.
    """
    lines = content.splitlines()
    in_block = False
    found_end = False
    json_lines: list[str] = []
    for line in lines:
        if "=== CONSTRAINT INVENTORY v2 ===" in line:
            in_block = True
            continue
        if "=== END CONSTRAINT INVENTORY ===" in line and in_block:
            found_end = True
            break
        if in_block:
            if line.startswith("; "):
                json_lines.append(line[2:])  # strip "; " prefix (exactly 2 chars)
            elif line == ";":
                json_lines.append("")
    if not json_lines:
        return None
    if not found_end:
        # START delimiter was present but END was never found — malformed block.
        # Returning partial content would mask structural corruption of the LSD file.
        return None
    return "\n".join(json_lines)


def _record_nearest_line(
    smiles_file: str | Path,
    result: object,
    shifts: list[float],
    tolerance: float,
    predictor: object,
) -> str | None:
    from ailsa.record.resolve import current_run_for_tool

    run = current_run_for_tool("lsd rank")
    if run is None:
        return None
    try:
        from ailsa.record.rankrec import predictor_info, record_nearest_line

        ranking_id = record_nearest_line(
            run,
            result,
            smiles_file=Path(smiles_file),
            shifts=shifts,
            tolerance=tolerance,
            predictor_info=predictor_info(predictor),
        )
    except Exception as exc:
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return None
    _ranking_hint(ranking_id)
    return ranking_id


_NEW_CANDIDATE_KEYS = ("posterior", "log_evidence")
_NEW_ATOM_KEYS = ("sigma", "status", "support")


def _is_shiftpred(predictor: object) -> bool:
    return hasattr(predictor, "scoring_path")


def _predictor_top_level(predictor: object, order_by: str) -> dict[str, object]:
    """Top-level provenance keys of a ranking JSON: order basis and (shiftpred) predictor."""
    out: dict[str, object] = {"order_by": order_by}
    if _is_shiftpred(predictor):
        from ailsa.prediction.shiftpred_backend import backend_info

        info = backend_info(predictor)  # type: ignore[arg-type]
        out["backend"] = info["backend"]
        out["tier"] = info["tier"]
        out["shiftpred_version"] = info["version"]
    return out


def _candidate_dict(c: object) -> dict[str, object]:
    """asdict of an assigned candidate; shiftpred-only keys are kept only when set so the
    HOSE output keeps exactly the keys it always had."""
    from dataclasses import asdict

    d: dict[str, Any] = asdict(c)  # type: ignore[call-overload]
    for k in _NEW_CANDIDATE_KEYS:
        if d.get(k) is None:
            d.pop(k, None)
    for a in d.get("atoms", []):
        for k in _NEW_ATOM_KEYS:
            if a.get(k) is None:
                a.pop(k, None)
    return d


def _flag_summary(atoms: list[Any]) -> str:
    """Counts of carbons per status, e.g. '12 ok, 2 low support'; empty without flags."""
    counts: dict[str, int] = {}
    for a in atoms:
        st = getattr(a, "status", None)
        if st is None:
            continue
        label = "ok" if st == "ok" else str(st).replace("_", " ")
        counts[label] = counts.get(label, 0) + 1
    if not counts:
        return ""
    ordered = sorted(counts.items(), key=lambda kv: (kv[0] != "ok", kv[0]))
    return ", ".join(f"{n} {label}" for label, n in ordered)


def _order_line(predictor: object, order_by: str) -> str:
    if order_by == "posterior" and _is_shiftpred(predictor):
        return f"ordered by shiftpred posterior ({getattr(predictor, 'tier', '?')} tier)"
    return "ordered by MAE (HOSE backend)"



def _perform_ranking(
    smiles_file: str | Path,
    experimental_shifts: list[float],
    top: int = 10,
    tolerance: float = 3.0,
    table: str | Path | None = None,
    output_format: str = "text",
    _silent: bool = False,
    db: str | Path | None = None,
    max_radius: int = 6,
    _record: bool = False,
    backend: str | None = None,
    solvent: str | None = None,
) -> dict | None:
    """Rank LSD solutions by 13C spectrum similarity.

    Module-private helper extracted from lsd_rank so that the pylsd run
    command (Plan 02) can call ranking logic as a direct Python function call
    without spawning a subprocess (D-14).

    The 13C predictor backing the ranker is resolved through the SHARED
    ``resolve_c13_predictor`` ladder (RANK-01) — the exact same DB-first
    4-tier priority used by ``ailsa predict c13`` — so the two CLIs produce
    identical per-shift predictions for the same molecule. Backend selection
    lives ONLY in that helper; this function does not branch on db/table.

    Args:
        smiles_file: Path to a file containing SMILES strings (one per line).
        experimental_shifts: List of experimental 13C shift values in ppm.
        top: Number of top solutions to return.
        tolerance: Tolerance in ppm for shift matching.
        table: Explicit JSON HOSE lookup table path (backend priority 2).
        output_format: 'text' (echo to stdout, return None) or 'json'
            (echo JSON to stdout AND return the data dict for callers).
        _silent: When True, suppress click.echo output (used by pylsd_run to
            avoid the double-JSON-echo bug: _perform_ranking normally echoes
            JSON to stdout when output_format='json', and pylsd_run would then
            echo a second outer wrapper — passing _silent=True prevents the
            inner echo so only the outer wrapper is written).
        db: Explicit SQLite HOSE database path (backend priority 1).
        max_radius: Maximum HOSE radius for prediction (default 6; must match
            ``predict c13`` for identical predictions).

    Returns:
        When output_format == 'json': the data dict (for pylsd_run embedding).
        When output_format == 'text': None.

    Raises:
        SystemExit(1): On file not found, parse failure, empty solutions,
            no resolvable backend, or ranker init failure.
    """
    # Load solutions from SMILES file
    try:
        solutions = LSDOutputParser.parse_smiles_file(smiles_file)
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except Exception as e:
        click.echo(f"Error loading SMILES file: {e}", err=True)
        raise SystemExit(1)

    if not solutions:
        click.echo("Error: No SMILES found in file", err=True)
        raise SystemExit(1)

    # Resolve the 13C predictor through the SHARED backend ladder (RANK-01),
    # then build the ranker on it. Backend selection (explicit db -> explicit
    # table -> auto-detect DB -> auto-detect JSON table) lives only in
    # resolve_c13_predictor, so this path is identical to predict c13.
    try:
        predictor = resolve_c13_predictor(
            db=db, table=table, max_radius=max_radius, backend=backend, solvent=solvent
        )
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    ranker = SolutionRanker(predictor, tolerance=tolerance)  # type: ignore[arg-type]

    result = ranker.rank(solutions, experimental_shifts, top_n=top)

    ranking_id: str | None = None
    if _record:
        ranking_id = _record_nearest_line(
            smiles_file, result, experimental_shifts, tolerance, predictor
        )

    margin = margin_block(
        [s.log_evidence for s in result.solutions],
        [s.posterior for s in result.solutions],
        [s.mae for s in result.solutions],
        shiftpred=_is_shiftpred(predictor),
    )

    # Output results
    if output_format == "json":
        data = {
            **_predictor_top_level(predictor, result.order_by),
            "total_solutions": result.total_solutions,
            "ranked_count": result.ranked_count,
            "skipped_count": result.skipped_count,
            "experimental_shifts": result.experimental_shifts,
            "tolerance": result.tolerance,
            "solutions": [
                {
                    "rank": i + 1,
                    "solution_index": sol.solution_index,
                    "smiles": sol.smiles,
                    "mae": round(sol.mae, 3),
                    "quality": sol.quality_label,
                    "deviations": [round(d, 2) for d in sol.all_deviations],
                    "within_3ppm": sol.within_tolerance(3.0),
                    "within_5ppm": sol.within_tolerance(5.0),
                    "total_carbons": sol.total_carbons,
                    "max_deviation": round(sol.max_deviation, 2),
                    "prediction_rate": round(sol.prediction_rate, 3),
                    # Keep matched_count for backward compatibility
                    "matched_count": sol.matched_count,
                    "has_aromatic_ring": sol.has_aromatic_ring,
                    **(
                        {"posterior": sol.posterior, "log_evidence": sol.log_evidence}
                        if sol.posterior is not None
                        else {}
                    ),
                    **(
                        {
                            # one entry per predicted carbon, tied to its atom and line
                            "assignments": [
                                {
                                    "atom_index": a.atom_index,
                                    "predicted_shift": round(a.predicted_shift, 2),
                                    "closest_experimental": a.closest_experimental,
                                    "error": None if a.error is None else round(a.error, 2),
                                    "sigma": a.sigma,
                                    "status": a.status,
                                    "support": a.support,
                                }
                                for a in sol.assignments
                            ]
                        }
                        if any(a.status is not None for a in sol.assignments)
                        else {}
                    ),
                }
                for i, sol in enumerate(result.solutions)
            ],
            "margin": margin,
            "warnings": result.warnings,
        }
        if ranking_id is not None:
            data["ranking_id"] = ranking_id
        if not _silent:
            click.echo(json.dumps(data, indent=2))
        return data
    else:
        click.echo(_order_line(predictor, result.order_by))
        click.echo(f"Ranking {result.total_solutions} LSD solutions")
        click.echo(f"  Successfully ranked: {result.ranked_count}")
        click.echo(f"  Skipped (no SMILES): {result.skipped_count}")
        click.echo(f"  Experimental peaks: {len(experimental_shifts)}")
        click.echo()

        if result.solutions:
            click.echo(f"Top {len(result.solutions)} solutions:")
            click.echo("-" * 70)
            for i, sol in enumerate(result.solutions):
                # Primary line: rank, solution index, match count, MAE with quality label
                click.echo(
                    f"{i+1:3}. Solution {sol.solution_index}: "
                    f"Matched={sol.matched_count}/{sol.total_carbons} "
                    f"MAE={sol.mae:.2f} ppm ({sol.quality_label})"
                    + (f" posterior={sol.posterior:.3f}" if sol.posterior is not None else "")
                )
                if i < 5:
                    flags = _flag_summary(sol.assignments)
                    if flags:
                        click.echo(f"     carbons: {flags}")
                # SMILES on second line
                click.echo(f"     {sol.smiles}")
                # Tolerance summary on third line
                click.echo(f"     {sol.tolerance_summary()}")
            click.echo(margin_line(margin))
        else:
            click.echo("No solutions could be ranked.")

        # Print warnings
        if result.warnings:
            click.echo()
            for warning in result.warnings:
                click.echo(f"WARNING: {warning}")

        return None


def _validate_and_parse_inventory(lsd_file: str | Path) -> dict | None:
    """Parse and validate the constraint inventory block in an LSD file.

    Module-private helper extracted from lsd_validate_inventory so that the
    pylsd run command (Plan 02) can call inventory validation as a direct
    Python function call (D-13).

    Args:
        lsd_file: Path to the LSD input file containing a v2 inventory block.

    Returns:
        The parsed inventory instance dict when a valid v2 block is present.
        None when no v2 inventory block is found (not an error — caller decides
        how to handle the no-block case, e.g. pylsd_run treats it as a fallback).

    Raises:
        SystemExit(1): On file read error, v1 block detected, JSON parse
            failure, or schema validation failure. Prints appropriate error
            to stderr via click.echo(err=True) before raising.
    """
    try:
        content = Path(lsd_file).read_text(encoding="utf-8")
    except (PermissionError, OSError) as e:
        click.echo(f"Error: Cannot read file: {e}", err=True)
        raise SystemExit(1)

    # Check for v1 block (per D-02 — emit error and exit 1)
    if "=== CONSTRAINT INVENTORY v1 ===" in content:
        click.echo(
            "Invalid: Legacy v1 inventory detected — upgrade to v2 format",
            err=True,
        )
        raise SystemExit(1)

    # Extract the v2 inventory block
    raw_json = _extract_inventory_block(content)
    if raw_json is None:
        # Distinguish ABSENT (no block at all) from PRESENT-MALFORMED (START without END).
        # MALFORMED is a hard error: a truncated LSD file should not silently fall through
        # to the D-13b grep fallback (D-13a/WR-01 fix).
        if "=== CONSTRAINT INVENTORY v2 ===" in content:
            click.echo(
                "Error: Malformed inventory block — START delimiter found but END "
                "delimiter is missing. Reconcile the LSD file before running pylsd.",
                err=True,
            )
            raise SystemExit(1)
        # No block at all — not an error at this level; caller decides
        return None

    # Parse JSON
    try:
        instance = json.loads(raw_json)
    except json.JSONDecodeError as e:
        click.echo(f"Error: JSON parse failure in inventory block: {e}", err=True)
        raise SystemExit(1)

    # Load schema and validate
    try:
        schema_path = _get_schema_path()
        with open(schema_path) as f:
            schema = json.load(f)
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    validator = jsonschema.Draft202012Validator(schema)
    errors = list(validator.iter_errors(instance))

    if errors:
        error_dicts = [
            {
                "message": e.message,
                "path": list(e.absolute_path),
                "validator": e.validator,
            }
            for e in errors
        ]
        click.echo(
            f"Error: Invalid constraint inventory v2 ({len(errors)} error(s)): "
            + "; ".join(d["message"] for d in error_dicts),
            err=True,
        )
        raise SystemExit(1)

    return instance


@lsd.command("validate-inventory")
@click.argument("lsd_file", type=click.Path(exists=True))
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format (json for machine-readable, used by devils-advocate).",
)
def lsd_validate_inventory(lsd_file: str, output_format: str) -> None:
    """Validate the constraint inventory block in an LSD file.

    LSD_FILE is the path to the LSD input file containing a v2 inventory block.
    Exits 0 if valid, 1 if invalid or no inventory found.
    """
    # --- File read (needed for format-aware error output on read failures) ---
    try:
        content = Path(lsd_file).read_text(encoding="utf-8")
    except (PermissionError, OSError) as e:
        if output_format == "json":
            click.echo(json.dumps({
                "valid": False,
                "file": lsd_file,
                "errors": [
                    {
                        "message": f"Cannot read file: {e}",
                        "validator": "file_access",
                    }
                ],
            }, indent=2))
        else:
            click.echo(f"Error: Cannot read file: {e}", err=True)
        raise SystemExit(1)

    # --- v1 block check (format-aware output) ---
    if "=== CONSTRAINT INVENTORY v1 ===" in content:
        if output_format == "json":
            click.echo(json.dumps({
                "valid": False,
                "file": lsd_file,
                "errors": [
                    {
                        "message": "Legacy v1 inventory detected — upgrade to v2 format",
                        "validator": "version",
                    }
                ],
            }, indent=2))
        else:
            click.echo(
                "Invalid: Legacy v1 inventory detected — upgrade to v2 format"
            )
        raise SystemExit(1)

    # --- Delegate parsing + validation to helper ---
    # We re-use _validate_and_parse_inventory for the core logic but must handle
    # the "no block" and "schema error" cases with format-aware CLI output.
    # To avoid duplicating the file-read / v1-check already done above, we call
    # the helper and map its behaviour to the CLI's output contract.

    # Extract block directly (avoid re-reading the file)
    raw_json = _extract_inventory_block(content)
    if raw_json is None:
        if output_format == "json":
            click.echo(json.dumps({
                "valid": False,
                "file": lsd_file,
                "errors": [
                    {
                        "message": f"No v2 inventory block found in {lsd_file}",
                        "validator": "block_presence",
                    }
                ],
            }, indent=2))
        else:
            click.echo(f"Invalid: No v2 inventory block found in {lsd_file}")
        raise SystemExit(1)

    # Parse JSON
    try:
        instance = json.loads(raw_json)
    except json.JSONDecodeError as e:
        if output_format == "json":
            click.echo(json.dumps({
                "valid": False,
                "file": lsd_file,
                "errors": [
                    {
                        "message": f"Invalid JSON in inventory block: {e}",
                        "validator": "json_parse",
                    }
                ],
            }, indent=2))
        else:
            click.echo(f"Invalid: JSON parse failure in inventory block: {e}")
        raise SystemExit(1)

    # Load schema and validate
    try:
        schema_path = _get_schema_path()
        with open(schema_path) as f:
            schema = json.load(f)
    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    validator = jsonschema.Draft202012Validator(schema)
    errors = list(validator.iter_errors(instance))

    if not errors:
        if output_format == "json":
            click.echo(json.dumps({
                "valid": True,
                "file": lsd_file,
                "version": 2,
                "inventory": instance,  # full parsed inventory for devils-advocate G2/G3 gates
            }, indent=2))
        else:
            click.echo("Valid constraint inventory v2")
    else:
        error_dicts = [
            {
                "message": e.message,
                "path": list(e.absolute_path),
                "validator": e.validator,
            }
            for e in errors
        ]
        if output_format == "json":
            click.echo(json.dumps({
                "valid": False,
                "file": lsd_file,
                "errors": error_dicts,
            }, indent=2))
        else:
            click.echo(f"Invalid constraint inventory v2 ({len(errors)} error(s)):")
            for err in error_dicts:
                path_str = " > ".join(str(p) for p in err["path"]) if err["path"] else "root"
                click.echo(f"  [{path_str}] {err['message']}")
        raise SystemExit(1)


def _ranking_hint(ranking_id: str) -> None:
    click.echo(
        f"Recorded ranking {ranking_id} "
        f"(use: ailsa run finalize --ranking latest or --ranking {ranking_id})",
        err=True,
    )


def _record_assigned(
    lsd_files: tuple[str, ...], result: object, tolerance: float, predictor: object
) -> str | None:
    """Write the ranking artefact in an active run; a record problem never changes the output."""
    from ailsa.record.resolve import current_run_for_tool

    run = current_run_for_tool("lsd rank")
    if run is None:
        return None
    try:
        from ailsa.record.rankrec import predictor_info, record_ranking

        ranking_id = record_ranking(
            run,
            result,
            lsd_files=[Path(f) for f in lsd_files],
            method="assigned",
            tolerance=tolerance,
            predictor_info=predictor_info(predictor),
        )
    except Exception as exc:
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return None
    _ranking_hint(ranking_id)
    return ranking_id


def _rank_assigned_cli(
    lsd_files: tuple[str, ...],
    top: int,
    tolerance: float,
    db: str | None,
    table: str | None,
    max_radius: int,
    output_format: str,
    backend: str | None = None,
    solvent: str | None = None,
) -> None:
    """Atom-by-atom ranking for ``ailsa lsd rank --assigned``."""
    from ailsa.ranking.assigned import rank_assigned

    try:
        predictor = resolve_c13_predictor(
            db=db, table=table, max_radius=max_radius, backend=backend, solvent=solvent
        )
        result = rank_assigned([Path(f) for f in lsd_files], predictor, tolerance=tolerance)
    except (ValueError, FileNotFoundError, RuntimeError) as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1) from None
    ranking_id = _record_assigned(lsd_files, result, tolerance, predictor)
    margin = margin_block(
        [c.log_evidence for c in result.candidates],
        [c.posterior for c in result.candidates],
        [c.mae for c in result.candidates],
        shiftpred=_is_shiftpred(predictor),
    )
    if output_format == "json":
        data: dict[str, object] = {
            "mode": "assigned",
            **_predictor_top_level(predictor, result.order_by),
            "total_solutions": result.total,
            "distinct_structures": result.distinct,
            "skipped": result.skipped,
            "tolerance": tolerance,
            "observed_shifts": result.observed,
            "margin": margin,
            "warnings": result.warnings,
            "candidates": [_candidate_dict(c) for c in result.candidates[:top]],
        }
        if ranking_id is not None:
            data["ranking_id"] = ranking_id
        click.echo(json.dumps(data, indent=2))
        return
    click.echo(
        f"Atom-by-atom ranking: {result.total} solutions, {result.distinct} distinct structures"
        f" ({result.skipped} skipped); observed shifts for {len(result.observed)} carbons"
    )
    click.echo(_order_line(predictor, result.order_by))
    for w in result.warnings:
        click.echo(f"  Warning: {w}")
    click.echo(
        f"\nRank  posterior   MAE   within {tolerance:g} ppm  max error (LSD atom)  SMILES"
    )
    for c in result.candidates[:top]:
        post = f"{c.posterior:9.4f}" if c.posterior is not None else "        -"
        click.echo(
            f"{c.rank:4d} {post} {c.mae:6.2f}   {c.within_tolerance:3d}/{c.compared:<3d}        "
            f"{c.max_error:5.1f} (C{c.worst_atom})       {c.smiles}"
        )
    click.echo(margin_line(margin))
    for c in result.candidates[:5]:
        flags = _flag_summary(c.atoms)
        if flags:
            click.echo(f"  rank {c.rank} carbons: {flags}")


@lsd.command("rank")
@click.argument("smiles_file", type=click.Path(exists=True), required=False)
@click.option(
    "--assigned",
    "assigned",
    type=click.Path(exists=True, dir_okay=False),
    multiple=True,
    help="Atom-by-atom mode: the LSD input file of a run (repeat for several runs). "
    "Compares each carbon's predicted shift with the observed shift of that same LSD atom.",
)
@click.option(
    "--spectrum",
    "-s",
    type=click.Path(exists=True),
    default=None,
    help="Path to Bruker 13C spectrum directory for experimental shifts.",
)
@click.option(
    "--shifts",
    type=str,
    default=None,
    help="Comma-separated list of experimental 13C shifts in ppm.",
)
@click.option(
    "--top",
    "-n",
    type=int,
    default=10,
    help="Number of top results to show.",
)
@click.option(
    "--tolerance",
    "-t",
    type=float,
    default=3.0,
    help="Tolerance in ppm for shift matching.",
)
@click.option(
    "--db",
    type=click.Path(exists=True),
    default=None,
    help="Path to SQLite HOSE database (auto-detected if not set).",
)
@click.option(
    "--table",
    type=click.Path(exists=True),
    default=None,
    help="Path to HOSE lookup table (auto-detected if not set).",
)
@click.option(
    "--max-radius",
    type=int,
    default=6,
    help="Maximum HOSE radius (default 6; must match predict c13 for "
    "identical predictions). HOSE backend only.",
)
@click.option(
    "--backend",
    type=click.Choice(["shiftpred-fast", "shiftpred-accurate", "hose"]),
    default=None,
    help="Shift predictor: default shiftpred-fast; hose is for comparisons and is "
    "never chosen automatically (--db/--table alone select it, announced on stderr).",
)
@click.option(
    "--solvent",
    type=str,
    default=None,
    help="Solvent for the accurate tier (default: unknown): CDCl3, CD3OD (MeOD), DMSO, C6D6, "
    "Acetone, CD3CN, CD2Cl2, Pyr or D2O; other solvents are refused.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format.",
)
def lsd_rank(
    smiles_file: str | None,
    assigned: tuple[str, ...],
    spectrum: str | None,
    shifts: str | None,
    top: int,
    tolerance: float,
    db: str | None,
    table: str | None,
    max_radius: int,
    backend: str | None,
    solvent: str | None,
    output_format: str,
) -> None:
    """Rank LSD solutions by 13C spectrum similarity.

    SMILES_FILE is a file containing SMILES strings (one per line),
    typically the output from outlsd.

    Provide experimental shifts via --spectrum (Bruker 13C directory) or
    --shifts (comma-separated ppm values).

    The predictor is resolved exactly as for ``ailsa predict c13`` (RANK-01):
    shiftpred fast tier by default, --backend shiftpred-accurate for the accurate
    tier, --backend hose (or --db/--table alone) for the HOSE ladder. If the
    chosen shiftpred tier is unusable the command stops; it never falls back.

    Examples:

      ailsa lsd rank outlsd.out --spectrum data/Ibuprofen/2

      ailsa lsd rank solutions.smi --shifts "180.5,140.8,137.0,129.4"

    Atom-by-atom mode (--assigned): LSD numbers the atoms of every solution as in
    its input, so each carbon's predicted shift is compared with the observed
    shift of that same atom, read from SHIX lines or from the first number in the
    carbon's MULT comment ("MULT 1 C 2 0 ; 155.71"). The solutions come from the
    .sol file next to the input; SMILES_FILE and --shifts are not needed. Write
    DUPL 1 in the input so that LSD keeps every atom assignment.

      ailsa lsd rank --assigned iteration_05/compound.lsd
    """
    if backend is None and (db or table):
        click.echo(
            "Note: using the HOSE backend because --db/--table was given "
            "(add --backend to choose explicitly).",
            err=True,
        )
    if assigned:
        _rank_assigned_cli(
            assigned, top, tolerance, db, table, max_radius, output_format, backend, solvent
        )
        return
    if smiles_file is None:
        click.echo("Error: Provide SMILES_FILE (or --assigned LSD_FILE)", err=True)
        raise SystemExit(1)
    # Get experimental shifts
    if spectrum and shifts:
        click.echo("Error: Provide either --spectrum or --shifts, not both", err=True)
        raise SystemExit(1)

    if not spectrum and not shifts:
        click.echo("Error: Provide --spectrum or --shifts", err=True)
        raise SystemExit(1)

    experimental_shifts: list[float] = []

    if shifts:
        # Parse comma-separated shifts
        try:
            experimental_shifts = [float(s.strip()) for s in shifts.split(",")]
        except ValueError:
            click.echo("Error: Invalid shifts format. Use comma-separated numbers.", err=True)
            raise SystemExit(1)
    else:
        # Read from spectrum
        try:
            spec = BrukerReader.read_1d(str(spectrum))
            if spec.nucleus != "13C":
                click.echo(f"Warning: Spectrum is {spec.nucleus}, expected 13C", err=True)
            # Pick peaks
            peaks = AdaptivePeakPicker.pick_peaks(spec)
            experimental_shifts = [p.ppm for p in peaks]
        except Exception as e:
            click.echo(f"Error reading spectrum: {e}", err=True)
            raise SystemExit(1)

    if not experimental_shifts:
        click.echo("Error: No experimental shifts found", err=True)
        raise SystemExit(1)

    _perform_ranking(
        smiles_file,
        experimental_shifts,
        top,
        tolerance,
        table,
        output_format,
        db=db,
        max_radius=max_radius,
        _record=True,
        backend=backend,
        solvent=solvent,
    )


def _record_analysis(
    results: Sequence[object], sol_file: str, lsd_file: str, solution: int | None
) -> None:
    """Save the correlation analysis in an active run; failures only print one stderr line."""
    from ailsa.record.resolve import current_run_for_tool

    run = current_run_for_tool("lsd analyze")
    if run is None:
        return
    try:
        from ailsa.record.rankrec import record_analysis

        rel = record_analysis(
            run,
            results,
            sol_file=Path(sol_file),
            lsd_file=Path(lsd_file),
            total=len(results) if solution is None else None,
        )
    except Exception as exc:
        click.echo(f"ailsa: record write failed: {exc}", err=True)
        return
    if rel is None:
        click.echo("ailsa: analysis not recorded: input not registered by ailsa lsd run", err=True)
    else:
        click.echo(f"Recorded analysis {rel}", err=True)


@lsd.command("analyze")
@click.argument("sol_file", type=click.Path(exists=True))
@click.argument("lsd_file", type=click.Path(exists=True))
@click.option(
    "--solution",
    "-s",
    type=int,
    default=None,
    help="Analyze specific solution number (1-based). All if not set.",
)
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format.",
)
@click.option(
    "--draw",
    "-d",
    type=click.Path(),
    default=None,
    help="Draw structure with LSD atom numbers. Use {n} for solution number (e.g., 'solution_{n}.png').",
)
def lsd_analyze(
    sol_file: str, lsd_file: str, solution: int | None, output_format: str, draw: str | None
) -> None:
    """Analyze J-coupling path lengths in LSD solutions.

    SOL_FILE is the .sol file containing molecular connectivity from LSD.
    LSD_FILE is the .lsd input file containing HMBC correlations.

    For each HMBC correlation, computes the actual path length (number of bonds)
    between the carbon and proton-bearing carbon using BFS on the molecular graph.
    This determines whether correlations are ²J, ³J, ⁴J, etc.

    Use --draw to generate structure images with LSD atom numbering, useful for
    interpreting the HMBC correlation table.

    Examples:

      ailsa lsd analyze compound.sol compound.lsd

      ailsa lsd analyze compound.sol compound.lsd --solution 2 --format json

      ailsa lsd analyze compound.sol compound.lsd --draw solution_{n}.png
    """
    # Parse solution graphs for drawing (if requested)
    solution_graphs = None
    if draw:
        from ailsa.lsd.analyzer import LSDSolutionAnalyzer as Analyzer
        solution_graphs = {g.solution_number: g for g in Analyzer.parse_sol_file(sol_file)}

    results = LSDSolutionAnalyzer.analyze(
        sol_path=sol_file,
        lsd_path=lsd_file,
        solution_number=solution,
    )

    if not results:
        click.echo("No solutions found or solution number not in file.", err=True)
        raise SystemExit(1)

    _record_analysis(results, sol_file, lsd_file, solution)

    if output_format == "json":
        solutions_data = []
        for r in results:
            sol_data = {
                "solution_number": r.solution_number,
                "all_2j_3j": r.all_2j_3j,
                "max_j": r.max_j,
                "correlations": [
                    {
                        "carbon_idx": c.carbon_idx,
                        "proton_idx": c.proton_idx,
                        "carbon_shift": c.carbon_shift,
                        "path_length": c.path_length,
                        "j_coupling": c.j_coupling,
                        "j_notation": c.j_notation,
                    }
                    for c in r.correlations
                ],
            }
            # Add SMILES and image path if graphs available
            if solution_graphs and r.solution_number in solution_graphs:
                graph = solution_graphs[r.solution_number]
                sol_data["smiles"] = graph.to_smiles()
                if draw:
                    img_path = draw.replace("{n}", str(r.solution_number))
                    if graph.draw_with_atom_numbers(img_path):
                        sol_data["image_path"] = img_path
            solutions_data.append(sol_data)
        data = {"solutions": solutions_data}
        click.echo(json.dumps(data, indent=2))
    else:
        for r in results:
            click.echo(r.summary())
            click.echo()
            click.echo("HMBC Correlations:")
            click.echo("-" * 55)
            click.echo(f"{'C#':>4} {'H#':>4} {'C (ppm)':>10} {'Path':>6} {'J-coupling':>12}")
            click.echo("-" * 55)

            for c in r.correlations:
                shift_str = f"{c.carbon_shift:.2f}" if c.carbon_shift else "?"
                path_str = str(c.path_length) if c.path_length is not None else "?"
                click.echo(
                    f"{c.carbon_idx:>4} {c.proton_idx:>4} {shift_str:>10} {path_str:>6} {c.j_notation:>12}"
                )

            click.echo()
            if r.all_2j_3j:
                click.echo("All correlations are ²J or ³J - no ELIM needed.")
            else:
                click.echo(
                    f"Contains {r.max_j}J correlations - ELIM may have been required."
                )

            # Generate structure image if requested
            if draw and solution_graphs and r.solution_number in solution_graphs:
                graph = solution_graphs[r.solution_number]
                img_path = draw.replace("{n}", str(r.solution_number))
                if graph.draw_with_atom_numbers(img_path):
                    smiles = graph.to_smiles()
                    click.echo(f"\nSMILES: {smiles}")
                    click.echo(f"Structure image: {img_path}")


def _read_inventory(content: str) -> tuple[dict[Any, Any] | None, str | None]:
    """Parse the v2 inventory of LSD text without raising: (inventory, error)."""
    if "=== CONSTRAINT INVENTORY v1 ===" in content:
        return None, "Legacy v1 inventory detected -- upgrade to v2 format"
    raw_json = _extract_inventory_block(content)
    if raw_json is None:
        if "=== CONSTRAINT INVENTORY v2 ===" in content:
            return None, "Malformed inventory block: START delimiter found but END is missing"
        return None, None
    try:
        instance = json.loads(raw_json)
    except json.JSONDecodeError as e:
        return None, f"JSON parse failure in inventory block: {e}"
    try:
        with open(_get_schema_path()) as f:
            schema = json.load(f)
    except (FileNotFoundError, OSError, json.JSONDecodeError) as e:
        return None, f"inventory schema unavailable: {e}"
    errors = list(jsonschema.Draft202012Validator(schema).iter_errors(instance))
    if errors:
        return None, (
            f"Invalid constraint inventory v2 ({len(errors)} error(s)): "
            + "; ".join(e.message for e in errors)
        )
    return instance, None


def _reviewer_role(run_dir: Path) -> dict[str, str]:
    """The caller's role as a payload fragment; empty when unknown (never raises)."""
    try:
        from ailsa.record import gates

        role = gates.caller_role(run_dir)
    except Exception:
        return {}
    return {"role": role} if role else {}


def _record_unreadable(lsd_file: str, error: str, raw_bytes: bytes | None) -> None:
    """Record a review of a file that could not be read or is not an LSD file."""
    from ailsa.record.fsutil import sha256_bytes
    from ailsa.record.resolve import current_run_for_tool

    try:
        ref = current_run_for_tool("lsd validate")
    except Exception:
        return
    if ref is None:
        return
    payload: dict[str, Any] = {
        "validator": "ailsa lsd validate",
        "verdict": "unreadable",
        "checks": [],
        "check_ids": "",
        "error": error[:300],
        "path": str(Path(lsd_file).resolve()),
        **_reviewer_role(ref.run_dir),
    }
    if raw_bytes is not None:
        payload["lsd_sha256"] = sha256_bytes(raw_bytes)
    try:
        from ailsa.record.log import append_event

        append_event(
            ref.run_dir,
            "validation.result",
            payload,
            actor={"kind": "tool", "name": "ailsa gate"},
        )
    except Exception as exc:  # a record problem never changes the exit code
        click.echo(f"ailsa: record write failed: {exc}", err=True)


def _record_validation(
    report: Any,
    raw_bytes: bytes,
    lsd_file: str,
    approve: bool,
    override_reason: str | None,
) -> None:
    """Write validation.result into the active run and, with --approve, the DA's approval."""
    from ailsa.record import gates
    from ailsa.record.fsutil import sha256_bytes
    from ailsa.record.resolve import current_run_for_tool

    try:
        ref = current_run_for_tool("lsd validate")
    except Exception:
        ref = None
    if ref is None:
        if approve:
            click.echo("ailsa: no active run: approval not recorded", err=True)
        return
    run_dir = ref.run_dir
    sha = sha256_bytes(raw_bytes)
    path = str(Path(lsd_file).resolve())
    critical = [c.id for c in report.checks if c.status == "fail" and c.severity == "CRITICAL"]
    verdict = "critical" if report.exit_code() == 1 else "clean"
    try:
        from ailsa.record.log import append_event

        append_event(
            run_dir,
            "validation.result",
            {
                "validator": "ailsa lsd validate",
                "verdict": verdict,
                "checks": [
                    {"id": c.id, "severity": c.severity, "status": c.status}
                    for c in report.checks
                ],
                "check_ids": ",".join(critical),
                "lsd_sha256": sha,
                "path": path,
                **_reviewer_role(run_dir),
            },
            actor={"kind": "tool", "name": "ailsa gate"},
        )
    except Exception as exc:  # a record problem never changes the validation result
        click.echo(f"ailsa: record write failed: {exc}", err=True)
    if not approve:
        return
    if gates.frontier_run(run_dir):
        role = gates.caller_role(run_dir)
        if role is None:
            gates.warn(
                run_dir,
                "gate_unattributed",
                "approval written by a caller without an agent id",
            )
        elif role != gates.DA_ROLE:
            gates.refuse(
                run_dir,
                gates.GATE_SOLVER_INPUT,
                f"only the devil's advocate approves a solver input (caller: {role})",
                lsd_sha256=sha,
                path=path,
            )
    if critical and not (override_reason and override_reason.strip()):
        gates.refuse(
            run_dir,
            gates.GATE_SOLVER_INPUT,
            f"CRITICAL checks {', '.join(critical)}: fix them, or approve with "
            "--override-reason naming why they do not apply",
            lsd_sha256=sha,
            path=path,
        )
    gates.record_decision(
        run_dir,
        gates.GATE_SOLVER_INPUT,
        "approved",
        lsd_sha256=sha,
        path=path,
        overridden=critical,
        reason=override_reason if critical else None,
    )


@lsd.command("validate")
@click.argument("lsd_file", type=click.Path())
@click.option("--previous", "previous", type=click.Path(), default=None,
              help="LSD file of the previous iteration (enables the diff checks).")
@click.option("--formula", default=None, help="Molecular formula for the H budget.")
@click.option("--iteration", type=int, default=None, help="Iteration number (default: inventory).")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["text", "json"]),
    default="text",
    help="Output format (json for machine-readable, used by devils-advocate).",
)
@click.option(
    "--approve",
    is_flag=True,
    default=False,
    help="Record the devil's advocate's approval of this exact file content in the active run; "
    "the solver refuses unapproved files in an AILSA team run.",
)
@click.option(
    "--override-reason",
    "override_reason",
    default=None,
    help="With --approve despite CRITICAL checks: why they do not apply.",
)
def lsd_validate(
    lsd_file: str,
    previous: str | None,
    formula: str | None,
    iteration: int | None,
    output_format: str,
    approve: bool,
    override_reason: str | None,
) -> None:
    """Mechanical structural checks on an LSD input file for the devil's advocate.

    Exit 0 no CRITICAL, 1 CRITICAL found, 2 unreadable or not an LSD file.
    """
    from ailsa.lsd.validate import NotAnLSDFile, decode_text, validate_file

    read_bytes: bytes | None = None

    def fail(msg: str) -> None:
        _record_unreadable(lsd_file, msg, read_bytes)
        if output_format == "json":
            click.echo(json.dumps({"file": lsd_file, "error": msg}, indent=2))
        else:
            click.echo(f"Error: {msg}", err=True)
        raise SystemExit(2)

    try:
        raw_bytes = Path(lsd_file).read_bytes()
        read_bytes = raw_bytes
        content = decode_text(raw_bytes)
    except OSError as e:
        fail(f"Cannot read file: {e}")
        return
    inventory, inv_error = _read_inventory(content)

    prev_inventory: dict[Any, Any] | None = None
    prev_error: str | None = None
    if previous is not None:
        try:
            prev_content = decode_text(Path(previous).read_bytes())
        except OSError as e:
            fail(f"Cannot read previous file: {e}")
            return
        prev_inventory, prev_error = _read_inventory(prev_content)

    try:
        report = validate_file(
            lsd_file,
            formula=formula,
            iteration=iteration,
            inventory=inventory,
            inventory_error=inv_error,
            previous_path=previous,
            previous_inventory=prev_inventory,
            previous_inventory_error=prev_error,
        )
    except NotAnLSDFile as e:
        fail(str(e))
        return
    except OSError as e:
        fail(f"Cannot read file: {e}")
        return

    if output_format == "json":
        click.echo(json.dumps(report.to_dict(), indent=2))
    else:
        for c in report.checks:
            click.echo(f"{c.status.upper()} {c.severity} {c.id}: {c.message}")
        click.echo(f"md5: {report.md5}")
    _record_validation(report, raw_bytes, lsd_file, approve, override_reason)
    raise SystemExit(report.exit_code())
