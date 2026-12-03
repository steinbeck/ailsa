"""Anonymise candidate sets for the compute host (reads answer keys; local machine only).

Input is a JSONL file with one candidate set per line (fields ``case``, ``iteration``, ``peaks``,
``candidates`` as SMILES, ``truth_index`` into ``candidates``). It carries case ids and the index
of the answer, so this script runs only on the local machine. It writes two files:

* ``--anon-out``: one line per set with ``set_id`` (12 random hex characters, new on every run),
  ``peaks`` and ``smiles`` shuffled with a seeded generator. No case id, no truth field.
* ``--key-out``: TSV ``set_id, case, truth_index`` (index after shuffling). It stays local and is
  read by ``grade_rerank.py`` in sets mode.

The set ids are random rather than derived from case and iteration: a hash of those could be
reversed by enumerating case names. Random ids do not hide everything, though. The input sets
were selected with the answer (each contains it), so the anonymised file still says "this set
holds the answer" and must never go to a host that also holds the run folders (Sheldon).

Existing outputs are never overwritten.
"""

from __future__ import annotations

import argparse
import json
import random
import secrets
import sys
from pathlib import Path


def new_set_id(taken: set[str]) -> str:
    """Random 12-hex-character id; its case and iteration are recorded only in the local key."""
    while True:
        sid = secrets.token_hex(6)
        if sid not in taken:
            return sid


def anonymise(lines: list[str], seed: int = 0) -> tuple[list[dict], list[tuple[str, str, int]]]:
    rng = random.Random(seed)
    anon: list[dict] = []
    key: list[tuple[str, str, int]] = []
    taken: set[str] = set()
    for line in lines:
        if not line.strip():
            continue
        obj = json.loads(line)
        sid = new_set_id(taken)
        taken.add(sid)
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
