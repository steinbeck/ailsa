"""Inventory of benchmark run folders (identity-free, stdlib only).

For every run folder (one that holds a ``meta.json``) this lists its iterations, the LSD inputs
whose solution file is non-empty, the number of solutions per input and the run's molecular
formula. It reads only inside the run folders and never touches a truth table, so it may run on
the compute host. Other scripts (dereplication, assigned-shift ranking, tolerance measurements)
import it by path.

An iteration is a directory ``analysis/iteration_NN`` or ``analysis/iteration_NN_<family>``;
directories with the same NN form one iteration. Every other directory under ``analysis/``
(experimental arms, diagnostics, ...) is counted under ``other_dirs`` and is not an iteration.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

_ITER = re.compile(r"^iteration_(\d+)(?:_(.+))?$")
_SOL_HEADER = re.compile(r"^\d+\s+\d+$")


def count_solutions(sol_path: Path) -> int:
    """Number of solutions in an LSD .sol file (OUTLSD section: one ``N k`` header each)."""
    try:
        text = Path(sol_path).read_text(errors="replace")
    except OSError:
        return 0
    in_outlsd = False
    n = 0
    for raw in text.splitlines():
        line = raw.strip()
        if line == "OUTLSD":
            in_outlsd = True
            continue
        if not in_outlsd:
            continue
        if line == "0":
            break
        if _SOL_HEADER.match(line):
            n += 1
    return n


def _nonempty(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def _formula(run_dir: Path) -> str:
    try:
        meta = json.loads((run_dir / "meta.json").read_text())
    except (OSError, ValueError):
        return ""
    if not isinstance(meta, dict):
        return ""
    return str(meta.get("mf") or "").strip()


def inventory(run_dir: Path) -> dict:
    """Iterations, LSD inputs with solutions and the formula of one run folder."""
    run_dir = Path(run_dir)
    analysis = run_dir / "analysis"
    by_nn: dict[str, dict] = {}
    other_dirs: list[str] = []
    if analysis.is_dir():
        for sub in sorted(analysis.iterdir()):
            if not sub.is_dir():
                continue
            m = _ITER.match(sub.name)
            if not m:
                other_dirs.append(sub.name)
                continue
            nn = m.group(1)
            it = by_nn.setdefault(nn, {"name": nn, "lsd_files": [], "solutions": {}})
            for lsd in sorted(sub.glob("*.lsd")):
                sol = lsd.with_suffix(".sol")
                if _nonempty(sol):
                    rel = str(lsd.relative_to(run_dir))
                    it["lsd_files"].append(rel)
                    it["solutions"][rel] = count_solutions(sol)
    iterations = [by_nn[k] for k in sorted(by_nn, key=lambda s: (int(s), s))]
    return {
        "run": run_dir.name,
        "formula": _formula(run_dir),
        "iterations": iterations,
        "other_dirs": other_dirs,
        "has_solution_set": any(it["lsd_files"] for it in iterations),
    }


def last_iteration(inv: dict) -> dict | None:
    """The highest-numbered iteration that has at least one LSD input with solutions."""
    for it in reversed(inv.get("iterations", [])):
        if it.get("lsd_files"):
            return it
    return None


def iter_runs(roots: Iterable[Path]) -> Iterator[Path]:
    """Run folders (direct children holding meta.json) of each root, in name order."""
    for root in roots:
        root = Path(root)
        if not root.is_dir():
            continue
        for sub in sorted(root.iterdir()):
            if sub.is_dir() and (sub / "meta.json").is_file():
                yield sub


def unique_runs(roots: Iterable[Path]) -> list[Path]:
    """Run folders of all roots; ValueError when one folder name occurs under two roots.

    Results and grading key a run by its folder name, so two runs of the same name (for
    example the two arms of a paired benchmark passed together) would be merged silently.
    """
    runs = list(iter_runs(roots))
    first: dict[str, Path] = {}
    for run in runs:
        if run.name in first:
            raise ValueError(
                f"run folder {run.name} occurs under {first[run.name].parent} and {run.parent}; "
                "results are keyed by folder name, so pass one of them per invocation"
            )
        first[run.name] = run
    return runs
