"""Measure the reference-database variants (identity-free, compute host).

Uses only public NMRShiftDB measurements and the content of the database files. It has no answer
keys and no benchmark data, so it may run on the compute host. Databases are opened read-only
(``mode=ro``). Compounds are identified by their position in the sample, never by name.

Subcommands
-----------
``detection``      detection statistics per ``hose_stats`` variant against measured carbons:
                   coverage, hybridisation top-1 accuracy and log-loss (probability floor 1e-3),
                   neighbour Brier score; paired bootstrap by compound (seed 0) between two labels.
                   The query mirrors ``StatisticalDetector`` (radius 3, window 2 ppm, count >= 5).
``environments``   how far environment means moved between the old and the new variants (radius
                   3-6, count >= 5 in both), moved above 5 and 10 ppm, rows per radius.
``hose-predict``   HOSE prediction error against the measured shifts, overall and by radius used.
                   Caveat: shiftpred's training data included the same measurements.
``stereo``         stereo families of the COCONUT part: members sharing the first InChIKey block,
                   whether old shift lists differ between members, whether the new ones are
                   identical, split by E/Z only, tetrahedral only, or both.

Every subcommand writes ``<name>-summary.json`` (aggregates) and a detail TSV (gzip).
"""

from __future__ import annotations

import argparse
import gzip
import heapq
import json
import math
import random
import re
import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

MIN_COUNT = 5
FLOOR = 1e-3
BOOT_N = 2000
NEIGHBOUR_ELEMENTS = ("carbon", "oxygen", "nitrogen", "sulfur", "halogen")
_ELEMENT_OF = {
    "C": "carbon", "O": "oxygen", "N": "nitrogen", "S": "sulfur",
    "F": "halogen", "Cl": "halogen", "Br": "halogen", "I": "halogen",
}
HYB_CLASSES = ("sp3", "sp2", "sp1")


# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------


def open_ro(path: str | Path) -> sqlite3.Connection:
    """Read-only connection (the file is never modified)."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def parse_labelled(values: list[str]) -> dict[str, str]:
    """``LABEL=PATH`` pairs, in order."""
    out: dict[str, str] = {}
    for v in values:
        if "=" not in v:
            raise SystemExit(f"expected LABEL=PATH, got {v!r}")
        label, path = v.split("=", 1)
        out[label] = path
    return out


def _open_text(path: str | Path, mode: str = "rt"):
    return gzip.open(path, mode) if str(path).endswith(".gz") else open(path, mode)


def _write_tsv(path: Path, header: list[str], rows) -> None:
    with _open_text(path, "wt") as fh:
        fh.write("\t".join(header) + "\n")
        for row in rows:
            fh.write("\t".join("" if v is None else str(v) for v in row) + "\n")


def sample_measured(sdf: str, sample: int, seed: int):
    """Sampled NMRShiftDB molecules with measured 13C shifts, as (mol, {atom_idx: shift}).

    The molecule keeps its molfile atom numbering (``removeHs=False``); the field's atom
    index is 0-based, as in the statistics generator. Order is the file order of the sample.
    """
    from rdkit import Chem, RDLogger

    RDLogger.DisableLog("rdApp.*")
    from ailsa.dereplication.nmrshiftdb import NMRShiftDBLoader

    picked: list[tuple[object, dict[int, float]]] = []
    if str(sdf).endswith(".gz"):
        # SDMolSupplier reads a gzip file as zero molecules without an error
        supplier = Chem.ForwardSDMolSupplier(gzip.open(sdf, "rb"), removeHs=False)
    else:
        supplier = Chem.SDMolSupplier(str(sdf), removeHs=False)
    for mol in supplier:
        if mol is None or not mol.HasProp("Spectrum 13C 0"):
            continue
        signals = NMRShiftDBLoader.parse_spectrum_field(mol.GetProp("Spectrum 13C 0"))
        shifts = {
            s.atom_index: s.shift
            for s in signals
            if s.atom_index is not None and 0 <= s.atom_index < mol.GetNumAtoms()
            and mol.GetAtomWithIdx(s.atom_index).GetSymbol() == "C"
        }
        if shifts:
            picked.append((mol, shifts))
    if sample and len(picked) > sample:
        rng = random.Random(seed)
        idx = sorted(rng.sample(range(len(picked)), sample))
        picked = [picked[i] for i in idx]
    if not picked:
        raise SystemExit(f"no molecule with measured 13C shifts read from {sdf}; nothing measured")
    return picked


def bootstrap_ratio(
    num: list[float], den: list[float], seed: int = 0, n_boot: int = BOOT_N
) -> list[float] | None:
    """95 % interval of sum(num)/sum(den) with compounds resampled (paired by construction)."""
    import numpy as np

    if not den or sum(den) == 0:
        return None
    a, b = np.array(num, float), np.array(den, float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(n_boot, len(a)))
    d = b[idx].sum(axis=1)
    ok = d > 0
    est = a[idx].sum(axis=1)[ok] / d[ok]
    lo, hi = np.percentile(est, [2.5, 97.5])
    return [round(float(lo), 5), round(float(hi), 5)]


# ---------------------------------------------------------------------------
# detection
# ---------------------------------------------------------------------------

_DETECT_SQL = """
SELECT COUNT(*) AS n, SUM(count) AS total, SUM(sp3_count) AS sp3, SUM(sp2_count) AS sp2,
       SUM(sp1_count) AS sp1, SUM(has_carbon_neighbor) AS carbon,
       SUM(has_oxygen_neighbor) AS oxygen, SUM(has_nitrogen_neighbor) AS nitrogen,
       SUM(has_sulfur_neighbor) AS sulfur, SUM(has_halogen_neighbor) AS halogen
FROM hose_stats WHERE radius = ? AND mean BETWEEN ? AND ? AND count >= ?
"""


def detection_at(conn: sqlite3.Connection, shift: float, radius: int, window: float, cache: dict):
    """Aggregated sp counts and neighbour counts of the environments near ``shift``."""
    key = round(shift, 3)
    if key not in cache:
        try:
            row = conn.execute(
                _DETECT_SQL, (radius, shift - window, shift + window, MIN_COUNT)
            ).fetchone()
        except sqlite3.Error:
            row = None
        cache[key] = dict(row) if row is not None and row["total"] else None
    return cache[key]


def hybridisation_of(atom) -> str:
    from ailsa.prediction.stats_generator import extract_hybridisation

    return extract_hybridisation(atom)


def neighbour_set(atom) -> set[str]:
    return {
        _ELEMENT_OF[n.GetSymbol()] for n in atom.GetNeighbors() if n.GetSymbol() in _ELEMENT_OF
    }


def cmd_detection(args: argparse.Namespace) -> int:
    dbs = parse_labelled(args.db)
    labels = list(dbs)
    conns = {lb: open_ro(p) for lb, p in dbs.items()}
    caches: dict[str, dict] = {lb: {} for lb in labels}
    picked = sample_measured(args.nmrshiftdb_sdf, args.sample, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    zero = {"n": 0, "cov": 0, "hyb_ok": 0, "ll": 0.0, "brier": 0.0, "brier_n": 0}
    per = {lb: dict(zero) for lb in labels}
    comp_rows: dict[str, list[float]] = {k: [] for k in ("ll_diff", "both", "cov_diff", "n")}
    detail = []
    pair = args.compare.split(",") if args.compare else []
    for ordinal, (mol, shifts) in enumerate(picked):
        c_ll_diff = c_both = c_cov_diff = c_n = 0.0
        for atom_idx, shift in sorted(shifts.items()):
            atom = mol.GetAtomWithIdx(atom_idx)
            truth = hybridisation_of(atom)
            neigh = neighbour_set(atom)
            row_detail = [ordinal, atom_idx, shift, truth]
            ll_of: dict[str, float | None] = {}
            cov_of: dict[str, bool] = {}
            for lb in labels:
                s = per[lb]
                s["n"] += 1
                rec = detection_at(conns[lb], shift, args.radius, args.window, caches[lb])
                hyb_total = (rec["sp3"] or 0) + (rec["sp2"] or 0) + (rec["sp1"] or 0) if rec else 0
                if not rec or hyb_total == 0:
                    cov_of[lb], ll_of[lb] = False, None
                    row_detail += ["", "", ""]
                    continue
                cov_of[lb] = True
                s["cov"] += 1
                p = {c: (rec[c] or 0) / hyb_total for c in HYB_CLASSES}
                s["hyb_ok"] += max(HYB_CLASSES, key=lambda c: (p[c], c == "sp3")) == truth
                ll = -math.log(max(p[truth], FLOOR))
                s["ll"] += ll
                ll_of[lb] = ll
                row_detail += [round(p[c], 4) for c in HYB_CLASSES]
                if sum((rec[e] or 0) for e in NEIGHBOUR_ELEMENTS) > 0:
                    brier = sum(
                        ((rec[e] or 0) / (rec["total"] or 1) - (1.0 if e in neigh else 0.0)) ** 2
                        for e in NEIGHBOUR_ELEMENTS
                    ) / len(NEIGHBOUR_ELEMENTS)
                    s["brier"] += brier
                    s["brier_n"] += 1
            if len(pair) == 2:
                a, b = pair
                c_n += 1
                c_cov_diff += int(cov_of[b]) - int(cov_of[a])
                if ll_of[a] is not None and ll_of[b] is not None:
                    c_both += 1
                    c_ll_diff += ll_of[b] - ll_of[a]
            detail.append(row_detail)
        if len(pair) == 2:
            comp_rows["ll_diff"].append(c_ll_diff)
            comp_rows["both"].append(c_both)
            comp_rows["cov_diff"].append(c_cov_diff)
            comp_rows["n"].append(c_n)
    summary: dict = {
        "radius": args.radius, "window_ppm": args.window, "min_count": MIN_COUNT,
        "probability_floor": FLOOR, "compounds": len(picked), "labels": {},
    }
    for lb in labels:
        s = per[lb]
        summary["labels"][lb] = {
            "carbons": s["n"],
            "covered": s["cov"],
            "coverage": round(s["cov"] / s["n"], 5) if s["n"] else None,
            "hybridisation_top1": round(s["hyb_ok"] / s["cov"], 5) if s["cov"] else None,
            "hybridisation_logloss": round(s["ll"] / s["cov"], 5) if s["cov"] else None,
            "neighbour_brier": round(s["brier"] / s["brier_n"], 5) if s["brier_n"] else None,
            "neighbour_carbons": s["brier_n"],
        }
    if len(pair) == 2:
        a, b = pair
        ll_den = sum(comp_rows["both"])
        cov_den = sum(comp_rows["n"])
        summary["compare"] = {
            "a": a, "b": b, "paired_by": "compound", "bootstrap": {"n": BOOT_N, "seed": 0},
            "logloss_diff_b_minus_a": (
                round(sum(comp_rows["ll_diff"]) / ll_den, 5) if ll_den else None
            ),
            "logloss_diff_ci95": bootstrap_ratio(comp_rows["ll_diff"], comp_rows["both"]),
            "coverage_diff_b_minus_a": (
                round(sum(comp_rows["cov_diff"]) / cov_den, 5) if cov_den else None
            ),
            "coverage_diff_ci95": bootstrap_ratio(comp_rows["cov_diff"], comp_rows["n"]),
        }
    (out / "detection-summary.json").write_text(json.dumps(summary, indent=2))
    header = ["compound", "atom", "shift", "true_hyb"] + [
        f"{lb}_p_{c}" for lb in labels for c in HYB_CLASSES
    ]
    _write_tsv(out / "detection-detail.tsv.gz", header, detail)
    for c in conns.values():
        c.close()
    print(json.dumps(summary["labels"], indent=1))
    return 0


# ---------------------------------------------------------------------------
# environments
# ---------------------------------------------------------------------------


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    mid = len(s) // 2
    return float(s[mid]) if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


def cmd_environments(args: argparse.Namespace) -> int:
    import numpy as np

    news = parse_labelled(args.new)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary: dict = {"min_count": MIN_COUNT, "weighted_by": "count in the old database",
                     "labels": {}}
    old = open_ro(args.old)
    rows_old = {
        r["radius"]: r["n"]
        for r in old.execute(
            "SELECT radius, COUNT(*) AS n FROM hose_stats WHERE count >= ? GROUP BY radius",
            (MIN_COUNT,),
        )
    }
    for label, path in news.items():
        new = open_ro(path)
        rows_new = {
            r["radius"]: r["n"]
            for r in new.execute(
                "SELECT radius, COUNT(*) AS n FROM hose_stats WHERE count >= ? GROUP BY radius",
                (MIN_COUNT,),
            )
        }
        new.close()
        conn = open_ro(args.old)
        conn.execute("ATTACH DATABASE ? AS n", (Path(path).resolve().as_uri() + "?mode=ro",))
        entry: dict = {"rows_count_ge_5": {"old": rows_old, "new": rows_new}, "radii": {}}
        top_all: list[tuple] = []
        for radius in range(3, 7):
            cur = conn.execute(
                "SELECT o.hose_code, o.mean AS m_old, x.mean AS m_new, o.count AS c_old, "
                "x.count AS c_new FROM main.hose_stats o JOIN n.hose_stats x "
                "ON o.hose_code = x.hose_code AND o.radius = x.radius "
                "WHERE o.radius = ? AND o.count >= ? AND x.count >= ?",
                (radius, MIN_COUNT, MIN_COUNT),
            )
            diffs: list[float] = []
            weights: list[float] = []
            counts_old: dict[str, list[float]] = {"5": [], "10": []}
            counts_new: dict[str, list[float]] = {"5": [], "10": []}
            top: list[tuple] = []
            for r in cur:
                d = abs(r["m_new"] - r["m_old"])
                diffs.append(d)
                weights.append(r["c_old"])
                for thr in (5, 10):
                    if d > thr:
                        counts_old[str(thr)].append(r["c_old"])
                        counts_new[str(thr)].append(r["c_new"])
                item = (d, r["hose_code"], radius, r["m_old"], r["m_new"], r["c_old"], r["c_new"])
                if len(top) < args.top:
                    heapq.heappush(top, item)
                elif item[0] > top[0][0]:
                    heapq.heapreplace(top, item)
            top_all += top
            n = len(diffs)
            block: dict = {"shared_environments": n}
            if n:
                arr = np.array(diffs)
                w = np.array(weights)
                block["abs_diff_quantiles"] = {
                    f"q{q}": round(float(np.percentile(arr, q)), 4) for q in (50, 90, 99)
                }
                block["abs_diff_count_weighted_mean"] = round(float((arr * w).sum() / w.sum()), 4)
                for thr in (5, 10):
                    k = int((arr > thr).sum())
                    block[f"above_{thr}_ppm"] = {
                        "n": k,
                        "share": round(k / n, 6),
                        "median_count_old": _median(counts_old[str(thr)]),
                        "median_count_new": _median(counts_new[str(thr)]),
                    }
            entry["radii"][str(radius)] = block
        top_all.sort(key=lambda t: -t[0])
        _write_tsv(
            out / f"environments-top{args.top}-{label}.tsv",
            ["abs_diff", "hose_code", "radius", "mean_old", "mean_new", "count_old", "count_new"],
            [(round(t[0], 3), *t[1:]) for t in top_all[: args.top]],
        )
        summary["labels"][label] = entry
        conn.close()
    old.close()
    (out / "environments-summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({lb: e["radii"] for lb, e in summary["labels"].items()}, indent=1))
    return 0


# ---------------------------------------------------------------------------
# hose-predict
# ---------------------------------------------------------------------------


def hose_predictor(path: str):
    """HOSE predictor on a read-only connection."""
    from ailsa.database import DatabaseManager
    from ailsa.prediction.db_lookup import DatabaseHOSELookup
    from ailsa.prediction.predictor import C13Predictor

    db = DatabaseManager(path)
    db._conn = open_ro(path)
    return C13Predictor(DatabaseHOSELookup(db)), db


def cmd_hose_predict(args: argparse.Namespace) -> int:
    from rdkit import Chem

    dbs = parse_labelled(args.db)
    picked = sample_measured(args.nmrshiftdb_sdf, args.sample, args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "compounds": len(picked),
        "caveat": (
            "shiftpred's training data included NMRShiftDB2, so the shiftpred-based variants are "
            "scored on data they may have seen; read the error as a consistency check"
        ),
        "labels": {},
    }
    detail = []
    for label, path in dbs.items():
        predictor, db = hose_predictor(path)
        errs: list[tuple[int, float]] = []
        n_carbons = 0
        for ordinal, (mol, shifts) in enumerate(picked):
            n_carbons += len(shifts)
            work = Chem.Mol(mol)
            for atom in work.GetAtoms():
                atom.SetAtomMapNum(atom.GetIdx() + 1)
            try:
                work = Chem.RemoveHs(work)
                preds = predictor.predict_from_mol(work)
            except Exception:
                continue
            for p in preds:
                orig = work.GetAtomWithIdx(p.atom_index).GetAtomMapNum() - 1
                if orig not in shifts:
                    continue
                err = p.shift - shifts[orig]
                errs.append((p.radius_used, err))
                detail.append(
                    [label, ordinal, orig, shifts[orig], round(p.shift, 3), p.radius_used,
                     p.match_count]
                )
        by_radius: dict[str, dict] = {}
        for r in sorted({e[0] for e in errs}):
            vals = [abs(e) for rr, e in errs if rr == r]
            by_radius[str(r)] = {"n": len(vals), "mae": round(sum(vals) / len(vals), 4)}
        allv = [abs(e) for _, e in errs]
        summary["labels"][label] = {
            "carbons": n_carbons,
            "predicted": len(errs),
            "mae": round(sum(allv) / len(allv), 4) if allv else None,
            "rmse": round(math.sqrt(sum(e * e for _, e in errs) / len(errs)), 4) if errs else None,
            "by_radius_used": by_radius,
        }
        db._conn.close()
    (out / "hose-predict-summary.json").write_text(json.dumps(summary, indent=2))
    _write_tsv(
        out / "hose-predict-detail.tsv.gz",
        ["label", "compound", "atom", "measured", "predicted", "radius_used", "match_count"],
        detail,
    )
    print(json.dumps(summary["labels"], indent=1))
    return 0


# ---------------------------------------------------------------------------
# stereo
# ---------------------------------------------------------------------------

_PROP = re.compile(r"^> *<([^>]+)>\s*$")


def iter_derived(path: str) -> Iterator[dict[str, str]]:
    """Single-line properties of each record of the derived SDF."""
    props: dict[str, str] = {}
    key = None
    with _open_text(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("$$$$"):
                yield props
                props, key = {}, None
                continue
            m = _PROP.match(line)
            if m:
                key = m.group(1)
                continue
            if key is not None:
                if line.strip():
                    props.setdefault(key, line.strip())
                else:
                    key = None
    if props:
        yield props


def stereo_variants(smiles: str) -> tuple[str, str, str] | None:
    """Canonical SMILES: full, without tetrahedral marks, without double-bond marks."""
    from rdkit import Chem, RDLogger

    RDLogger.DisableLog("rdApp.*")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    full = Chem.MolToSmiles(mol)
    no_tet = Chem.Mol(mol)
    for atom in no_tet.GetAtoms():
        atom.SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED)
    no_ez = Chem.Mol(mol)
    for bond in no_ez.GetBonds():
        bond.SetStereo(Chem.BondStereo.STEREONONE)
    return full, Chem.MolToSmiles(no_tet), Chem.MolToSmiles(no_ez)


def _shift_lists(conn: sqlite3.Connection) -> dict[str, tuple[float, ...]]:
    ids = {
        r["name"]: r["id"]
        for r in conn.execute("SELECT id, name FROM compounds WHERE source = 'coconut'")
    }
    by_id: dict[int, list[float]] = {}
    for r in conn.execute(
        "SELECT compound_id, shift_ppm FROM shifts WHERE compound_id IN "
        "(SELECT id FROM compounds WHERE source = 'coconut')"
    ):
        by_id.setdefault(r["compound_id"], []).append(round(r["shift_ppm"], 2))
    return {name: tuple(sorted(by_id.get(cid, []))) for name, cid in ids.items()}


def cmd_stereo(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    families: dict[str, list[tuple[str, str]]] = {}
    n_records = 0
    for props in iter_derived(args.derived_sdf):
        ik, name = props.get("INCHIKEY", ""), props.get("COCONUT_ID", "")
        smi = props.get("SMILES", "")
        if not ik or not name:
            continue
        n_records += 1
        families.setdefault(ik.split("-")[0], []).append((name, smi))
    multi = {k: v for k, v in families.items() if len(v) > 1}
    old_conn, new_conn = open_ro(args.old), open_ro(args.new)
    old_lists, new_lists = _shift_lists(old_conn), _shift_lists(new_conn)
    old_conn.close()
    new_conn.close()
    kinds = ("ez_only", "tetrahedral_only", "both", "unclassified")
    agg = {k: {"families": 0, "old_differ": 0, "new_identical": 0, "members": 0} for k in kinds}
    detail = []
    for ik1, members in sorted(multi.items()):
        variants = [stereo_variants(s) for _, s in members]
        if any(v is None for v in variants):
            kind = "unclassified"
        else:
            n_full = len({v[0] for v in variants})
            n_no_tet = len({v[1] for v in variants})
            n_no_ez = len({v[2] for v in variants})
            if n_full == 1:
                kind = "unclassified"  # duplicates of one drawing
            elif n_no_tet == 1:  # equal once tetrahedral marks are gone
                kind = "tetrahedral_only"
            elif n_no_ez == 1:  # equal once double-bond marks are gone
                kind = "ez_only"
            else:
                kind = "both"
        olds = {old_lists.get(n) for n, _ in members if n in old_lists}
        news = {new_lists.get(n) for n, _ in members if n in new_lists}
        old_differ = len(olds) > 1
        new_identical = len(news) == 1 and len([n for n, _ in members if n in new_lists]) > 1
        a = agg[kind]
        a["families"] += 1
        a["members"] += len(members)
        a["old_differ"] += old_differ
        a["new_identical"] += new_identical
        detail.append([ik1, len(members), kind, int(old_differ), int(new_identical)])
    summary = {
        "records": n_records,
        "families": len(families),
        "families_with_several_members": len(multi),
        "kinds": {
            k: {
                **a,
                "share_old_differ": round(a["old_differ"] / a["families"], 4)
                if a["families"] else None,
                "share_new_identical": round(a["new_identical"] / a["families"], 4)
                if a["families"] else None,
            }
            for k, a in agg.items()
        },
    }
    (out / "stereo-summary.json").write_text(json.dumps(summary, indent=2))
    _write_tsv(
        out / "stereo-detail.tsv.gz",
        ["inchikey_first_block", "members", "kind", "old_differ", "new_identical"],
        detail,
    )
    print(json.dumps(summary, indent=1))
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("detection", help="detection statistics per hose_stats variant")
    d.add_argument("--db", action="append", required=True, help="LABEL=PATH, repeatable")
    d.add_argument("--nmrshiftdb-sdf", required=True)
    d.add_argument("--sample", type=int, default=2000)
    d.add_argument("--seed", type=int, default=0)
    d.add_argument("--compare", help="A,B: paired bootstrap of B minus A")
    d.add_argument("--radius", type=int, default=3)
    d.add_argument("--window", type=float, default=2.0)
    d.add_argument("--out", required=True)
    d.set_defaults(func=cmd_detection)

    e = sub.add_parser("environments", help="environments whose means moved")
    e.add_argument("--old", required=True)
    e.add_argument("--new", action="append", required=True, help="LABEL=PATH, repeatable")
    e.add_argument("--top", type=int, default=50)
    e.add_argument("--out", required=True)
    e.set_defaults(func=cmd_environments)

    h = sub.add_parser("hose-predict", help="HOSE error against measured shifts")
    h.add_argument("--db", action="append", required=True, help="LABEL=PATH, repeatable")
    h.add_argument("--nmrshiftdb-sdf", required=True)
    h.add_argument("--sample", type=int, default=2000)
    h.add_argument("--seed", type=int, default=0)
    h.add_argument("--out", required=True)
    h.set_defaults(func=cmd_hose_predict)

    s = sub.add_parser("stereo", help="stereo families of the COCONUT part")
    s.add_argument("--old", required=True)
    s.add_argument("--new", required=True)
    s.add_argument("--derived-sdf", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_stereo)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
