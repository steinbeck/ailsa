#!/usr/bin/env python3
"""Seeded draw of the private phase test set (complement of the evaluation sample).

Every input is private and passed by argument; nothing real is stored in the repository.
Columns read (by header name, all others are ignored and never held in memory):
  index:      case, mf, experiments
  scorecard:  case
Answer-bearing columns (FORBIDDEN_COLUMNS of draw_eval_sample) are never read.
The draw log of the earlier evaluation draw is read only for its ``exclude<TAB>case<TAB>reason``
lines. Exclude lists and the spike list are plain files with one dataset name per line.

The pool: datasets in the index with HSQC and HMBC, present in at least one scorecard, in no
exclude list, no explicit exclude and not in the spike list. Strata: small = heavy atoms <= 20,
large = heavy atoms >= 26. cases.txt = spike names, then the small, then the large draws;
smoke.txt = further small dataset(s). Outputs go to --out, which must lie outside any git work
tree and must not hold earlier outputs: cases.txt, smoke.txt, testset.tsv, seed.txt, draw.log.
--check DIR prints counts per stratum only (no dataset names).

Usage (invented paths):
  draw_test_set.py --index /data/index.tsv --scorecard /data/card.tsv \\
      --draw-log /data/old/draw.log --exclude-list /data/old/cases.txt \\
      --spike-list /data/old/spike-cases.txt --seed <seed> --small 1 --large 4 --smoke 1 \\
      --out /data/testset/draw
  draw_test_set.py --check /data/testset/draw
"""

from __future__ import annotations

import argparse
import hashlib
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from draw_eval_sample import (  # noqa: E402
    FORBIDDEN_COLUMNS,
    NEEDED,
    DrawError,
    case_key,
    eligible,
    heavy_atoms,
    read_columns,
)
from gitguard import INSIDE, OUTSIDE, git_worktree_state  # noqa: E402

SMALL_MAX = 20
LARGE_MIN = 26


def read_names(path: Path) -> list[str]:
    return [ln.strip() for ln in Path(path).read_text().splitlines() if ln.strip()]


def read_draw_log_excludes(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for ln in Path(path).read_text().splitlines():
        m = re.match(r"exclude\t(\S+)\t(.*)", ln)
        if m:
            out.setdefault(m.group(1), m.group(2))
    return out


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_out(out_dir: Path) -> None:
    state = git_worktree_state(out_dir)
    if state == INSIDE:
        raise DrawError(f"output folder {out_dir} lies inside a git work tree")
    if state != OUTSIDE:
        raise DrawError(f"git could not tell whether {out_dir} is inside a git work tree; refusing")
    names = ["cases.txt", "smoke.txt", "testset.tsv", "seed.txt", "draw.log"]
    if any((out_dir / n).exists() for n in names):
        raise DrawError(f"output folder {out_dir} already holds output files; use a new folder")


def run(args: argparse.Namespace) -> None:
    out_dir = Path(args.out)
    check_out(out_dir)
    log: list[str] = [
        f"time_utc\t{datetime.now(timezone.utc).isoformat()}",
        f"python\t{sys.version.split()[0]}",
    ]
    inputs = [Path(args.index), Path(args.draw_log)]
    inputs += [Path(p) for p in args.scorecard] + [Path(p) for p in args.exclude_list]
    inputs.append(Path(args.spike_list))
    for p in inputs:
        log.append(f"sha256\t{sha256(p)}\t{p.name}")
    log.append(f"seed\t{args.seed}")

    excl = read_draw_log_excludes(Path(args.draw_log))
    for p in args.exclude_list:
        for n in read_names(Path(p)):
            excl.setdefault(n, "exclude-list")
    spike = read_names(Path(args.spike_list))
    log.append(f"excluded names: {len(excl)}")
    log.append(f"spike names: {len(spike)}")

    in_cards: set[str] = set()
    for p in args.scorecard:
        in_cards |= {r["case"] for r in read_columns(Path(p), ["case"])}

    index = read_columns(Path(args.index), ["case", "mf", "experiments"])
    pool: list[dict] = []
    for r in index:
        c = r["case"]
        if c in excl or c in spike or c not in in_cards or not eligible(r["experiments"], NEEDED):
            continue
        pool.append({"case": c, "heavy_atoms": heavy_atoms(r["mf"])})
    pool.sort(key=lambda p: case_key(p["case"]))
    small = [p for p in pool if p["heavy_atoms"] <= SMALL_MAX]
    large = [p for p in pool if p["heavy_atoms"] >= LARGE_MIN]
    log.append(f"pool size: {len(pool)}")
    log.append(f"pool small: {len(small)}")
    log.append(f"pool large: {len(large)}")
    need_small = args.small + args.smoke
    if len(small) < need_small or len(large) < args.large:
        raise DrawError(
            f"too few candidates: small {len(small)} (need {need_small}), "
            f"large {len(large)} (need {args.large})"
        )
    rng = random.Random(args.seed)
    small_pick = rng.sample(small, need_small)
    large_pick = rng.sample(large, args.large)
    t_small = small_pick[: args.small]
    s_small = small_pick[args.small :]

    index_ha = {r["case"]: heavy_atoms(r["mf"]) for r in index if r["case"] in spike}
    rows: list[tuple[str, str, str, str]] = []
    k = 0
    for n in spike:
        k += 1
        rows.append((n, str(index_ha.get(n, "")), "spike", f"t{k}"))
    for p in t_small:
        k += 1
        rows.append((p["case"], str(p["heavy_atoms"]), "small", f"t{k}"))
    for p in large_pick:
        k += 1
        rows.append((p["case"], str(p["heavy_atoms"]), "large", f"t{k}"))
    smoke_rows = [
        (p["case"], str(p["heavy_atoms"]), "small", f"s{i}") for i, p in enumerate(s_small, 1)
    ]
    log.append(f"drawn: spike {len(spike)}, small {len(t_small)}, large {len(large_pick)}")
    log.append(f"smoke: {len(smoke_rows)}")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cases.txt").write_text("".join(r[0] + "\n" for r in rows))
    (out_dir / "smoke.txt").write_text("".join(r[0] + "\n" for r in smoke_rows))
    with open(out_dir / "testset.tsv", "w") as fh:
        fh.write("case\theavy_atoms\tstratum\tlabel\n")
        for r in rows + smoke_rows:
            fh.write("\t".join(r) + "\n")
    (out_dir / "seed.txt").write_text(f"seed={args.seed}\n")
    (out_dir / "draw.log").write_text("\n".join(log) + "\n")
    print(f"wrote {len(rows)} test cases and {len(smoke_rows)} smoke cases")


def check(d: Path) -> str:
    rows = read_columns(Path(d) / "testset.tsv", ["case", "stratum", "label"])
    lines = [f"rows: {len(rows)}"]
    for s in ("spike", "small", "large"):
        n = sum(1 for r in rows if r["stratum"] == s and r["label"].startswith("t"))
        lines.append(f"  {s}: {n}")
    lines.append(f"  smoke: {sum(1 for r in rows if r['label'].startswith('s'))}")
    lines.append(f"forbidden columns never read: {', '.join(FORBIDDEN_COLUMNS)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--index")
    ap.add_argument("--scorecard", action="append", default=[])
    ap.add_argument("--draw-log")
    ap.add_argument("--exclude-list", action="append", default=[])
    ap.add_argument("--spike-list")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--small", type=int, default=1)
    ap.add_argument("--large", type=int, default=4)
    ap.add_argument("--smoke", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--check")
    args = ap.parse_args(argv)
    try:
        if args.check:
            print(check(Path(args.check)))
            return 0
        for req in ("index", "draw_log", "spike_list", "seed", "out"):
            if getattr(args, req) is None:
                ap.error(f"--{req.replace('_', '-')} is required")
        if not args.scorecard or not args.exclude_list:
            ap.error("--scorecard and --exclude-list are required")
        run(args)
    except (DrawError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
