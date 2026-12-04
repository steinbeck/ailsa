"""Grade re-ranked LSD solution sets against the answer keys (local only).

This script reads the truth table and runs only on the local machine. The truth table never goes
to the compute host, and outputs that carry case ids (``rerank-percase.tsv``, the MAE distribution,
the sets key) stay in the private folder; tracked reports get aggregates only.

Input is the output of ``rerank_benchmark.py rank`` (one ``<label>.jsonl.gz`` per backend). Grading
follows the benchmark rule: formula filter, tautomer match, corrected answer keys through
``grade_blind.load_truth``; rank counts the first 25 reported structures with the answer's
formula, as ``grade_blind.answer_rank`` does.

Two set definitions per run:

* ``last``    the last iteration that has a solution set;
* ``oracle``  the latest iteration whose set contains the answer's constitution (first InChIKey
  block); if none does, the last iteration (a tautomer match can still count).

Per label and definition: rank 1 and top 10 with Wilson 95 % intervals, and against ``--baseline``
an exact McNemar test and a paired bootstrap interval (seed 0). Runs whose chosen set is over the
cap or failed, and runs without any set, are counted separately and are not misses. Every number is
given for all graded runs and for the blind subset (the cases listed as not blind in
``--stats-module`` are dropped; retired cases are dropped from both). The stats module is read as
source text, never executed, and its values are not printed.

The MAE distribution (``mae-distribution.tsv``, ``mae-summary.json``) records, per label and
iteration, the MAE of the answer, of the best wrong candidate and of rank 1 for later threshold
work. Sets mode (``--sets-results`` and ``--sets-key``) grades anonymised candidate sets with
shiftpred's discrimination metrics.
"""

from __future__ import annotations

import argparse
import ast
import csv
import gzip
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOOT_N = 2000
LIMIT = 25


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _gb():
    if "grade_blind" in sys.modules:
        return sys.modules["grade_blind"]
    return _load_by_path("grade_blind", HERE.parent / "tests" / "case-benchmark" / "grade_blind.py")


def _derep():
    if "derep_benchmark" in sys.modules:
        return sys.modules["derep_benchmark"]
    return _load_by_path("derep_benchmark", HERE / "derep_benchmark.py")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def read_stats_sets(path: str | None) -> tuple[set[str], set[str]]:
    """RETIRED and NOTBLIND from the stats module's source (never executed)."""
    found: dict[str, set[str]] = {"RETIRED": set(), "NOTBLIND": set()}
    if not path:
        return found["RETIRED"], found["NOTBLIND"]
    tree = ast.parse(Path(path).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in found:
                try:
                    found[target.id] = {str(x) for x in ast.literal_eval(node.value)}
                except (ValueError, SyntaxError):
                    pass
    return found["RETIRED"], found["NOTBLIND"]


def answer_rank_keys(top_entries, true_ik1, formula, true_taut, limit=LIMIT):
    """Same rule as ``grade_blind.answer_rank`` on stored top entries.

    Entries are ``[smiles, inchikey, formula, taut_ik1, mae, posterior]``. Returns
    ``(rank or None, first block of the first counted structure)``.
    """
    want = (formula or "").replace(" ", "")
    rank, first = 0, ""
    for entry in top_entries[:limit]:
        ik = entry[1]
        if not ik:
            continue
        if want and entry[2] != want:
            continue
        rank += 1
        if not first:
            first = ik.split("-")[0]
        if true_ik1 and ik.split("-")[0] == true_ik1:
            return rank, first
        if true_taut and entry[3] == true_taut:
            return rank, first
    return None, first


def wilson(k: int, n: int):
    return _derep()._wilson(k, n)


def mcnemar(base: dict[str, bool], other: dict[str, bool]) -> dict:
    res = _derep()._mcnemar(base, other)
    return {
        "pairs": res["pairs"],
        "baseline_only": res["old_only"],
        "label_only": res["new_only"],
        "p_exact": res["p_exact"],
    }


def bootstrap_diff(base: dict[str, bool], other: dict[str, bool]) -> list[float] | None:
    """95 % interval of (rate of label - rate of baseline) over paired runs, seed 0."""
    import numpy as np

    common = sorted(set(base) & set(other))
    if not common:
        return None
    diff = np.array([int(other[r]) - int(base[r]) for r in common], float)
    rng = np.random.default_rng(0)
    means = [rng.choice(diff, size=len(diff), replace=True).mean() for _ in range(BOOT_N)]
    lo, hi = np.percentile(means, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def quantiles(values: list[float]) -> dict | None:
    if not values:
        return None
    import numpy as np

    arr = np.array(values, float)
    return {
        f"q{q}": round(float(np.percentile(arr, q)), 3) for q in (10, 25, 50, 75, 90)
    } | {"n": len(values)}


def _read_solvents(path: str) -> dict[str, str]:
    """Case -> solvent from a TSV (header optional; column named ``solvent``, else the second)."""
    out: dict[str, str] = {}
    idx = 1
    for n, ln in enumerate(Path(path).read_text().splitlines()):
        cells = [c.strip() for c in ln.split("\t")]
        if n == 0 and cells and cells[0].lower() in ("case", "case_folder"):
            low = [c.lower() for c in cells]
            idx = low.index("solvent") if "solvent" in low else 1
            continue
        if len(cells) > idx and cells[0] and cells[idx]:
            out[cells[0]] = cells[idx]
    return out


def _iter_key(rec: dict) -> tuple[int, str]:
    name = str(rec["iteration"])
    digits = "".join(ch for ch in name if ch.isdigit())
    return (int(digits) if digits else -1, name)


def read_results(results: Path, label: str) -> dict[str, list[dict]]:
    """run -> records sorted by iteration."""
    path = results / f"{label}.jsonl.gz"
    by_run: dict[str, list[dict]] = {}
    with gzip.open(path, "rt") as fh:
        for line in fh:
            if line.strip():
                rec = json.loads(line)
                by_run.setdefault(rec["run"], []).append(rec)
    for recs in by_run.values():
        recs.sort(key=_iter_key)
    return by_run


def choose(recs: list[dict], definition: str, true_ik1: str) -> dict | None:
    if not recs:
        return None
    last = recs[-1]
    if definition == "last":
        return last
    for rec in reversed(recs):
        if true_ik1 in rec.get("all_ik1", []):
            return rec
    return last


def truth_info(truth: dict, case: str) -> dict | None:
    gb = _gb()
    t = truth.get(case)
    if not t:
        return None
    ik1 = gb.ik_first(t.get("inchikey"))
    if not ik1 and t.get("smiles"):
        ik1 = gb.ik_first(gb.inchikey_from_smiles(t["smiles"]))
    if not ik1:
        return None
    return {
        "ik1": ik1,
        "mf": t.get("mf") or "",
        "taut": (gb.tautomer_key(t["smiles"]) or "") if t.get("smiles") else "",
    }


# ---------------------------------------------------------------------------
# grading runs
# ---------------------------------------------------------------------------


def grade_label(by_run, info, universe, definition):
    """case -> row for every case in ``universe`` (graded, over-cap, or without set)."""
    rows = {}
    for case in universe:
        recs = by_run.get(case, [])
        rec = choose(recs, definition, info[case]["ik1"])
        if rec is None:
            rows[case] = {"status": "no_set"}
            continue
        if rec.get("over_cap") or rec.get("error") or not rec.get("top"):
            rows[case] = {
                "status": "over_cap" if rec.get("over_cap") else "failed",
                "iteration": rec["iteration"],
            }
            continue
        t = info[case]
        formula = t["mf"] or rec.get("formula", "")
        rank, _ = answer_rank_keys(rec["top"], t["ik1"], formula, t["taut"])
        rows[case] = {
            "status": "graded",
            "iteration": rec["iteration"],
            "rank": rank,
            "rank1": rank == 1,
            "top10": rank is not None and rank <= 10,
        }
    return rows


def block(rows: dict) -> dict:
    graded = {c: r for c, r in rows.items() if r["status"] == "graded"}
    n = len(graded)
    k1 = sum(r["rank1"] for r in graded.values())
    k10 = sum(r["top10"] for r in graded.values())
    return {
        "n_graded": n,
        "n_over_cap": sum(1 for r in rows.values() if r["status"] == "over_cap"),
        "n_failed": sum(1 for r in rows.values() if r["status"] == "failed"),
        "n_without_set": sum(1 for r in rows.values() if r["status"] == "no_set"),
        "rank1": k1,
        "rank1_ci95": wilson(k1, n),
        "top10": k10,
        "top10_ci95": wilson(k10, n),
    }


def flags(rows: dict, key: str) -> dict[str, bool]:
    return {c: bool(r[key]) for c, r in rows.items() if r["status"] == "graded"}


# ---------------------------------------------------------------------------
# MAE distribution
# ---------------------------------------------------------------------------


def mae_row(rec: dict, t: dict) -> dict | None:
    maes = rec.get("all_mae") or []
    if not maes:
        return None
    iks = rec.get("all_ik1", [])
    pos = iks.index(t["ik1"]) if t["ik1"] in iks else None
    if pos is None and t["taut"]:
        for i, entry in enumerate(rec.get("top", [])):
            if entry[3] == t["taut"]:
                pos = i
                break
    wrong = [m for i, m in enumerate(maes) if i != pos]
    return {
        "n_candidates": len(maes),
        "mae_truth": maes[pos] if pos is not None else None,
        "mae_best_wrong": min(wrong) if wrong else None,
        "mae_rank1": maes[0],
        "truth_rank": pos + 1 if pos is not None else None,
    }


def mae_summary(by_run, info, universe) -> dict:
    t_vals, w_vals, r_vals = [], [], []
    truth_in = under2 = 0
    flagged = flagged_with_answer = 0
    for case in universe:
        recs = by_run.get(case, [])
        if not recs:
            continue
        rec = recs[-1]
        if rec.get("over_cap") or rec.get("error"):
            continue
        row = mae_row(rec, info[case])
        if row is None:
            continue
        if row["mae_rank1"] is not None:
            r_vals.append(row["mae_rank1"])
        if row["mae_best_wrong"] is not None:
            w_vals.append(row["mae_best_wrong"])
        if row["mae_truth"] is not None:
            t_vals.append(row["mae_truth"])
            truth_in += 1
            under2 += row["mae_truth"] < 2.0
        best = min(rec["all_mae"])
        if best > 4.0 and rec.get("n_solutions", 0) <= 20:
            flagged += 1
            flagged_with_answer += row["truth_rank"] is not None
    return {
        "basis": "last iteration of each graded run",
        "mae_truth": quantiles(t_vals),
        "mae_best_wrong": quantiles(w_vals),
        "mae_rank1": quantiles(r_vals),
        "answers_in_set": truth_in,
        "answers_mae_below_2ppm": under2,
        "share_answers_mae_below_2ppm": round(under2 / truth_in, 4) if truth_in else None,
        "runs_best_mae_above_4ppm_and_le20_solutions": flagged,
        "of_those_answer_in_set": flagged_with_answer,
    }


# ---------------------------------------------------------------------------
# sets mode
# ---------------------------------------------------------------------------


def grade_sets(sets_results: Path, key_path: str, labels: list[str]) -> dict:
    import numpy as np

    with open(key_path, newline="") as fh:
        key = {r["set_id"]: int(r["truth_index"]) for r in csv.DictReader(fh, delimiter="\t")}
    out: dict = {"labels": {}}
    for label in labels:
        path = sets_results / f"{label}.sets.jsonl.gz"
        cases = []
        order_top1 = order_top3 = n = 0
        order_by = None
        with gzip.open(path, "rt") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                t = key.get(rec["set_id"])
                if t is None:
                    continue
                n += 1
                order_by = rec["order_by"]
                rank = rec["order"].index(t)
                order_top1 += rank == 0
                order_top3 += rank < 3
                if rec.get("posterior") is not None:
                    cases.append((np.array(rec["posterior"], float), t))
        entry: dict = {"n": n, "order_by": order_by}
        if cases:
            from shiftpred.scoring import discrimination_metrics

            m = discrimination_metrics(cases)
            entry.update(
                top1=m["top1"], top3=m["top3"], logloss=m["logloss"], ece=m["ece"],
                mean_top1_confidence=m["mean_top1_confidence"],
            )
        else:
            entry.update(
                top1=order_top1 / n if n else None, top3=order_top3 / n if n else None,
                logloss=None,
            )
        out["labels"][label] = entry
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def cmd_grade(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    labels = [x.strip() for x in args.labels.split(",") if x.strip()]
    summary: dict = {}
    if args.results:
        gb = _gb()
        truth = gb.load_truth(args.truth)
        retired, notblind = read_stats_sets(args.stats_module)
        solvents = {}
        if args.solvent_map:
            solvents = _read_solvents(args.solvent_map)
        results = Path(args.results)
        data = {lb: read_results(results, lb) for lb in labels}
        # The universe is every case of the truth table (and every run with results), minus
        # the retired ones: a run without any solution set has no result line and must still
        # be counted as "without set".
        cases = sorted((set(truth) | {c for d in data.values() for c in d}) - retired)
        info = {}
        for c in cases:
            ti = truth_info(truth, c)
            if ti:
                info[c] = ti
        no_truth = len([c for c in cases if c not in info])
        universe_all = sorted(info)
        subsets = {
            "all": universe_all,
            "blind": [c for c in universe_all if c not in notblind],
        }
        summary = {
            "labels": {}, "baseline": args.baseline, "runs_without_truth": no_truth,
            "retired_excluded": len(retired), "bootstrap": {"n": BOOT_N, "seed": 0},
        }
        percase = []
        graded_rows: dict = {}
        for lb in labels:
            summary["labels"][lb] = {}
            for definition in ("last", "oracle"):
                rows_all = grade_label(data[lb], info, universe_all, definition)
                graded_rows[(lb, definition)] = rows_all
                for case, row in rows_all.items():
                    percase.append((lb, definition, case, row))
                entry = {}
                for sub, uni in subsets.items():
                    rows = {c: rows_all[c] for c in uni}
                    entry[sub] = block(rows)
                if solvents:
                    groups: dict = {}
                    for c, r in rows_all.items():
                        if r["status"] != "graded":
                            continue
                        g = groups.setdefault(solvents.get(c) or "unknown", {"n": 0, "rank1": 0})
                        g["n"] += 1
                        g["rank1"] += r["rank1"]
                    entry["by_solvent"] = groups
                summary["labels"][lb][definition] = entry
        if args.baseline:
            for lb in labels:
                if lb == args.baseline:
                    continue
                cmp_: dict = {}
                for definition in ("last", "oracle"):
                    cmp_[definition] = {}
                    for sub, uni in subsets.items():
                        base_rows = {c: graded_rows[(args.baseline, definition)][c] for c in uni}
                        rows = {c: graded_rows[(lb, definition)][c] for c in uni}
                        cmp_[definition][sub] = {}
                        for metric in ("rank1", "top10"):
                            b, o = flags(base_rows, metric), flags(rows, metric)
                            cmp_[definition][sub][metric] = {
                                **mcnemar(b, o), "diff_ci95": bootstrap_diff(b, o)
                            }
                summary["labels"][lb]["vs_baseline"] = cmp_
        with open(out / "rerank-percase.tsv", "w") as fh:
            fh.write("label\tdefinition\tcase\tstatus\titeration\trank\trank1\ttop10\n")
            for lb, definition, case, row in percase:
                vals = [
                    lb, definition, case, row["status"], row.get("iteration", ""),
                    row.get("rank", ""), row.get("rank1", ""), row.get("top10", ""),
                ]
                fh.write("\t".join("" if v is None else str(v) for v in vals) + "\n")
        with open(out / "mae-distribution.tsv", "w") as fh:
            fh.write(
                "case\titeration\tlabel\tn_candidates\tmae_truth\tmae_best_wrong\t"
                "mae_rank1\ttruth_rank\n"
            )
            mae_sum = {}
            for lb in labels:
                for case in universe_all:
                    for rec in data[lb].get(case, []):
                        if rec.get("over_cap") or rec.get("error"):
                            continue
                        row = mae_row(rec, info[case])
                        if row is None:
                            continue
                        vals = [case, rec["iteration"], lb] + [
                            row[k] for k in (
                                "n_candidates", "mae_truth", "mae_best_wrong", "mae_rank1",
                                "truth_rank",
                            )
                        ]
                        fh.write("\t".join("" if v is None else str(v) for v in vals) + "\n")
                mae_sum[lb] = mae_summary(data[lb], info, universe_all)
        (out / "mae-summary.json").write_text(json.dumps(mae_sum, indent=2))
        (out / "rerank-summary.json").write_text(json.dumps(summary, indent=2))
    if args.sets_results:
        if not args.sets_key:
            print("--sets-results needs --sets-key", file=sys.stderr)
            return 2
        sets_summary = grade_sets(Path(args.sets_results), args.sets_key, labels)
        (out / "sets-summary.json").write_text(json.dumps(sets_summary, indent=2))
        summary["sets"] = sets_summary
    print(json.dumps({"labels": list(summary.get("labels", {})), "out": str(out)}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", help="folder with <label>.jsonl.gz from rerank_benchmark.py")
    ap.add_argument("--truth", help="truth table (local only)")
    ap.add_argument("--stats-module", help="source file defining RETIRED and NOTBLIND")
    ap.add_argument("--labels", required=True, help="L1,L2,... (all graded)")
    ap.add_argument("--baseline", help="label the others are compared with")
    ap.add_argument("--solvent-map", help="TSV: case, solvent")
    ap.add_argument("--sets-results", help="folder with <label>.sets.jsonl.gz")
    ap.add_argument("--sets-key", help="key TSV from split_4b_sets.py")
    ap.add_argument("--out", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.results and not args.truth:
        print("--results needs --truth", file=sys.stderr)
        return 2
    return cmd_grade(args)


if __name__ == "__main__":
    sys.exit(main())
