#!/usr/bin/env python3
"""Seeded, stratified draw of the private evaluation sample and the team-spike datasets.

Every input is private and passed by argument; nothing real is stored in the repository.
Columns read (by header name, all others are ignored and never held in memory):
  index:      case, mf, experiments
  scorecard:  case, verdict, matched_rank
Answer-bearing columns (name, true_name, true_ik, top_ik, smiles, inchikey) are never read.

Outputs go to --out, which must lie outside any git work tree and must not hold
earlier outputs: sample.tsv, spike.tsv, cases.txt, spike-cases.txt, seed.txt, draw.log.
--check DIR prints aggregates only (no dataset names).

Usage (invented paths):
  draw_eval_sample.py --index /data/index.tsv \\
      --scorecard armA=/data/armA/scorecard.tsv --scorecard armB=/data/armB/scorecard.tsv \\
      --exclude-logcheck /data/logcheck.md --exclude CASE-X --sample-seed <seed> \\
      --spike-seed <seed> --out /data/eval-sample
  draw_eval_sample.py --check /data/eval-sample
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import random
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from gitguard import INSIDE, OUTSIDE, git_worktree_state  # noqa: E402

FORBIDDEN_COLUMNS = ("name", "true_name", "true_ik", "top_ik", "smiles", "inchikey")
NEEDED = ("HSQC", "HMBC")
STRATA_ORDER = ["le20", "21-25", "26-30", "ge31"]
ALLOCATION = {
    "le20": (3, 1),
    "21-25": (3, 3),
    "26-30": (3, 4),
    "ge31": (3, 5),
}
SPIKE_K = 3
SPIKE_MAX_HA = 15
_ELEMENT = re.compile(r"([A-Z][a-z]?)(\d*)")


class DrawError(Exception):
    pass


def heavy_atoms(formula: str) -> int:
    f = formula.strip()
    if not f or not re.fullmatch(r"(?:[A-Z][a-z]?\d*)+", f):
        raise ValueError(f"unparsable formula: {formula!r}")
    total = 0
    for sym, n in _ELEMENT.findall(f):
        if sym in ("H", "D"):
            continue
        total += int(n) if n else 1
    return total


def case_key(name: str) -> tuple[int, str]:
    m = re.search(r"(\d+)", name)
    return (int(m.group(1)) if m else -1, name)


def stratum(ha: int) -> str:
    if ha <= 20:
        return "le20"
    if ha <= 25:
        return "21-25"
    if ha <= 30:
        return "26-30"
    return "ge31"


def read_columns(path: Path, names: list[str]) -> list[dict[str, str]]:
    bad = [n for n in names if n in FORBIDDEN_COLUMNS]
    if bad:
        raise DrawError(f"refusing to read answer-bearing columns: {bad}")
    with open(path, newline="") as fh:
        reader = csv.reader(fh, delimiter="\t")
        header = next(reader)
        idx = {}
        for n in names:
            if n not in header:
                raise DrawError(f"{path}: column {n!r} missing")
            idx[n] = header.index(n)
        rows = []
        for r in reader:
            if not r:
                continue
            rows.append({n: (r[i] if i < len(r) else "") for n, i in idx.items()})
    return rows


def read_logcheck(path: Path) -> dict[str, str]:
    """Names from the 'Not blind (N ...)' and 'Weaker hints (N ...)' sections; count-checked."""
    text = Path(path).read_text()
    out: dict[str, str] = {}
    for label, source in (
        ("Not blind", "logcheck:not-blind"),
        ("Weaker hints", "logcheck:weaker-hints"),
    ):
        m = re.search(rf"^## {label} \((\d+) datasets", text, re.M)
        if not m:
            raise DrawError(f"logcheck section {label!r} not found")
        expected = int(m.group(1))
        body = text[m.end() :]
        nxt = re.search(r"^## ", body, re.M)
        body = body[: nxt.start()] if nxt else body
        names = set(re.findall(r"\bCASE\d+\b", body))
        if len(names) != expected:
            raise DrawError(
                f"logcheck section {label!r}: heading says {expected}, found {len(names)} names"
            )
        for n in names:
            out.setdefault(n, source)
    return out


def old_results(scorecards: list[tuple[str, Path]]) -> tuple[dict[str, dict], Counter]:
    res: dict[str, dict] = {}
    taken: Counter = Counter()
    for arm, path in scorecards:
        for r in read_columns(path, ["case", "verdict", "matched_rank"]):
            c = r["case"]
            if c in res:
                continue
            v = r["verdict"]
            res[c] = {"verdict": v, "rank": r["matched_rank"], "arm": arm}
            taken[arm] += 1
    return res, taken


def eligible(experiments: str, needed: tuple[str, ...] = NEEDED) -> bool:
    e = experiments.upper()
    return all(n.upper() in e for n in needed)


def verdict_kind(verdict: str) -> str:
    if verdict == "SOLVED_TOP1":
        return "solved"
    return "unsolved"


def draw_spike(
    pool: list[dict], seed: int, k: int = SPIKE_K, max_ha: int = SPIKE_MAX_HA
) -> list[dict]:
    cands = sorted(
        (p for p in pool if p["heavy_atoms"] <= max_ha and "COSY" in p["experiments"].upper()),
        key=lambda p: case_key(p["case"]),
    )
    rng = random.Random(seed)
    return rng.sample(cands, min(k, len(cands)))


def draw_sample(
    pool: list[dict],
    seed: int,
    allocation: dict[str, tuple[int, int]] = ALLOCATION,
    nr_cap: int = 4,
    log: list[str] | None = None,
) -> list[dict]:
    log = log if log is not None else []
    rng = random.Random(seed)
    cells: dict[tuple[str, str], list[dict]] = {}
    for p in sorted(pool, key=lambda p: case_key(p["case"])):
        cells.setdefault((p["stratum"], p["kind"]), []).append(p)
    picks: dict[str, list[dict]] = {s: [] for s in STRATA_ORDER}
    for s in STRATA_ORDER:
        for kind, k in zip(("solved", "unsolved"), allocation[s], strict=True):
            cell = cells.get((s, kind), [])
            if len(cell) < k:
                log.append(f"shortfall: stratum {s} kind {kind} missing {k - len(cell)}")
                picks[s].extend(cell)
            else:
                picks[s].extend(rng.sample(cell, k))

    def n_nr() -> int:
        return sum(1 for s in STRATA_ORDER for p in picks[s] if p["verdict"] == "NO_RESULT")

    for s in ("ge31", "26-30", "21-25", "le20"):
        while n_nr() > nr_cap:
            chosen = {p["case"] for p in picks[s]}
            nr_picks = [p for p in picks[s] if p["verdict"] == "NO_RESULT"]
            repl = [
                p
                for p in cells.get((s, "unsolved"), [])
                if p["verdict"] != "NO_RESULT" and p["case"] not in chosen
            ]
            if not nr_picks:
                break
            if not repl:
                log.append(f"shortfall: no replacement for NO_RESULT in stratum {s}")
                break
            out = nr_picks[-1]
            new = rng.choice(repl)
            picks[s][picks[s].index(out)] = new
            log.append(f"replacement: NO_RESULT pick in stratum {s} replaced from same stratum")
    sample = [p for s in STRATA_ORDER for p in picks[s]]
    return sorted(sample, key=lambda p: (STRATA_ORDER.index(p["stratum"]), case_key(p["case"])))


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_outputs(
    out_dir: Path, sample: list[dict], spike: list[dict], log_lines: list[str], seeds: dict
) -> None:
    out_dir = Path(out_dir)
    git_state = git_worktree_state(out_dir)
    if git_state == INSIDE:
        raise DrawError(f"output folder {out_dir} lies inside a git work tree")
    if git_state != OUTSIDE:
        raise DrawError(
            f"git could not tell whether output folder {out_dir} lies inside a git work tree "
            "(a git error is no evidence of being outside); refusing"
        )
    names = ["sample.tsv", "spike.tsv", "cases.txt", "spike-cases.txt", "seed.txt", "draw.log"]
    if any((out_dir / n).exists() for n in names):
        raise DrawError(f"output folder {out_dir} already holds output files; use a new folder")
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "sample.tsv", "w") as fh:
        fh.write(
            "case\tformula\theavy_atoms\tstratum\told_verdict_kind\told_verdict\told_rank\told_arm\n"
        )
        for p in sample:
            fh.write(
                f"{p['case']}\t{p['mf']}\t{p['heavy_atoms']}\t{p['stratum']}\t{p['kind']}\t"
                f"{p['verdict']}\t{p['rank']}\t{p['arm']}\n"
            )
    with open(out_dir / "spike.tsv", "w") as fh:
        fh.write("case\tformula\theavy_atoms\n")
        for p in spike:
            fh.write(f"{p['case']}\t{p['mf']}\t{p['heavy_atoms']}\n")
    (out_dir / "cases.txt").write_text("".join(p["case"] + "\n" for p in sample))
    (out_dir / "spike-cases.txt").write_text("".join(p["case"] + "\n" for p in spike))
    (out_dir / "seed.txt").write_text(
        f"sample_seed={seeds['sample']}\nspike_seed={seeds['spike']}\n"
    )
    (out_dir / "draw.log").write_text("\n".join(log_lines) + "\n")


def check(d: Path) -> str:
    d = Path(d)
    sample = read_columns(d / "sample.tsv", ["case", "stratum", "old_verdict_kind", "old_verdict"])
    spike = read_columns(d / "spike.tsv", ["case"])
    sc = {r["case"] for r in sample}
    pc = {r["case"] for r in spike}
    cnt = Counter((r["stratum"], r["old_verdict_kind"]) for r in sample)
    lines = [f"sample rows: {len(sample)}"]
    for s in STRATA_ORDER:
        lines.append(f"  {s}: solved {cnt[(s, 'solved')]} unsolved {cnt[(s, 'unsolved')]}")
    lines.append(f"spike rows: {len(spike)}")
    lines.append(f"overlap sample/spike: {len(sc & pc)}")
    excluded: set[str] = set()
    log = d / "draw.log"
    if log.exists():
        for ln in log.read_text().splitlines():
            m = re.match(r"exclude\t(\S+)\t", ln)
            if m:
                excluded.add(m.group(1))
    lines.append(f"excluded in sample: {len(excluded & (sc | pc))}")
    lines.append(f"excluded names listed in log: {len(excluded)}")
    lines.append(f"NO_RESULT rows: {sum(1 for r in sample if r['old_verdict'] == 'NO_RESULT')}")
    return "\n".join(lines)


def run(args: argparse.Namespace) -> None:
    log: list[str] = [
        f"time_utc\t{datetime.now(timezone.utc).isoformat()}",
        f"python\t{sys.version.split()[0]}",
    ]
    inputs = [Path(args.index), Path(args.exclude_logcheck)]
    scorecards = []
    for spec in args.scorecard:
        arm, _, p = spec.partition("=")
        if not p:
            raise DrawError(f"--scorecard needs ARM=PATH, got {spec!r}")
        scorecards.append((arm, Path(p).expanduser()))
        inputs.append(Path(p).expanduser())
    for p in inputs:
        log.append(f"sha256\t{sha256(p)}\t{p.name}")
    seeds = {"sample": args.sample_seed, "spike": args.spike_seed}
    log.append(f"sample_seed\t{seeds['sample']}")
    log.append(f"spike_seed\t{seeds['spike']}")

    excl = read_logcheck(Path(args.exclude_logcheck))
    for n in args.exclude:
        excl.setdefault(n, "explicit")
    for n in sorted(excl, key=case_key):
        log.append(f"exclude\t{n}\t{excl[n]}")

    old, taken = old_results(scorecards)
    log.append("arm precedence\t" + ",".join(a for a, _ in scorecards))
    for arm, _ in scorecards:
        log.append(f"rows taken from arm {arm}\t{taken[arm]}")

    index = read_columns(Path(args.index), ["case", "mf", "experiments"])
    pool: list[dict] = []
    no_verdict = 0
    not_eligible = 0
    excluded_n = 0
    for r in index:
        c = r["case"]
        if c in excl:
            excluded_n += 1
            continue
        if c not in old:
            no_verdict += 1
            continue
        if not eligible(r["experiments"]):
            not_eligible += 1
            continue
        ha = heavy_atoms(r["mf"])
        o = old[c]
        pool.append(
            {
                "case": c,
                "mf": r["mf"],
                "experiments": r["experiments"],
                "heavy_atoms": ha,
                "stratum": stratum(ha),
                "verdict": o["verdict"],
                "kind": verdict_kind(o["verdict"]),
                "rank": o["rank"],
                "arm": o["arm"],
            }
        )
    log.append(f"excluded datasets in index: {excluded_n}")
    log.append(f"datasets without old verdict (excluded): {no_verdict}")
    log.append(f"eligibility failures: {not_eligible}")
    log.append(f"pool size: {len(pool)}")

    spike = draw_spike(pool, args.spike_seed)
    if len(spike) < SPIKE_K:
        log.append(f"shortfall: spike has {len(spike)} of {SPIKE_K}")
    spike_names = {p["case"] for p in spike}
    rest = [p for p in pool if p["case"] not in spike_names]
    nr_cap = math.floor(sum(a[1] for a in ALLOCATION.values()) / 3)
    log.append(
        "allocation\t"
        + ";".join(f"{s}={ALLOCATION[s][0]}+{ALLOCATION[s][1]}" for s in STRATA_ORDER)
    )
    log.append(f"no_result cap\t{nr_cap}")
    sample = draw_sample(rest, args.sample_seed, ALLOCATION, nr_cap, log)
    write_outputs(Path(args.out), sample, spike, log, seeds)
    print(f"wrote {len(sample)} sample rows and {len(spike)} spike rows")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--index")
    ap.add_argument("--scorecard", action="append", default=[])
    ap.add_argument("--exclude-logcheck")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--sample-seed", type=int)
    ap.add_argument("--spike-seed", type=int)
    ap.add_argument("--out")
    ap.add_argument("--check")
    args = ap.parse_args(argv)
    try:
        if args.check:
            print(check(Path(args.check)))
            return 0
        for req in ("index", "exclude_logcheck", "sample_seed", "spike_seed", "out"):
            if getattr(args, req) is None:
                ap.error(f"--{req.replace('_', '-')} is required")
        if not args.scorecard:
            ap.error("--scorecard is required")
        run(args)
    except DrawError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
