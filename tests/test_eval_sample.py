"""Tests for the evaluation-sample draw script, on synthetic data only."""

import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "case-benchmark" / "draw_eval_sample.py"


def _load():
    spec = importlib.util.spec_from_file_location("draw_eval_sample", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = _load()

# formulas giving a known heavy-atom count: C<n>H<m>O  -> n+1
BANDS = {
    "le20": [8, 12, 15, 18],
    "21-25": [21, 23, 25],
    "26-30": [26, 28, 30],
    "ge31": [31, 34, 38],
}


def _build(tmp_path, per_cell=12, nr_heavy=False, spike_extra=True):
    """Synthetic index and two scorecards. Returns (index, scorecards, logcheck, names)."""
    rows = []
    cases = []
    n = 1000
    for has in BANDS.values():
        for kind in ("solved", "unsolved"):
            for i in range(per_cell):
                n += 1
                ha = has[i % len(has)]
                if kind == "solved":
                    v = "SOLVED_TOP1"
                elif nr_heavy:
                    v = "NO_RESULT" if i < per_cell - 5 else "WRONG"
                else:
                    v = ["WRONG", "NO_RESULT", "CORRECT_RANK_3"][i % 3]
                exp = "HSQC HMBC COSY" if i % 2 == 0 else "HSQC HMBC"
                rows.append((f"CASE{n}", f"C{ha - 1}H20O", exp, v))
                cases.append(f"CASE{n}")
    idx = tmp_path / "index.tsv"
    with open(idx, "w") as fh:
        fh.write("case\tname\tmf\theavy_atoms\texperiments\n")
        for c, mf, exp, _ in rows:
            fh.write(f"{c}\tSENTINEL_NAME_x\t{mf}\t0\t{exp}\n")
    cards = []
    half = len(rows) // 2
    for arm, part in (("armA", rows[:half]), ("armB", rows[half:])):
        p = tmp_path / f"{arm}.tsv"
        with open(p, "w") as fh:
            fh.write("case\tverdict\tmatched_rank\ttrue_name\ttrue_ik\ttop_ik\n")
            for c, _, _, v in part:
                r = "1" if v == "SOLVED_TOP1" else ""
                fh.write(f"{c}\t{v}\t{r}\tSENTINEL_IK_x\tSENTINEL_IK_x\tSENTINEL_IK_x\n")
        cards.append(f"{arm}={p}")
    lc = tmp_path / "logcheck.md"
    lc.write_text(
        "# x\n## Not blind (2 datasets, foo)\nCASE1001 CASE1002\n"
        "## Weaker hints (1 datasets, bar)\nCASE1003\n## Other\nCASE1004\n"
    )
    return idx, cards, lc, cases


def _argv(idx, cards, lc, out, ss=11, ps=22, extra=()):
    a = [
        "--index",
        str(idx),
        "--exclude-logcheck",
        str(lc),
        "--sample-seed",
        str(ss),
        "--spike-seed",
        str(ps),
        "--out",
        str(out),
    ]
    for c in cards:
        a += ["--scorecard", c]
    return a + list(extra)


def _run(tmp_path, out_name="out", **kw):
    idx, cards, lc, cases = _build(
        tmp_path, **{k: v for k, v in kw.items() if k in ("per_cell", "nr_heavy")}
    )
    out = tmp_path / out_name
    ss = kw.get("ss", 11)
    rc = D.main(_argv(idx, cards, lc, out, ss=ss, extra=kw.get("extra", ())))
    return rc, out, (idx, cards, lc)


def _rows(path):
    lines = path.read_text().splitlines()
    h = lines[0].split("\t")
    return [dict(zip(h, ln.split("\t"), strict=False)) for ln in lines[1:]]


@pytest.mark.parametrize(
    "mf,n", [("C10H18O", 11), ("C12H16O3", 15), ("C6H5Br", 7), ("CHCl3", 4), ("C2H5D", 2)]
)
def test_heavy_atoms(mf, n):
    assert D.heavy_atoms(mf) == n


def test_heavy_atoms_bad():
    with pytest.raises(ValueError, match="x1"):
        D.heavy_atoms("x1")


def test_reads_only_named_columns(tmp_path):
    rc, out, _ = _run(tmp_path)
    assert rc == 0
    for f in out.iterdir():
        if f.name == "draw.log":
            continue
        text = f.read_text()
        assert "SENTINEL" not in text
        for h in D.FORBIDDEN_COLUMNS:
            assert not re.search(rf"\b{h}\b", text)
    assert "SENTINEL" not in (out / "draw.log").read_text()


def test_deterministic(tmp_path):
    idx, cards, lc, _ = _build(tmp_path)
    for n in ("o1", "o2", "o3"):
        ss = 99 if n == "o3" else 11
        assert D.main(_argv(idx, cards, lc, tmp_path / n, ss=ss)) == 0
    for f in ("sample.tsv", "spike.tsv"):
        assert (tmp_path / "o1" / f).read_bytes() == (tmp_path / "o2" / f).read_bytes()
    assert (tmp_path / "o1" / "sample.tsv").read_bytes() != (
        tmp_path / "o3" / "sample.tsv"
    ).read_bytes()


def test_strata_and_allocation(tmp_path):
    rc, out, _ = _run(tmp_path)
    rows = _rows(out / "sample.tsv")
    assert len(rows) == 25
    cnt = {}
    for r in rows:
        cnt[(r["stratum"], r["old_verdict_kind"])] = (
            cnt.get((r["stratum"], r["old_verdict_kind"]), 0) + 1
        )
        assert D.heavy_atoms(r["formula"]) == int(r["heavy_atoms"])
        assert D.stratum(int(r["heavy_atoms"])) == r["stratum"]
    for s, (a, b) in D.ALLOCATION.items():
        assert cnt[(s, "solved")] == a
        assert cnt[(s, "unsolved")] == b


def test_spike_disjoint(tmp_path):
    rc, out, (idx, _, _) = _run(tmp_path)
    spike = _rows(out / "spike.tsv")
    assert len(spike) == 3
    exp = {}
    for ln in idx.read_text().splitlines()[1:]:
        f = ln.split("\t")
        exp[f[0]] = f[4]
    sample = {r["case"] for r in _rows(out / "sample.tsv")}
    for r in spike:
        assert int(r["heavy_atoms"]) <= 15
        assert "COSY" in exp[r["case"]]
        assert r["case"] not in sample


def test_exclusions(tmp_path):
    rc, out, _ = _run(tmp_path, extra=("--exclude", "CASE1010"))
    names = {r["case"] for r in _rows(out / "sample.tsv")} | {
        r["case"] for r in _rows(out / "spike.tsv")
    }
    assert not names & {"CASE1001", "CASE1002", "CASE1003", "CASE1010"}
    log = (out / "draw.log").read_text()
    assert "exclude\tCASE1010\texplicit" in log
    assert "CASE1004" not in log


def test_logcheck_count_mismatch(tmp_path, capsys):
    idx, cards, lc, _ = _build(tmp_path)
    lc.write_text(
        "## Not blind (5 datasets, x)\nCASE1001\n## Weaker hints (1 datasets, y)\nCASE1003\n"
    )
    rc = D.main(_argv(idx, cards, lc, tmp_path / "o"))
    assert rc != 0
    assert "heading says 5" in capsys.readouterr().err
    assert not (tmp_path / "o").exists()


def test_no_verdict_excluded(tmp_path):
    idx, cards, lc, _ = _build(tmp_path)
    with open(idx, "a") as fh:
        fh.write("CASE9001\tSENTINEL_NAME_x\tC10H18O\t0\tHSQC HMBC COSY\n")
    assert D.main(_argv(idx, cards, lc, tmp_path / "o")) == 0
    assert "datasets without old verdict (excluded): 1" in (tmp_path / "o" / "draw.log").read_text()
    assert "CASE9001" not in (tmp_path / "o" / "sample.tsv").read_text()


def test_no_result_cap(tmp_path):
    rc, out, _ = _run(tmp_path, nr_heavy=True, per_cell=16)
    rows = _rows(out / "sample.tsv")
    assert sum(r["old_verdict"] == "NO_RESULT" for r in rows) <= 4
    assert "replacement" in (out / "draw.log").read_text()


def test_no_result_cap_shortfall(tmp_path):
    pool = []
    for i in range(30):
        pool.append(
            {
                "case": f"CASE{2000 + i}",
                "stratum": "ge31",
                "kind": "unsolved",
                "verdict": "NO_RESULT",
            }
        )
    log = []
    alloc = {"le20": (0, 0), "21-25": (0, 0), "26-30": (0, 0), "ge31": (0, 8)}
    sample = D.draw_sample(pool, 1, alloc, 4, log)
    assert len(sample) == 8
    assert any("no replacement" in ln for ln in log)


def test_shortfall_recorded(tmp_path):
    rc, out, _ = _run(tmp_path, per_cell=2)
    log = (out / "draw.log").read_text()
    assert re.search(r"shortfall: stratum \S+ kind \S+ missing \d+", log)


def test_refuses_repo_output(tmp_path):
    idx, cards, lc, _ = _build(tmp_path)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    out = repo / "out"
    assert D.main(_argv(idx, cards, lc, out)) == 2
    assert not out.exists()


def test_refuses_output_when_git_cannot_tell(tmp_path, monkeypatch):
    """A git failure (dubious ownership, timeout) is no evidence of being outside a repo."""
    idx, cards, lc, _ = _build(tmp_path)
    monkeypatch.setattr(D, "git_worktree_state", lambda path: "unknown")
    out = tmp_path / "out"
    assert D.main(_argv(idx, cards, lc, out)) == 2
    assert not out.exists()


def test_refuses_overwrite(tmp_path):
    idx, cards, lc, _ = _build(tmp_path)
    assert D.main(_argv(idx, cards, lc, tmp_path / "o")) == 0
    assert D.main(_argv(idx, cards, lc, tmp_path / "o")) == 2


def test_check_mode(tmp_path, capsys):
    rc, out, _ = _run(tmp_path, extra=("--exclude", "CASE1010"))
    capsys.readouterr()
    assert D.main(["--check", str(out)]) == 0
    text = capsys.readouterr().out
    assert "CASE" not in text
    assert "sample rows: 25" in text
    assert "spike rows: 3" in text
    assert "overlap sample/spike: 0" in text
    assert "excluded in sample: 0" in text


def test_script_has_no_real_names():
    text = SCRIPT.read_text()
    assert re.search(r"\bCASE\d+\b", text) is None
    assert "lucy" not in text.lower()
