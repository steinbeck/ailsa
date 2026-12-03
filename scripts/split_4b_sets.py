"""Anonymise candidate sets for the compute host (reads answer keys; local machine only).

Input is a JSONL file with one candidate set per line (fields ``case``, ``iteration``, ``peaks``,
``candidates`` as SMILES, ``truth_index`` into ``candidates``). It carries case ids and the index
of the answer, so this script runs only on the local machine. It writes two files:

* ``--anon-out``: one line per set with ``set_id`` (first 12 hex characters of the SHA-1 of case
  and iteration), ``peaks`` and ``smiles`` shuffled with a seeded generator. No case id, no
  truth field. This file may go to the compute host.
* ``--key-out``: TSV ``set_id, case, truth_index`` (index after shuffling). It stays local and is
  read by ``grade_rerank.py`` in sets mode.

Existing outputs are never overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path


def set_id(case: str, iteration: str) -> str:
    return hashlib.sha1(f"{case}{iteration}".encode()).hexdigest()[:12]


def anonymise(lines: list[str], seed: int = 0) -> tuple[list[dict], list[tuple[str, str, int]]]:
    rng = random.Random(seed)
    anon: list[dict] = []
    key: list[tuple[str, str, int]] = []
    for line in lines:
        if not line.strip():
            continue
        obj = json.loads(line)
        sid = set_id(str(obj["case"]), str(obj["iteration"]))
        order = list(range(len(obj["candidates"])))
        rng.shuffle(order)
        smiles = [obj["candidates"][i] for i in order]
        truth_index = order.index(int(obj["truth_index"]))
        anon.append({"set_id": sid, "peaks": obj["peaks"], "smiles": smiles})
        key.append((sid, str(obj["case"]), truth_index))
    return anon, key


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--anon-out", required=True)
    ap.add_argument("--key-out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    for p in (args.anon_out, args.key_out):
        if Path(p).exists():
            print(f"refusing to overwrite {p}", file=sys.stderr)
            return 1
    anon, key = anonymise(Path(args.inp).read_text().splitlines(), args.seed)
    with open(args.anon_out, "x") as fh:
        for rec in anon:
            fh.write(json.dumps(rec) + "\n")
    with open(args.key_out, "x") as fh:
        fh.write("set_id\tcase\ttruth_index\n")
        for sid, case, t in key:
            fh.write(f"{sid}\t{case}\t{t}\n")
    print(f"{len(anon)} sets -> {args.anon_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
