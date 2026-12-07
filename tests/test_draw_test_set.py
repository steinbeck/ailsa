"""Tests for the phase test-set draw script, on synthetic data only."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "case-benchmark" / "draw_test_set.py"


def _load():
    spec = importlib.util.spec_from_file_location("draw_test_set", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = _load()

# 40 cases T001..T040; heavy atoms 10..40 cycling
SENTINEL = "SENTINEL_SMILES_x"


def _build(tmp_path, small_ok=True):
    idx = tmp_path / "index.tsv"
    names = []
    with open(idx, "w") as fh:
        fh.write("case\tsmiles\tmf\texperiments\n")
        for i in range(1, 41):
            n = f"T{i:03d}"
            names.append(n)
            ha = 10 + (i - 1) % 31 if small_ok else 30 + (i % 10)
            exp = "HSQC HMBC COSY"
            if i in (36, 37, 38, 39):
                exp = "HSQC COSY"
            fh.write(f"{n}\t{SENTINEL}\tC{ha - 1}H20O\t{exp}\n")
    card = tmp_path / "card.tsv"
    with open(card, "w") as fh:
        fh.write("case\tverdict\ttrue_ik\n")
        for n in names:
            fh.write(f"{n}\tWRONG\t{SENTINEL}\n")
    exl = tmp_path / "sample.txt"
    exl.write_text("".join(f"{n}\n" for n in names[0:5]))
    spike = tmp_path / "spike.txt"
    spike.write_text("".join(f"{n}\n" for n in names[5:8]))
    dl = tmp_path / "old-draw.log"
    dl.write_text("time\tx\nexclude\tT009\tlogcheck\nexclude\tT010\texplicit\n")
    return idx, card, exl, spike, dl


def _argv(tmp_path, out, seed=1, extra=()):
    idx, card, exl, spike, dl = _build(tmp_path) if not (tmp_path / "index.tsv").exists() else (
        tmp_path / "index.tsv",
        tmp_path / "card.tsv",
        tmp_path / "sample.txt",
        tmp_path / "spike.txt",
        tmp_path / "old-draw.log",
    )
    return [
        "--index", str(idx),
        "--scorecard", str(card),
        "--draw-log", str(dl),
        "--exclude-list", str(exl),
        "--spike-list", str(spike),
        "--seed", str(seed),
        "--small", "1", "--large", "4", "--smoke", "1",
        "--out", str(out),
        *extra,
    ]


def _lines(p):
    return p.read_text().split()


def test_draw_shape_and_exclusions(tmp_path):
    out = tmp_path / "o" / "draw"
    assert T.main(_argv(tmp_path, out)) == 0
    cases = _lines(out / "cases.txt")
    smoke = _lines(out / "smoke.txt")
    assert len(cases) == 8
    assert cases[:3] == ["T006", "T007", "T008"]
    assert len(smoke) == 1 and smoke[0] not in cases
    forbidden = {f"T{i:03d}" for i in (1, 2, 3, 4, 5, 9, 10, 36, 37, 38, 39)}
    assert not forbidden & set(cases + smoke)
    rows = [ln.split("\t") for ln in (out / "testset.tsv").read_text().splitlines()[1:]]
    by = {r[0]: r for r in rows}
    assert int(by[cases[3]][1]) <= 20
    assert all(int(by[c][1]) >= 26 for c in cases[4:])
    assert int(by[smoke[0]][1]) <= 20
    assert [by[c][3] for c in cases] == [f"t{i}" for i in range(1, 9)]
    assert by[smoke[0]][3] == "s1"


def test_reproducible_and_seed_dependent(tmp_path):
    a, b, c = (tmp_path / "o" / x for x in ("a", "b", "c"))
    assert T.main(_argv(tmp_path, a, seed=5)) == 0
    assert T.main(_argv(tmp_path, b, seed=5)) == 0
    assert T.main(_argv(tmp_path, c, seed=6)) == 0
    assert (a / "cases.txt").read_text() == (b / "cases.txt").read_text()
    assert _lines(a / "cases.txt")[3:] != _lines(c / "cases.txt")[3:]


def test_answer_columns_never_read(tmp_path):
    out = tmp_path / "o" / "draw"
    assert T.main(_argv(tmp_path, out)) == 0
    for f in out.iterdir():
        assert SENTINEL not in f.read_text()


def test_refuses_git_tree_and_reuse(tmp_path):
    inside = tmp_path / "repo"
    (inside / ".git").mkdir(parents=True)
    assert T.main(_argv(tmp_path, inside / "draw")) == 2
    out = tmp_path / "o" / "draw"
    assert T.main(_argv(tmp_path, out)) == 0
    assert T.main(_argv(tmp_path, out)) == 2


def test_shortfall_no_partial_output(tmp_path):
    out = tmp_path / "o" / "draw"
    assert T.main(_argv(tmp_path, out, extra=("--large", "40"))) == 2
    assert not out.exists()
