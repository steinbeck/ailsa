"""Re-rank stored LSD solution sets with a chosen 13C backend (identity-free, compute host).

This script has no truth input and opens no answer key. It may run on the compute host. It writes
candidate orderings only: InChIKeys, SMILES of the top candidates, MAE and posterior.

Subcommands
-----------
``inventory``  one entry per run folder (iterations, LSD inputs with solutions, solution counts).
``rank``       two input modes:

* runs mode (``--runs-root``): for every run folder and every iteration, all LSD inputs of the
  iteration are ranked together (families are one union, as the skill does) with
  ``rank_assigned``. Output ``<out>/<label>.jsonl.gz``, one line per (run, iteration).
* sets mode (``--sets-jsonl``): anonymised candidate sets ``{set_id, peaks, smiles}``; the
  posterior is aligned to the input order. Output ``<out>/<label>.sets.jsonl.gz``.

Caps (fixed, recorded in every line): an iteration with more than ``--max-solutions`` raw
solutions (default 200000) is not parsed (``over_cap`` "solutions"); one with more than
``--max-distinct`` distinct structures (default 20000) is flagged ``over_cap`` "distinct". Both
counts are reported.

With a shiftpred backend, ``--exploratory-lsd-loglik`` adds ``explo_ik1``: the order from the
LSD-fixed assignment scored by ``calibrated_loglik`` with the tier's parameters. It is
exploratory only and is never shipped.

Every private path is an argument; nothing is hard-coded. The worker pool starts only under
``__main__``, the main process is the only writer, and an interrupt terminates and joins the pool.
"""

from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import multiprocessing as mp
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent

_PRED = None
_CFG: dict = {}


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _benchmark_sets():
    if "benchmark_sets" in sys.modules:
        return sys.modules["benchmark_sets"]
    return _load_by_path("benchmark_sets", HERE / "benchmark_sets.py")


def _grade_blind():
    if "grade_blind" in sys.modules:
        return sys.modules["grade_blind"]
    return _load_by_path("grade_blind", HERE.parent / "tests" / "case-benchmark" / "grade_blind.py")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# predictor and solvent map
# ---------------------------------------------------------------------------


def _build_predictor(backend: str, db: str | None, solvent: str | None = None):
    from ailsa.prediction.resolver import resolve_c13_predictor

    if backend == "hose":
        return resolve_c13_predictor(db=db, backend="hose")
    return resolve_c13_predictor(backend=backend, solvent=solvent)


def read_solvent_map(path: str | None) -> dict[str, str]:
    """Case -> shiftpred solvent name from a TSV (header optional; column ``solvent``, else 2nd).

    Spellings are normalised to shiftpred's names (``MeOD`` -> ``CD3OD``); a solvent shiftpred
    does not know (THF, dioxane, ...) is left out, i.e. predicted as unknown, and listed on
    stderr, so the accurate tier never receives a spelling it would silently ignore.
    """
    from ailsa.prediction.shiftpred_backend import normalise_solvent

    if not path:
        return {}
    lines = Path(path).read_text().splitlines()
    out: dict[str, str] = {}
    unknown: dict[str, int] = {}
    idx = 1
    for n, ln in enumerate(lines):
        cells = [c.strip() for c in ln.split("\t")]
        if n == 0 and cells and cells[0].lower() in ("case", "case_folder"):
            low = [c.lower() for c in cells]
            idx = low.index("solvent") if "solvent" in low else 1
            continue
        if len(cells) > idx and cells[0] and cells[idx]:
            name = normalise_solvent(cells[idx], strict=False)
            if name is None:
                unknown[cells[idx]] = unknown.get(cells[idx], 0) + 1
                continue
            out[cells[0]] = name
    if unknown:
        listed = ", ".join(f"{k} ({v})" for k, v in sorted(unknown.items()))
        print(f"solvent map: predicted as unknown solvent: {listed}", file=sys.stderr)
    return out


def _init_worker(backend: str, db: str | None, cfg: dict) -> None:
    global _PRED, _CFG
    _CFG = cfg
    _PRED = _build_predictor(backend, db, None)


def _set_solvent(predictor, solvent: str | None) -> None:
    from ailsa.prediction.shiftpred_backend import normalise_solvent

    if getattr(predictor, "tier", None) == "accurate":
        predictor.solvent = normalise_solvent(solvent)


# ---------------------------------------------------------------------------
# runs mode
# ---------------------------------------------------------------------------


def _exploratory_order(ranking, predictor) -> list[str]:
    """First InChIKey blocks in the order of the LSD-fixed calibrated log-likelihood."""
    from rdkit import Chem
    from shiftpred.chem import carbon_class
    from shiftpred.scoring import calibrated_loglik

    from ailsa.ranking.posterior import load_params

    params = load_params(predictor)
    scored: list[tuple[float, str]] = []
    for cand in ranking.candidates:
        det = ranking.details.get(cand.inchikey, {})
        amap = det.get("atom_map") or []
        mol = Chem.MolFromSmiles(cand.smiles)
        pairs = []
        if amap and mol is not None:
            by_lsd = {a.lsd_atom: a for a in cand.atoms}
            for entry in amap:
                if entry["element"] != "C":
                    continue
                atom = by_lsd.get(entry["lsd_atom"])
                if atom is None or atom.sigma is None:
                    continue
                cls = params["class_sigma"].get(
                    carbon_class(mol.GetAtomWithIdx(entry["depiction_index"])),
                    params["class_sigma"]["_all"],
                )
                pairs.append((atom.observed, atom.predicted, atom.sigma, float(cls)))
        ll = (
            calibrated_loglik(
                pairs,
                params["kappa"],
                params["nu"],
                params.get("eps", 0.0),
                params.get("norm", "sum"),
                params.get("mode", "guarded"),
                params.get("offset", False),
            )
            if pairs
            else -1e9
        )
        scored.append((ll, cand.inchikey))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [k.split("-")[0] for _, k in scored]


def rank_unit(unit: dict) -> dict:
    """Rank one (run, iteration); runs in a worker (or in-process with one worker)."""
    from ailsa.ranking.assigned import rank_assigned

    t0 = time.time()
    rec = {
        "run": unit["run"],
        "iteration": unit["iteration"],
        "formula": unit["formula"],
        "label": _CFG["label"],
        "n_solutions": unit["n_raw"],
        "n_distinct": None,
        "over_cap": None,
        "order_by": None,
        "error": None,
        "top": [],
        "all_ik1": [],
        "all_mae": [],
        "all_posterior": [],
    }
    if unit["n_raw"] > _CFG["max_solutions"]:
        rec["over_cap"] = "solutions"
        rec["wall_s"] = round(time.time() - t0, 2)
        return rec
    try:
        _set_solvent(_PRED, unit.get("solvent"))
        files = [Path(unit["run_dir"]) / f for f in unit["lsd_files"]]
        ranking = rank_assigned(files, _PRED)
    except Exception as exc:  # recorded, never fatal for the batch
        rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
        rec["wall_s"] = round(time.time() - t0, 2)
        return rec
    gb = _grade_blind()
    cands = ranking.candidates
    rec["n_distinct"] = ranking.distinct
    rec["order_by"] = ranking.order_by
    rec["skipped"] = ranking.skipped
    if ranking.distinct > _CFG["max_distinct"]:
        rec["over_cap"] = "distinct"
    rec["all_ik1"] = [c.inchikey.split("-")[0] for c in cands]
    rec["all_mae"] = [c.mae for c in cands]
    rec["all_posterior"] = [c.posterior for c in cands]
    for c in cands[: _CFG["top"]]:
        rec["top"].append(
            [
                c.smiles,
                c.inchikey,
                gb.formula_from_smiles(c.smiles),
                gb.tautomer_key(c.smiles),
                c.mae,
                c.posterior,
            ]
        )
    if _CFG["exploratory"] and ranking.order_by == "posterior":
        rec["explo_ik1"] = _exploratory_order(ranking, _PRED)
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def collect_units(runs_roots, wanted, solvents) -> list[dict]:
    bs = _benchmark_sets()
    units = []
    for run_dir in bs.unique_runs([Path(r) for r in runs_roots]):
        if wanted and run_dir.name not in wanted:
            continue
        inv = bs.inventory(run_dir)
        for it in inv["iterations"]:
            if not it["lsd_files"]:
                continue
            units.append(
                {
                    "run": run_dir.name,
                    "run_dir": str(run_dir),
                    "iteration": it["name"],
                    "lsd_files": it["lsd_files"],
                    "n_raw": sum(it["solutions"].values()),
                    "formula": inv["formula"],
                    "solvent": solvents.get(run_dir.name),
                }
            )
    return units


# ---------------------------------------------------------------------------
# sets mode
# ---------------------------------------------------------------------------


def rank_set(unit: dict) -> dict:
    """Score one anonymised candidate set; the posterior is aligned to the input order."""
    from rdkit import Chem

    from ailsa.ranking import posterior as post_mod

    t0 = time.time()
    peaks = [(float(s), (None if h is None else int(h))) for s, h in unit["peaks"]]
    obs = [s for s, _ in peaks]
    shiftpred = post_mod.is_shiftpred(_PRED)
    params = post_mod.load_params(_PRED) if shiftpred else {}
    terms = []
    maes: list[float] = []
    for smi in unit["smiles"]:
        mol = Chem.MolFromSmiles(smi)
        try:
            if mol is None:
                res = None
            elif shiftpred:
                res = _PRED.predict_from_mol(mol, smiles=smi)
            else:
                res = _PRED.predict_from_smiles(smi)
        except Exception:
            res = None
        if res is None or not res.predictions:
            terms.append(None)
            maes.append(1e9)
            continue
        preds = res.predictions
        maes.append(
            sum(min(abs(o - p.shift) for o in obs) for p in preds) / len(preds)
        )
        if shiftpred:
            by_idx = {p.atom_index: {"shift": p.shift, "sigma": p.sigma} for p in preds}
            terms.append(post_mod.carbon_terms(mol, by_idx, params))
    rec = {"set_id": unit["set_id"], "n": len(unit["smiles"]), "label": _CFG["label"]}
    if shiftpred:
        post, loge = post_mod.score(peaks, terms, params)
        keys = [f"{i:08d}" for i in range(len(post))]
        order = post_mod.order_indices(loge, maes, keys)
        rec.update(order_by="posterior", posterior=post, log_evidence=loge)
    else:
        order = sorted(range(len(maes)), key=lambda i: (maes[i], i))
        rec.update(order_by="mae", posterior=None)
    rec["mae"] = [round(m, 3) for m in maes]
    rec["order"] = order
    rec["wall_s"] = round(time.time() - t0, 2)
    return rec


def read_sets(path: str) -> list[dict]:
    out = []
    for ln in Path(path).read_text().splitlines():
        if ln.strip():
            obj = json.loads(ln)
            out.append(
                {"set_id": obj["set_id"], "peaks": obj["peaks"], "smiles": obj["smiles"]}
            )
    return out


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


def cmd_inventory(args: argparse.Namespace) -> int:
    bs = _benchmark_sets()
    out = Path(args.out)
    if out.exists():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 1
    try:
        runs = bs.unique_runs([Path(x) for x in args.runs_root])
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    invs = [bs.inventory(r) for r in runs]
    out.write_text(json.dumps(invs, indent=1))
    print(f"{len(invs)} runs -> {out}")
    return 0


def _run_pool(func, units, args, cfg, status_fh, writer) -> None:
    total = len(units)
    done = 0

    def tick() -> None:
        nonlocal done
        done += 1
        status_fh.write(f"{done}/{total}\n")
        status_fh.flush()

    if args.workers <= 1:
        _init_worker(args.backend, args.db, cfg)
        for unit in units:
            writer(func(unit))
            tick()
        return
    method = "fork" if "fork" in mp.get_all_start_methods() else None
    ctx = mp.get_context(method)
    with ctx.Pool(
        args.workers, initializer=_init_worker, initargs=(args.backend, args.db, cfg)
    ) as pool:
        try:
            for rec in pool.imap(func, units, chunksize=1):
                writer(rec)
                tick()
        except BaseException:
            pool.terminate()
            pool.join()
            raise


def cmd_rank(args: argparse.Namespace) -> int:
    if bool(args.runs_root) == bool(args.sets_jsonl):
        print("give either --runs-root or --sets-jsonl", file=sys.stderr)
        return 2
    if args.backend == "hose" and not args.db:
        print("--backend hose needs --db", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sets_mode = bool(args.sets_jsonl)
    result_path = out / (f"{args.label}.sets.jsonl.gz" if sets_mode else f"{args.label}.jsonl.gz")
    if result_path.exists():
        print(f"refusing to overwrite {result_path}", file=sys.stderr)
        return 1
    cfg = {
        "label": args.label,
        "max_solutions": args.max_solutions,
        "max_distinct": args.max_distinct,
        "top": args.top,
        "exploratory": args.exploratory_lsd_loglik,
    }
    if sets_mode:
        units = read_sets(args.sets_jsonl)
        func = rank_set
    else:
        wanted = {c.strip() for c in args.runs.split(",") if c.strip()} if args.runs else None
        try:
            units = collect_units(args.runs_root, wanted, read_solvent_map(args.solvent_map))
        except ValueError as exc:  # duplicate run folder names
            print(str(exc), file=sys.stderr)
            return 2
        func = rank_unit
    status_path = out / (f"{args.label}.sets.status" if sets_mode else f"{args.label}.status")
    with open(status_path, "x") as status_fh:
        status_fh.write(f"start {_utc_now()} units={len(units)}\n")
        try:
            with gzip.open(result_path, "xt") as fh:
                _run_pool(
                    func,
                    units,
                    args,
                    cfg,
                    status_fh,
                    lambda rec: fh.write(json.dumps(rec) + "\n"),
                )
        except KeyboardInterrupt:
            status_fh.write("exit=1 interrupted\n")
            return 1
        except Exception as exc:
            status_fh.write(f"exit=1 {type(exc).__name__}: {exc}\n")
            raise
        status_fh.write("exit=0\n")
    print(f"{len(units)} units -> {result_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("inventory", help="list run folders, iterations and solution counts")
    i.add_argument("--runs-root", action="append", required=True, help="repeatable")
    i.add_argument("--out", required=True)
    i.set_defaults(func=cmd_inventory)

    r = sub.add_parser("rank", help="re-rank stored solution sets (candidates only)")
    r.add_argument("--runs-root", action="append", help="repeatable (runs mode)")
    r.add_argument("--sets-jsonl", help="anonymised candidate sets (sets mode)")
    r.add_argument("--runs", default="", help="comma-separated run folder names")
    r.add_argument(
        "--backend",
        required=True,
        choices=("shiftpred-fast", "shiftpred-accurate", "hose"),
    )
    r.add_argument("--db", help="HOSE database (backend hose)")
    r.add_argument("--solvent-map", help="TSV: case, solvent (accurate tier)")
    r.add_argument("--label", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--max-solutions", type=int, default=200000)
    r.add_argument("--max-distinct", type=int, default=20000)
    r.add_argument("--top", type=int, default=50)
    r.add_argument("--exploratory-lsd-loglik", action="store_true")
    r.set_defaults(func=cmd_rank)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
