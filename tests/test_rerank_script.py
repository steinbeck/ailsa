"""Tests for the re-rank driver, the local grader and the anonymiser (synthetic data only)."""

from __future__ import annotations

import gzip
import importlib.util
import json
import math
import os
import sys
from pathlib import Path

import pytest
from rdkit import Chem

from ailsa.lsd.analyzer import LSDSolutionAnalyzer
from tests.conftest import requires_shiftpred
from tests.test_ranking_assigned import RolePredictor
from tests.test_ranking_posterior import (
    BUTANONE_LSD,
    StubGraphPredictor,
    fast_scoring_path,
    graph_from_smiles,
)

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


rr = _load("rerank_benchmark")

SMILES_A = ["CC(=O)CC", "CCCC=O"]
SMILES_B = ["CC(=O)CC"]


def _sol_text(n: int) -> str:
    atom = " 1  C 4 0 3 3  0   2 1   0 0   0 0   0 0\n"
    return "OUTLSD\n" + "".join(f"5 {k}\n{atom}" for k in range(1, n + 1)) + "0\n"


def _make_run(root: Path, name: str, iterations: dict[str, int]) -> Path:
    run = root / name
    (run / "analysis").mkdir(parents=True)
    (run / "meta.json").write_text(json.dumps({"case": name, "mf": "C4H8O"}))
    for it, n in iterations.items():
        d = run / "analysis" / it
        d.mkdir()
        (d / "compound.lsd").write_text(BUTANONE_LSD)
        (d / "compound.sol").write_text(_sol_text(n))
    return run


@pytest.fixture
def graphs(monkeypatch: pytest.MonkeyPatch):
    """The .sol files are placeholders; the parser returns graphs by iteration folder."""
    table = {
        "iteration_01": [graph_from_smiles(s, i) for i, s in enumerate(SMILES_B, 1)],
        "iteration_02": [graph_from_smiles(s, i) for i, s in enumerate(SMILES_A, 1)],
    }

    def parse(path):
        return table[Path(path).parent.name]

    monkeypatch.setattr(LSDSolutionAnalyzer, "parse_sol_file", staticmethod(parse))
    return table


@pytest.fixture
def runs_root(tmp_path: Path) -> Path:
    root = tmp_path / "runs"
    _make_run(root, "CASE9001", {"iteration_01": 1, "iteration_02": 2})
    return root


def _read(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _patch_hose(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rr, "_build_predictor", lambda backend, db, solvent=None: RolePredictor())


def _patch_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    def build(backend, db, solvent=None):
        p = StubGraphPredictor(fast_scoring_path())
        p.tier = "fast"
        return p

    monkeypatch.setattr(rr, "_build_predictor", build)


def test_inventory(tmp_path: Path, runs_root: Path) -> None:
    out = tmp_path / "inv.json"
    assert rr.main(["inventory", "--runs-root", str(runs_root), "--out", str(out)]) == 0
    inv = json.loads(out.read_text())
    assert [e["run"] for e in inv] == ["CASE9001"]
    assert len(inv[0]["iterations"]) == 2
    assert rr.main(["inventory", "--runs-root", str(runs_root), "--out", str(out)]) == 1


def test_no_truth_option() -> None:
    for sub in (["rank"], ["inventory"]):
        parser = rr.build_parser()
        action = next(a for a in parser._actions if a.dest == "cmd")
        text = action.choices[sub[0]].format_help().lower()
        assert "truth" not in text
    assert "truth" not in rr.build_parser().format_help().lower()


def test_hose_runs_mode_and_order(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "old", "--out", str(out), "--workers", "1"]
    )
    assert code == 0
    recs = _read(out / "old.jsonl.gz")
    assert len(recs) == 2 and recs[0]["iteration"] != recs[1]["iteration"]
    last = recs[-1]
    assert last["order_by"] == "mae"
    assert last["n_distinct"] == 2 and last["over_cap"] is None
    assert last["formula"] == "C4H8O"
    assert len(last["all_ik1"]) == 2 == len(last["all_mae"])
    assert last["all_mae"] == sorted(last["all_mae"])
    smiles, ik, formula, taut, mae, post = last["top"][0]
    assert smiles == Chem.MolToSmiles(Chem.MolFromSmiles("CC(=O)CC")) and post is None
    assert (out / "old.status").read_text().strip().endswith("exit=0")
    # overwrite is refused
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "old", "--out", str(out), "--workers", "1"]
    )
    assert code == 1


@requires_shiftpred
def test_shiftpred_runs_mode_with_exploratory(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_fast(monkeypatch)
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "shiftpred-fast", "--label", "fast",
         "--out", str(out), "--workers", "1", "--exploratory-lsd-loglik"]
    )
    assert code == 0
    last = _read(out / "fast.jsonl.gz")[-1]
    assert last["order_by"] == "posterior"
    assert abs(sum(last["all_posterior"]) - 1.0) < 1e-3
    assert last["top"][0][5] is not None
    assert len(last["explo_ik1"]) == last["n_distinct"] == 2
    assert last["explo_ik1"][0] == last["all_ik1"][0]  # butanone fits best either way


def test_caps(tmp_path, runs_root, graphs, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "c1", "--out", str(out), "--workers", "1", "--max-solutions", "1"]
    )
    recs = _read(out / "c1.jsonl.gz")
    capped = [r for r in recs if r["over_cap"] == "solutions"]
    assert len(capped) == 1 and capped[0]["n_solutions"] == 2 and capped[0]["top"] == []
    rr.main(
        ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
         "--label", "c2", "--out", str(out), "--workers", "1", "--max-distinct", "1"]
    )
    recs = _read(out / "c2.jsonl.gz")
    assert [r["over_cap"] for r in recs if r["n_distinct"] == 2] == ["distinct"]


def test_workers_equivalent(tmp_path, runs_root, graphs, monkeypatch) -> None:
    if "fork" not in rr.mp.get_all_start_methods():
        pytest.skip("needs fork")
    _patch_hose(monkeypatch)
    out = tmp_path / "out"
    for label, w in (("w1", "1"), ("w2", "2")):
        rr.main(
            ["rank", "--runs-root", str(runs_root), "--backend", "hose", "--db", "x",
             "--label", label, "--out", str(out), "--workers", w]
        )

    def strip(recs):
        return [{k: v for k, v in r.items() if k not in ("wall_s", "label")} for r in recs]

    assert strip(_read(out / "w1.jsonl.gz")) == strip(_read(out / "w2.jsonl.gz"))


def test_solvent_map(tmp_path) -> None:
    tsv = tmp_path / "s.tsv"
    tsv.write_text("case\tsolvent\nCASE9001\tCDCl3\nCASE9002\t\n")
    assert rr.read_solvent_map(str(tsv)) == {"CASE9001": "CDCl3"}
    units = rr.collect_units([], None, {})
    assert units == []


def test_solvent_map_normalises_spellings(tmp_path, capsys) -> None:
    tsv = tmp_path / "s.tsv"  # no header, as in the private map
    tsv.write_text("CASE9001\tMeOD\nCASE9002\tDMSO\nCASE9003\tTHF\nCASE9004\tcdcl3\n")
    assert rr.read_solvent_map(str(tsv)) == {
        "CASE9001": "CD3OD", "CASE9002": "DMSO", "CASE9004": "CDCl3"
    }
    assert "THF (1)" in capsys.readouterr().err


def test_solvent_reaches_units(tmp_path, runs_root) -> None:
    units = rr.collect_units([runs_root], None, {"CASE9001": "CDCl3"})
    assert units and all(u["solvent"] == "CDCl3" for u in units)
    units = rr.collect_units([runs_root], None, {})
    assert all(u["solvent"] is None for u in units)


def test_sets_mode_hose(tmp_path, monkeypatch) -> None:
    _patch_hose(monkeypatch)
    sets = tmp_path / "sets.jsonl"
    sets.write_text(
        json.dumps(
            {"set_id": "aa", "peaks": [[209.3, 0], [29.4, 3], [29.4, 3], [7.9, 3]],
             "smiles": ["CCCC=O", "CC(=O)CC"]}
        )
        + "\n"
    )
    out = tmp_path / "out"
    code = rr.main(
        ["rank", "--sets-jsonl", str(sets), "--backend", "hose", "--db", "x", "--label", "old",
         "--out", str(out), "--workers", "1"]
    )
    assert code == 0
    rec = _read(out / "old.sets.jsonl.gz")[0]
    assert rec["set_id"] == "aa" and rec["order_by"] == "mae"
    assert rec["order"][0] == 1  # butanone (input index 1) fits the lines best
    assert (out / "old.sets.status").read_text().strip().endswith("exit=0")


@requires_shiftpred
def test_sets_mode_posterior_aligned(tmp_path, monkeypatch) -> None:
    class FastSets(StubGraphPredictor):
        tier = "fast"

        def predict_from_mol(self, mol, smiles=""):
            from ailsa.prediction.models import PredictedShift, PredictionResult

            table = {0: 209.3, 1: 200.0, 2: 36.9, 3: 18.0}
            preds = [
                PredictedShift(atom_index=a.GetIdx(), shift=table[a.GetTotalNumHs()],
                               sigma=1.0, status="ok", support=3)
                for a in mol.GetAtoms() if a.GetSymbol() == "C"
            ]
            return PredictionResult(smiles=smiles, predictions=preds,
                                    carbon_count=len(preds), success_count=len(preds))

    monkeypatch.setattr(
        rr, "_build_predictor", lambda b, d, s=None: FastSets(fast_scoring_path())
    )
    sets = tmp_path / "sets.jsonl"
    sets.write_text(
        json.dumps(
            {"set_id": "bb", "peaks": [[209.3, 0], [36.9, 2], [18.0, 3], [18.0, 3]],
             "smiles": ["CCCC=O", "CC(=O)CC"]}
        )
        + "\n"
    )
    out = tmp_path / "out"
    assert rr.main(["rank", "--sets-jsonl", str(sets), "--backend", "shiftpred-fast",
                    "--label", "n", "--out", str(out), "--workers", "1"]) == 0
    rec = _read(out / "n.sets.jsonl.gz")[0]
    assert rec["order_by"] == "posterior" and len(rec["posterior"]) == 2
    assert math.isclose(sum(rec["posterior"]), 1.0, abs_tol=1e-6)
    assert rec["order"][0] == int(rec["posterior"][1] > rec["posterior"][0])
    assert os.path.exists(out / "n.sets.status")


# ---------------------------------------------------------------------------
# local grader and anonymiser
# ---------------------------------------------------------------------------

gr = _load("grade_rerank")
sp = _load("split_4b_sets")

BUTANONE = "CC(=O)CC"
BUTANAL = "CCCC=O"
BUTANOL = "CCCCO"


def _ik(smiles: str) -> str:
    return Chem.MolToInchiKey(Chem.MolFromSmiles(smiles))


def _entry(smiles: str, mae: float = 1.0, post: float | None = None) -> list:
    gb = gr._gb()
    return [smiles, _ik(smiles), gb.formula_from_smiles(smiles), gb.tautomer_key(smiles), mae, post]


def _rec(run, it, smiles, maes=None, over_cap=None, n_solutions=2):
    maes = maes or [1.0 + i for i in range(len(smiles))]
    return {
        "run": run, "iteration": it, "formula": "C4H8O", "n_solutions": n_solutions,
        "n_distinct": len(smiles), "over_cap": over_cap, "error": None, "order_by": "mae",
        "top": [] if over_cap else [_entry(s, m) for s, m in zip(smiles, maes, strict=True)],
        "all_ik1": [] if over_cap else [_ik(s).split("-")[0] for s in smiles],
        "all_mae": [] if over_cap else maes,
    }


def _write_results(folder: Path, label: str, recs: list[dict]) -> None:
    with gzip.open(folder / f"{label}.jsonl.gz", "wt") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")


def _truth(path: Path) -> None:
    rows = [("CASE9001", BUTANONE), ("CASE9002", BUTANAL), ("CASE9003", BUTANONE),
            ("CASE9004", BUTANONE), ("CASE9005", BUTANONE)]
    lines = ["case\tsmiles\tmf\tinchikey\tname"]
    lines += [f"{c}\t{s}\tC4H8O\t{_ik(s)}\tsynthetic" for c, s in rows]
    path.write_text("\n".join(lines) + "\n")


def test_answer_rank_keys_equals_grade_blind() -> None:
    gb = gr._gb()
    cands = [BUTANAL, BUTANOL, BUTANONE]
    entries = [_entry(s) for s in cands]
    ik1 = _ik(BUTANONE).split("-")[0]
    expected = gb.answer_rank(cands, ik1, "C4H8O", true_smiles=BUTANONE)
    assert gr.answer_rank_keys(entries, ik1, "C4H8O", gb.tautomer_key(BUTANONE)) == expected
    assert expected[0] == 2  # the butanol is dropped by the formula filter
    # tautomer match without equal constitution
    enol, keto = "CC(O)=C", "CC(C)=O"
    ents = [_entry(BUTANAL), _entry(keto)]
    want = gb.answer_rank([BUTANAL, keto], _ik(enol).split("-")[0], "", true_smiles=enol)
    got = gr.answer_rank_keys(ents, _ik(enol).split("-")[0], "", gb.tautomer_key(enol))
    assert got == want and got[0] == 2
    # no formula: nothing filtered; no match: None
    assert gr.answer_rank_keys(entries, "ZZZ", "", "")[0] is None


def test_statistics_hand_values() -> None:
    lo, hi = gr.wilson(1, 2)
    assert lo == pytest.approx(0.0945, abs=1e-3) and hi == pytest.approx(0.9055, abs=1e-3)
    base = {f"r{i}": i == 0 for i in range(6)}
    other = {f"r{i}": i != 0 for i in range(6)}
    other["r0"] = False
    res = gr.mcnemar(base, other)
    assert (res["baseline_only"], res["label_only"]) == (1, 5)
    assert res["p_exact"] == pytest.approx(0.21875)
    ci = gr.bootstrap_diff(base, other)
    assert ci == gr.bootstrap_diff(base, other)
    assert ci[0] <= 4 / 6 <= ci[1]


def _grading_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    res = tmp_path / "res"
    res.mkdir()
    old = [
        _rec("CASE9001", "01", [BUTANONE]),
        _rec("CASE9001", "02", [BUTANAL, BUTANONE], maes=[1.0, 3.0]),
        _rec("CASE9002", "01", [BUTANAL, BUTANONE]),
        _rec("CASE9002", "02", [BUTANONE]),
        _rec("CASE9003", "01", [BUTANONE]),
        _rec("CASE9004", "01", [BUTANONE]),
        _rec("CASE9005", "01", [BUTANONE]),
    ]
    new = [
        _rec("CASE9001", "01", [BUTANONE]),
        _rec("CASE9001", "02", [BUTANONE, BUTANAL]),
        _rec("CASE9002", "01", [BUTANAL, BUTANONE]),
        _rec("CASE9002", "02", [BUTANONE]),
        _rec("CASE9003", "01", [], over_cap="solutions", n_solutions=300000),
        _rec("CASE9005", "01", [BUTANONE]),
    ]
    _write_results(res, "old", old)
    _write_results(res, "new", new)
    truth = tmp_path / "truth.tsv"
    _truth(truth)
    stats = tmp_path / "stats.py"
    stats.write_text(
        'raise SystemExit("must not run")\nRETIRED = {"CASE9005"}\nNOTBLIND = {"CASE9003"}\n'
    )
    return res, truth, stats


def test_grade_counts_definitions_and_overcap(tmp_path: Path) -> None:
    res, truth, stats = _grading_fixture(tmp_path)
    out = tmp_path / "out"
    code = gr.main(["--results", str(res), "--truth", str(truth), "--stats-module", str(stats),
                    "--labels", "old,new", "--baseline", "old", "--out", str(out)])
    assert code == 0
    s = json.loads((out / "rerank-summary.json").read_text())
    old_last = s["labels"]["old"]["last"]
    got = (old_last["all"]["n_graded"], old_last["all"]["rank1"], old_last["all"]["top10"])
    assert got == (4, 2, 3)
    assert (old_last["blind"]["n_graded"], old_last["blind"]["rank1"]) == (3, 1)
    old_oracle = s["labels"]["old"]["oracle"]["all"]
    assert (old_oracle["rank1"], old_oracle["top10"]) == (3, 4)
    new_last = s["labels"]["new"]["last"]["all"]
    assert new_last["n_graded"] == 2 and new_last["n_over_cap"] == 1
    assert new_last["n_without_set"] == 1 and new_last["rank1"] == 1
    assert s["retired_excluded"] == 1
    mc = s["labels"]["new"]["vs_baseline"]["last"]["all"]["rank1"]
    assert (mc["pairs"], mc["baseline_only"], mc["label_only"]) == (2, 0, 1)
    assert mc["p_exact"] == 1.0 and len(mc["diff_ci95"]) == 2
    percase = (out / "rerank-percase.tsv").read_text()
    assert "CASE9005" not in percase and "over_cap" in percase and "no_set" in percase


def test_grade_counts_truth_cases_without_any_result(tmp_path: Path) -> None:
    res, truth, stats = _grading_fixture(tmp_path)
    with open(truth, "a") as fh:  # a run that produced no solution set has no result line
        fh.write(f"CASE9006\t{BUTANONE}\tC4H8O\t{_ik(BUTANONE)}\tsynthetic\n")
    out = tmp_path / "out"
    assert gr.main(["--results", str(res), "--truth", str(truth), "--stats-module", str(stats),
                    "--labels", "old,new", "--out", str(out)]) == 0
    s = json.loads((out / "rerank-summary.json").read_text())
    assert s["labels"]["old"]["last"]["all"]["n_without_set"] == 1
    assert s["labels"]["new"]["last"]["all"]["n_without_set"] == 2
    assert s["labels"]["old"]["last"]["all"]["n_graded"] == 4  # no miss added


def test_duplicate_run_names_across_roots_refused(tmp_path: Path, capsys) -> None:
    for arm in ("arm_a", "arm_b"):
        _make_run(tmp_path / arm, "CASE9001", {"iteration_01": 1})
    roots = [str(tmp_path / "arm_a"), str(tmp_path / "arm_b")]
    with pytest.raises(ValueError, match="CASE9001"):
        rr.collect_units(roots, None, {})
    args = ["rank", "--label", "x", "--out", str(tmp_path / "o"), "--backend", "shiftpred-fast"]
    for root in roots:
        args += ["--runs-root", root]
    assert rr.main(args) == 2
    assert "CASE9001" in capsys.readouterr().err
    assert not (tmp_path / "o" / "x.jsonl.gz").exists()


def test_mae_distribution(tmp_path: Path) -> None:
    res, truth, stats = _grading_fixture(tmp_path)
    solv = tmp_path / "solvent.tsv"
    solv.write_text("CASE9001\tCDCl3\nCASE9002\tCDCl3\nCASE9003\tDMSO\nCASE9004\tDMSO\n")
    out = tmp_path / "out"
    gr.main(["--results", str(res), "--truth", str(truth), "--stats-module", str(stats),
             "--labels", "old,new", "--baseline", "old", "--solvent-map", str(solv),
             "--out", str(out)])
    rows = [ln.split("\t") for ln in (out / "mae-distribution.tsv").read_text().splitlines()]
    assert rows[0][:3] == ["case", "iteration", "label"]
    row = next(r for r in rows if r[:3] == ["CASE9001", "02", "old"])
    assert row[3:] == ["2", "3.0", "1.0", "1.0", "2"]
    summ = json.loads((out / "mae-summary.json").read_text())
    assert summ["old"]["mae_truth"]["n"] >= 1
    assert "share_answers_mae_below_2ppm" in summ["old"]
    s = json.loads((out / "rerank-summary.json").read_text())
    by = s["labels"]["old"]["last"]["by_solvent"]
    assert by["CDCl3"]["n"] == 2 and by["DMSO"]["n"] == 2


def test_sets_mode_metrics(tmp_path: Path) -> None:
    folder = tmp_path / "sets"
    folder.mkdir()
    key = tmp_path / "key.tsv"
    key.write_text("set_id\tcase\ttruth_index\naa\tCASE9001\t1\nbb\tCASE9002\t0\n")
    with gzip.open(folder / "m.sets.jsonl.gz", "wt") as fh:
        for sid in ("aa", "bb"):
            rec = {"set_id": sid, "order_by": "mae", "order": [1, 0], "posterior": None}
            fh.write(json.dumps(rec) + "\n")
    res = gr.grade_sets(folder, str(key), ["m"])
    assert res["labels"]["m"]["top1"] == 0.5 and res["labels"]["m"]["logloss"] is None


@requires_shiftpred
def test_sets_mode_posterior_logloss(tmp_path: Path) -> None:
    folder = tmp_path / "sets"
    folder.mkdir()
    key = tmp_path / "key.tsv"
    key.write_text("set_id\tcase\ttruth_index\naa\tCASE9001\t0\nbb\tCASE9002\t1\n")
    with gzip.open(folder / "p.sets.jsonl.gz", "wt") as fh:
        fh.write(json.dumps({"set_id": "aa", "order_by": "posterior", "order": [0, 1],
                             "posterior": [0.9, 0.1]}) + "\n")
        fh.write(json.dumps({"set_id": "bb", "order_by": "posterior", "order": [1, 0],
                             "posterior": [0.2, 0.8]}) + "\n")
    res = gr.grade_sets(folder, str(key), ["p"])["labels"]["p"]
    assert res["top1"] == 1.0
    assert res["logloss"] == pytest.approx((-math.log(0.9) - math.log(0.8)) / 2)


def test_split_4b_anonymises(tmp_path: Path) -> None:
    src = tmp_path / "lane.jsonl"
    sets = [
        {"case": "CASE9001", "iteration": "iteration_02", "peaks": [[10.0, 3]],
         "candidates": ["CCC", "CCCC", "CCCCC", "CCCCCC"], "truth_index": 2, "solvent": None},
        {"case": "CASE9002", "iteration": "iteration_01", "peaks": [[20.0, 1]],
         "candidates": ["CCO", "CCCO"], "truth_index": 0, "solvent": None},
    ]
    src.write_text("\n".join(json.dumps(x) for x in sets) + "\n")
    anon, key = tmp_path / "anon.jsonl", tmp_path / "key.tsv"
    args = ["--in", str(src), "--anon-out", str(anon), "--key-out", str(key), "--seed", "0"]
    assert sp.main(args) == 0
    text = anon.read_text()
    assert "CASE" not in text and "truth" not in text and "iteration" not in text
    lines = [json.loads(x) for x in text.splitlines()]
    import hashlib

    # random ids: not a hash of case and iteration, which could be reversed by enumeration
    ids = [rec["set_id"] for rec in lines]
    assert len(set(ids)) == 2
    assert all(len(i) == 12 and int(i, 16) >= 0 for i in ids)
    assert ids[0] != hashlib.sha1(b"CASE9001iteration_02").hexdigest()[:12]
    assert sorted(lines[0]["smiles"]) == sorted(sets[0]["candidates"])
    rows = [r.split("\t") for r in key.read_text().splitlines()[1:]]
    assert [r[0] for r in rows] == ids
    assert rows[0][1] == "CASE9001"
    assert lines[0]["smiles"][int(rows[0][2])] == "CCCCC"
    assert lines[1]["smiles"][int(rows[1][2])] == "CCO"
    assert sp.main(args) == 1  # refuses to overwrite
    again = tmp_path / "anon2.jsonl"
    sp.main(["--in", str(src), "--anon-out", str(again), "--key-out", str(tmp_path / "k2.tsv")])
    rerun = [json.loads(x) for x in again.read_text().splitlines()]
    # the seeded shuffle repeats; the ids are new on every run
    assert [(r["peaks"], r["smiles"]) for r in rerun] == [(r["peaks"], r["smiles"]) for r in lines]
    assert not {r["set_id"] for r in rerun} & set(ids)
