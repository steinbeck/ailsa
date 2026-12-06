"""Tests for scripts/coconut_answer_audit.py on synthetic data (no real benchmark identities)."""
from __future__ import annotations

import gzip
import importlib.util
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "coconut_answer_audit.py"

# textbook molecules; the audit only ever sees the keys computed here
MOLS = {
    "present_both": "CCO",
    "lost_removed": "CCN",
    "lost_damaged": "CCC",
    "lost_revoked": "CCCC",
    "lost_draft": "CCCCC",
    "lost_changed_old": "CCCCCC",
    "lost_changed_new": "CCCCCCC",
    "lost_absent": "CCCCCCCC",
    "gained": "c1ccccc1",
    "nmr_only": "CC(=O)O",
}


def _load():
    spec = importlib.util.spec_from_file_location("coconut_answer_audit", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["coconut_answer_audit"] = mod  # the worker pool pickles functions by module name
    spec.loader.exec_module(mod)
    return mod


def _ik(smiles: str) -> str:
    from rdkit import Chem

    return Chem.MolToInchiKey(Chem.MolFromSmiles(smiles))


def _b1(key: str) -> str:
    return _ik(MOLS[key]).split("-")[0]


def _write_gz(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with gzip.open(path, "wt") as fh:
        fh.write("\t".join(header) + "\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")


LIST_HDR = ["name", "source", "inchi_key", "inchi_key_block1"]
REM_HDR = ["coconut_id", "molecule_id", "inchi_key", "inchi_key_block1", "issue", "reason",
           "source_list", "via_constitution", "disposition"]
STAT_HDR = ["identifier", "molecule_id", "status", "inchi_key", "inchi_key_block1", "is_parent",
            "has_stereo", "is_placeholder"]


def _lrow(name: str, source: str, key: str) -> list[str]:
    ik = _ik(MOLS[key])
    return [name, source, ik, ik.split("-")[0]]


def _srow(ident: str, status: str, key: str) -> list[str]:
    ik = _ik(MOLS[key])
    return [ident, "1", status, ik, ik.split("-")[0], "1", "0", "0"]


def _rrow(ident: str, key: str, issue: str, reason: str, disp: str = "removed") -> list[str]:
    ik = _ik(MOLS[key])
    return [ident, "1", ik, ik.split("-")[0], issue, reason, "list", "0", disp]


@pytest.fixture
def audit_inputs(tmp_path: Path):
    v5 = tmp_path / "v5.tsv.gz"
    _write_gz(v5, LIST_HDR, [
        _lrow("CNP9999001", "COCONUT", "present_both"),
        _lrow("CNP9999002", "COCONUT", "lost_removed"),
        _lrow("CNP9999003", "COCONUT", "lost_damaged"),
        _lrow("CNP9999004", "COCONUT", "lost_revoked"),
        _lrow("CNP9999005", "COCONUT", "lost_draft"),
        _lrow("CNP9999006", "COCONUT", "lost_changed_old"),
        _lrow("CNP9999007", "COCONUT", "lost_absent"),
        _lrow("nmr1", "NMRShiftDB", "nmr_only"),
    ])
    v6 = tmp_path / "v6.tsv.gz"
    _write_gz(v6, LIST_HDR, [
        _lrow("CNP9999001.0", "COCONUT", "present_both"),
        _lrow("CNP9999006.0", "COCONUT", "lost_changed_new"),
        _lrow("CNP9999100.0", "COCONUT", "gained"),
        _lrow("nmr1", "NMRShiftDB", "nmr_only"),
    ])
    status = tmp_path / "status.tsv.gz"
    _write_gz(status, STAT_HDR, [
        _srow("CNP9999001.0", "APPROVED", "present_both"),
        _srow("CNP9999002.0", "APPROVED", "lost_removed"),
        _srow("CNP9999003.0", "APPROVED", "lost_damaged"),
        _srow("CNP9999004.0", "REVOKED", "lost_revoked"),
        _srow("CNP9999005.0", "DRAFT", "lost_draft"),
        _srow("CNP9999006.0", "APPROVED", "lost_changed_new"),
        _srow("CNP9999100.0", "APPROVED", "gained"),
    ])
    removed = tmp_path / "removed.tsv.gz"
    _write_gz(removed, REM_HDR, [
        _rrow("CNP9999002.0", "lost_removed", "881-tier1", "not a natural product"),
        _rrow("CNP9999003.0", "lost_damaged", "structure-check", "radical"),
        _rrow("CNP9999001.0", "present_both", "428", "hit but still present"),
        _rrow("CNP9999100.0", "gained", "882", "kept", "checked and kept"),
    ])
    truth = tmp_path / "truth.tsv"
    lines = ["case\tinchikey\tname\tsmiles"]
    n = 9901
    for key in MOLS:
        lines.append(f"CASE{n}\t{_ik(MOLS[key])}\tName{n}\t{MOLS[key]}")
        n += 1
    truth.write_text("\n".join(lines) + "\n")
    out = tmp_path / "private"
    return {"v5": v5, "v6": v6, "status": status, "removed": removed, "truth": truth, "out": out}


def _argv(i, extra=()):
    return ["audit", "--truth", str(i["truth"]), "--v5-list", str(i["v5"]), "--v6-list",
            str(i["v6"]), "--status-lookup", str(i["status"]), "--removed", str(i["removed"]),
            "--out", str(i["out"]), *extra]


def _per_case(i) -> dict[str, dict[str, str]]:
    lines = (i["out"] / "audit-per-case.tsv").read_text().splitlines()
    hdr = lines[0].split("\t")
    return {r.split("\t")[0]: dict(zip(hdr, r.split("\t"), strict=False)) for r in lines[1:]}


def test_compound_list_computes_missing_keys(tmp_path: Path) -> None:
    mod = _load()
    db = tmp_path / "x.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE compounds (name TEXT, smiles TEXT, inchi_key TEXT, source TEXT)")
    conn.execute("INSERT INTO compounds VALUES ('CNP1', 'CCO', '', 'COCONUT')")
    conn.execute("INSERT INTO compounds VALUES ('nmr1', 'CCN', ?, 'NMRShiftDB')", (_ik("CCN"),))
    conn.commit()
    conn.close()
    outs = []
    for w in (1, 2):
        out = tmp_path / f"o{w}.tsv.gz"
        assert mod.main(["compound-list", "--db", str(db), "--out", str(out),
                         "--workers", str(w)]) == 0
        outs.append(out)
    with gzip.open(outs[0], "rt") as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh]
    assert rows[0] == LIST_HDR
    assert rows[1] == ["CNP1", "COCONUT", _ik("CCO"), _ik("CCO").split("-")[0]]
    assert rows[2][2] == _ik("CCN") and rows[2][3] == _ik("CCN").split("-")[0]
    assert outs[0].read_bytes() == outs[1].read_bytes()


def test_audit_presence(audit_inputs) -> None:
    mod = _load()
    assert mod.main(_argv(audit_inputs)) == 0
    pc = _per_case(audit_inputs)
    first = pc["CASE9901"]
    assert (first["v5"], first["v6"], first["v5_coconut"], first["v6_coconut"]) == (
        "1", "1", "1", "1")
    nmr = pc["CASE9910"]
    assert (nmr["v5"], nmr["v6_coconut"], nmr["v5_coconut"]) == ("1", "0", "0")
    summary = json.loads((audit_inputs["out"] / "audit-summary.json").read_text())
    assert summary["total_graded"] == 10
    assert summary["presence"]["v5"] == 8
    assert summary["presence"]["v6"] == 4
    assert summary["presence"]["v5_coconut"] == 7
    assert summary["presence"]["v6_coconut"] == 3
    assert summary["gained"] == 2


def test_audit_lost_reasons(audit_inputs) -> None:
    mod = _load()
    assert mod.main(_argv(audit_inputs)) == 0
    pc = _per_case(audit_inputs)
    assert pc["CASE9902"]["reason"] == "removed by 881-tier1"
    assert pc["CASE9903"]["reason"] == "damaged: radical"
    assert pc["CASE9904"]["reason"] == "revoked in dump"
    assert pc["CASE9905"]["reason"] == "draft in dump"
    assert pc["CASE9906"]["reason"] == "structure changed"
    assert pc["CASE9908"]["reason"] == "absent from December dump"
    assert pc["CASE9901"]["reason"] == ""
    summary = json.loads((audit_inputs["out"] / "audit-summary.json").read_text())
    assert summary["lost"] == 6
    assert sum(summary["lost_by_reason"].values()) == 6
    assert summary["lost_by_reason"]["removed by 881-tier1"] == 1


def test_audit_removal_hits_reported(audit_inputs) -> None:
    mod = _load()
    before = {k: v.read_bytes() for k, v in audit_inputs.items() if k != "out"}
    assert mod.main(_argv(audit_inputs)) == 0
    pc = _per_case(audit_inputs)
    assert pc["CASE9901"]["hit_issues"] == "428"
    assert pc["CASE9902"]["hit_issues"] == "881-tier1"
    assert pc["CASE9909"]["hit_issues"] == ""  # kept disposition is not a removal
    summary = json.loads((audit_inputs["out"] / "audit-summary.json").read_text())
    assert summary["removal_hits_by_issue"]["428"] == 1
    assert summary["removal_hits_total"] >= 3
    for k, v in before.items():
        assert audit_inputs[k].read_bytes() == v


def test_audit_reads_the_old_damage_issue_value(audit_inputs) -> None:
    mod = _load()
    _write_gz(audit_inputs["removed"], REM_HDR, [
        _rrow("CNP9999003.0", "lost_damaged", "D-08", "radical"),  # table built before the rename
    ])
    assert mod.main(_argv(audit_inputs)) == 0
    assert _per_case(audit_inputs)["CASE9903"]["reason"] == "damaged: radical"


def test_audit_sibling_conflict_is_a_removal(audit_inputs) -> None:
    mod = _load()
    _write_gz(audit_inputs["removed"], REM_HDR, [
        _rrow("CNP9999002.0", "lost_removed", "882", "constitution sibling",
              "removed by constitution, conflicts with list criterion"),
        _rrow("CNP9999100.0", "gained", "878", "sibling with evidence",
              "kept: own natural-origin evidence (sibling of a flagged entry)"),
    ])
    assert mod.main(_argv(audit_inputs)) == 0
    pc = _per_case(audit_inputs)
    assert pc["CASE9902"]["reason"] == "removed by 882"
    assert pc["CASE9909"]["hit_issues"] == ""


def test_audit_refuses_out_inside_the_repository(audit_inputs, capsys) -> None:
    mod = _load()
    repo = SCRIPT.parents[1]
    inside = repo / "tmp-audit-must-not-exist"
    for out in (inside, repo, repo / "tests" / "x" / ".." / "y"):
        argv = _argv({**audit_inputs, "out": out})
        assert mod.main(argv) == 2
        assert "inside the repository" in capsys.readouterr().err
        assert not out.exists() or out == repo
    assert not inside.exists() and not (repo / "tests" / "y").exists()


def test_audit_refuses_existing_outputs(audit_inputs, capsys) -> None:
    mod = _load()
    assert mod.main(_argv(audit_inputs)) == 0
    before = (audit_inputs["out"] / "audit-per-case.tsv").read_bytes()
    capsys.readouterr()
    assert mod.main(_argv(audit_inputs)) == 2
    assert "refusing to overwrite" in capsys.readouterr().err
    assert (audit_inputs["out"] / "audit-per-case.tsv").read_bytes() == before


def test_audit_name_scheme(audit_inputs) -> None:
    mod = _load()
    assert mod._dump_ids("CNP9999001") == ["CNP9999001", "CNP9999001.0"]
    assert mod.main(_argv(audit_inputs)) == 0
    # v5 name has no ".0"; the lookup identifier has: still found, hence "structure changed"
    assert _per_case(audit_inputs)["CASE9906"]["reason"] == "structure changed"


def test_audit_summary_has_no_identities(audit_inputs) -> None:
    mod = _load()
    assert mod.main(_argv(audit_inputs)) == 0
    text = (audit_inputs["out"] / "audit-summary.json").read_text()
    assert not re.search(r"CASE\d", text)
    assert not re.search(r"\b[A-Z]{14}\b", text)
    for smi in MOLS.values():
        assert f'"{smi}"' not in text


def test_audit_cli_requires_out_and_prints_no_names(audit_inputs, capsys) -> None:
    mod = _load()
    argv = _argv(audit_inputs)
    i = argv.index("--out")
    with pytest.raises(SystemExit) as exc:
        mod.main(argv[:i])
    assert exc.value.code != 0
    capsys.readouterr()
    assert mod.main(argv) == 0
    captured = capsys.readouterr()
    assert "CASE99" not in captured.out + captured.err
    assert not re.search(r"\b[A-Z]{14}\b", captured.out + captured.err)
