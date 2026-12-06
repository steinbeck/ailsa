"""Tests for scripts/build_coconut_removal_list.py on synthetic dump text (no real compounds)."""
from __future__ import annotations

import hashlib
import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("rdkit")
from rdkit import Chem  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_coconut_removal_list.py"


def _load():
    spec = importlib.util.spec_from_file_location("build_coconut_removal_list", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses and pickling (pool workers) need this
    spec.loader.exec_module(mod)
    return mod


mod = _load()


def _key(smiles: str) -> str:
    return Chem.MolToInchiKey(Chem.MolFromSmiles(smiles))


def _dump_text(rows: list[dict[str, str]], cols: list[str]) -> str:
    out = [
        "-- PostgreSQL database dump",
        "COPY public.other (a, b) FROM stdin;",
        "1\tx",
        "\\.",
        "",
        f"COPY public.molecules ({', '.join(cols)}) FROM stdin;",
    ]
    for r in rows:
        out.append("\t".join(r[c] for c in cols))
    out += [
        "\\.",
        "",
        "COPY public.collections (id, title) FROM stdin;",
        "7\tSynthetic collection",
        "\\.",
        "",
        "COPY public.collection_molecule (collection_id, molecule_id) FROM stdin;",
        "7\t1",
        "7\t2",
        "\\.",
        "",
        "COPY public.other (a, b) FROM stdin;",
        "2\ty",
        "\\.",
        "",
    ]
    return "\n".join(out) + "\n"


def _row(mid: int, ident: str, smiles: str, status: str = "APPROVED") -> dict[str, str]:
    return {
        "id": str(mid),
        "standard_inchi_key": "KEY" + str(mid),
        "canonical_smiles": smiles,
        "identifier": ident,
        "status": status,
        "is_parent": "t",
        "has_stereo": "f",
        "is_placeholder": "f",
        "parent_id": "\\N",
    }


COLS = ["id", "standard_inchi_key", "canonical_smiles", "identifier", "status",
        "is_parent", "has_stereo", "is_placeholder", "parent_id"]


def test_dump_header_order(tmp_path):
    cols = ["status", "identifier", "canonical_smiles", "id", "standard_inchi_key",
            "parent_id", "is_parent", "has_stereo", "is_placeholder"]
    p = tmp_path / "d.sql"
    p.write_text(_dump_text([_row(1, "CNP9999001.1", "CCO")], cols))
    r = mod.read_molecules(p)
    assert len(r.entries) == 1
    e = r.entries[0]
    got = (e.molecule_id, e.identifier, e.smiles, e.status)
    assert got == (1, "CNP9999001.1", "CCO", "APPROVED")
    assert e.inchi_key == "KEY1"
    assert e.is_parent is True and e.parent_id is None


def test_dump_null_and_escapes(tmp_path):
    rows = [_row(1, "\\N", "C/C=C\\\\C"), _row(2, "CNP9999002.1", "C\\tC")]
    p = tmp_path / "d.sql"
    p.write_text(_dump_text(rows, COLS))
    r = mod.read_molecules(p)
    assert r.entries[0].identifier is None
    assert r.entries[0].smiles == "C/C=C\\C"
    assert r.entries[1].smiles == "C\tC"
    assert mod.unescape_copy_field("\\N") is None
    assert mod.unescape_copy_field("a\\x41\\101") == "aAA"


def test_dump_all_statuses(tmp_path):
    rows = [_row(1, "CNP9999001.1", "CCO"), _row(2, "CNP9999002.1", "CCC", "REVOKED"),
            _row(3, "CNP9999003.1", "CCCC", "DRAFT")]
    p = tmp_path / "d.sql"
    p.write_text(_dump_text(rows, COLS))
    r = mod.read_molecules(p)
    assert len(r.entries) == 3
    assert r.status_counts == {"APPROVED": 1, "REVOKED": 1, "DRAFT": 1}


def test_dump_hash_covers_whole_file(tmp_path):
    p = tmp_path / "d.sql"
    p.write_text(_dump_text([_row(1, "CNP9999001.1", "CCO")], COLS))
    raw = p.read_bytes()
    r = mod.read_molecules(p)
    assert r.byte_count == len(raw)
    assert r.sha256 == hashlib.sha256(raw).hexdigest()
    limited = mod.read_molecules(p, limit=0)
    assert limited.sha256 == r.sha256 and limited.entries == []


def test_dump_collections(tmp_path):
    p = tmp_path / "d.sql"
    p.write_text(_dump_text([_row(1, "CNP9999001.1", "CCO")], COLS))
    r = mod.read_molecules(p)
    assert r.collections == {7: "Synthetic collection"}
    assert r.molecule_collections == {1: [7], 2: [7]}
    assert r.columns[0] == "id"


def test_damaged_clean_molecule():
    c = mod.check_structure("CNP9999001.1", "CCO", _key("CCO"))
    assert c.reasons == []
    assert c.formula == "C2H6O"
    assert c.carbon_count == 2
    assert c.heavy_atoms == 3
    assert c.over_120 is False


def test_damaged_unparseable():
    c = mod.check_structure("CNP9999001.1", "C1CC", "X")
    assert c.reasons == ["unparseable"]


def test_damaged_no_identifier():
    c = mod.check_structure(None, "CCO", _key("CCO"))
    assert c.reasons == ["no identifier"]


def test_damaged_counter_ion():
    smi = "CCCCCCCCCC(=O)[O-].[Na+]"
    c = mod.check_structure("CNP9999001.1", smi, _key(smi))
    assert "counter-ion" in c.reasons
    assert "multi-component" not in c.reasons


def test_damaged_multi_component():
    smi = "CCCCCCCCO.CCCCCCCCO"
    c = mod.check_structure("CNP9999001.1", smi, _key(smi))
    assert "multi-component" in c.reasons
    assert "counter-ion" not in c.reasons


def test_damaged_radical():
    c = mod.check_structure("CNP9999001.1", "[CH2]CC", _key("[CH2]CC"))
    assert c.reasons == ["radical"]


def test_damaged_key_mismatch():
    c = mod.check_structure("CNP9999001.1", "CCO", _key("CCC"))
    assert c.reasons == ["inchikey mismatch (constitution)"]
    ala = "C[C@H](N)C(=O)O"
    other = "C[C@@H](N)C(=O)O"
    c2 = mod.check_structure("CNP9999001.1", ala, _key(other))
    assert c2.reasons == ["inchikey mismatch (stereo layer)"]


def test_damaged_over_120_is_not_a_reason():
    smi = "C" * 121
    c = mod.check_structure("CNP9999001.1", smi, _key(smi))
    assert c.reasons == []
    assert c.over_120 is True
    assert c.heavy_atoms == 121


def test_damaged_charged_formula():
    smi = "C[N+](C)(C)C"
    c = mod.check_structure("CNP9999001.1", smi, _key(smi))
    assert c.formula == "C4H12N+"


def test_damaged_parallel_equals_serial():
    smis = ["CCO", "CCC", "[CH2]CC", "CCCCCCCCCC(=O)[O-].[Na+]", "C1CC", "c1ccccc1"]
    entries = [
        mod.DumpEntry(i, f"CNP999000{i}.1", _key(s) if Chem.MolFromSmiles(s) else "X", s,
                      "APPROVED", True, False, False, None)
        for i, s in enumerate(smis)
    ]
    assert mod.check_entries(entries, workers=2) == mod.check_entries(entries, workers=1)


def test_clean_row_columns():
    e = mod.DumpEntry(5, "CNP9999005.2", _key("CCO"), "OCC", "APPROVED", True, False, False, None)
    c = mod.check_structure(e.identifier, e.smiles, e.inchi_key)
    row = mod.clean_row(e, c)
    assert tuple(row) == mod.CLEAN_COLUMNS
    assert row["dump_smiles"] == "OCC"
    assert row["canonical_smiles"] == "CCO"
    assert row["inchi_key_block1"] == e.inchi_key[:14]
    assert row["over_120_heavy_atoms"] == "0"
    assert row["molecule_id"] == "5"


# ----------------------------------------------------------------------------------------------
# Plan 05: issue snapshot and list extraction (synthetic issue texts, textbook ids)

import csv  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402

TIER1 = "anhang_tier1_high_confidence.csv"
TIER2A = "anhang_tier2a_probable.csv"
LICHEN = "lichen_database_entries.csv"


def _csv_text(header: list[str], rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def _issue(number: int, body: str = "", state: str = "open", title: str = "t") -> dict:
    return {"number": number, "title": title, "state": state, "labels": [{"name": "x"}],
            "created_at": "2026-01-01T00:00:00Z", "closed_at": None, "body": body}


def _comment(cid: int, number: int, body: str) -> dict:
    return {"id": cid, "issue_url": f"https://api.github.com/repos/o/r/issues/{number}",
            "created_at": "2026-01-02T00:00:00Z", "body": body}


def _fake_fetcher(issues, comments):
    pages = {"issues": [issues[:2], issues[2:]], "comments": [comments]}

    def fetch(path: str) -> list:
        kind = "comments" if "/issues/comments" in path else "issues"
        page = int(path.rsplit("&page=", 1)[1]) - 1
        return pages[kind][page] if page < len(pages[kind]) else []

    return fetch


def make_snapshot(tmp_path, monkeypatch, issues, comments, files=None):
    files = dict(files or {})
    head = ["identifier"]
    files.setdefault(TIER1, _csv_text(head, []))
    files.setdefault(TIER2A, _csv_text(head, []))
    files.setdefault(LICHEN, _csv_text(
        ["identifier", "only_lichen_database", "ldb_metabolite", "schembl_triage"], []))
    pins = {n: (f"https://example.invalid/{n}", hashlib.md5(t.encode()).hexdigest())
            for n, t in files.items()}
    monkeypatch.setattr(mod, "ATTACHMENTS", pins)

    def download(url: str, dest) -> None:
        name = url.rsplit("/", 1)[1]
        Path(dest).write_text(files[name], encoding="utf-8")

    out = tmp_path / "snap"
    mod.fetch_snapshot(out, fetcher=_fake_fetcher(issues, comments), downloader=download)
    return mod.load_snapshot(out)


A, B, C, D = "CNP9999001.1", "CNP9999002.1", "CNP9999003.1", "CNP9999004.1"


def test_lists_body_only(tmp_path, monkeypatch):
    snap = make_snapshot(tmp_path, monkeypatch,
                         [_issue(878, f"x {A} y {B}"), _issue(1)],
                         [_comment(1, 878, f"{C} {A}")])
    ex = mod.extract_lists(snap)["878"]
    assert ex.ids == [A, B]
    assert ex.mentioned_elsewhere == 1


def test_lists_body_and_comments(tmp_path, monkeypatch):
    snap = make_snapshot(tmp_path, monkeypatch,
                         [_issue(428, f"{A}"), _issue(1)],
                         [_comment(1, 428, f"{B} {A}"), _comment(2, 428, f"{C}")])
    ex = mod.extract_lists(snap)["428"]
    assert ex.ids == [A, B, C]
    assert ex.mentioned_elsewhere == 0


def test_lists_named_comments_only(tmp_path, monkeypatch):
    snap = make_snapshot(tmp_path, monkeypatch,
                         [_issue(759, f"{D}"), _issue(1)],
                         [_comment(7458310578, 759, f"{A}"), _comment(5, 759, f"{B}"),
                          _comment(7458310959, 759, f"{C}")])
    ex = mod.extract_lists(snap)["759"]
    assert ex.ids == [A, C]
    assert ex.mentioned_elsewhere == 2


def test_lists_id_regex(tmp_path, monkeypatch):
    snap = make_snapshot(tmp_path, monkeypatch,
                         [_issue(880, "CNP9999002 and CNP123.0 and CNP9999001.12"), _issue(1)], [])
    assert mod.extract_lists(snap)["880"].ids == ["CNP9999001.12"]


def test_lists_tier_files(tmp_path, monkeypatch):
    files = {TIER1: _csv_text(["identifier", "x"], [[A, "1"], [B, "2"]]),
             TIER2A: _csv_text(["identifier"], [[C]])}
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(1)], [], files)
    lists = mod.extract_lists(snap)
    assert lists["881-tier1"].ids == [A, B]
    assert lists["881-tier2a"].ids == [C]
    bad = {TIER1: _csv_text(["name"], [[A]])}
    snap2 = make_snapshot(tmp_path / "b", monkeypatch, [_issue(1)], [], bad)
    with pytest.raises(mod.RemovalError):
        mod.extract_lists(snap2)


def test_lichen_selection(tmp_path, monkeypatch):
    head = ["identifier", "only_lichen_database", "ldb_metabolite", "schembl_triage"]
    rows = [[A, "True", "", "tier1"], [B, "True", "", "keep"],
            [C, "True", "yes", "tier1"], [D, "False", "", "tier1"]]
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(1)], [], {LICHEN: _csv_text(head, rows)})
    assert mod.extract_lists(snap)["882"].ids == [A]
    assert mod.extract_lichen_kept(snap) == [B]


def test_lists_attachment_md5(tmp_path, monkeypatch):
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(1)], [])
    pins = dict(mod.ATTACHMENTS)
    pins[TIER1] = (pins[TIER1][0], "0" * 32)
    monkeypatch.setattr(mod, "ATTACHMENTS", pins)
    with pytest.raises(mod.RemovalError):
        mod.extract_lists(snap)
    with pytest.raises(mod.RemovalError):
        mod.load_snapshot(snap.directory)


def test_snapshot_writes_manifest(tmp_path, monkeypatch):
    pr = {**_issue(3, f"{A}"), "pull_request": {"url": "u"}}
    issues = [_issue(878, f"{A}"), _issue(5, "none"), pr]
    make_snapshot(tmp_path, monkeypatch, issues, [_comment(9, 878, f"{B}")])
    out = tmp_path / "snap"
    saved = json.loads((out / "issues.json").read_text())
    assert [i["number"] for i in saved] == [5, 878]  # sorted, pull request dropped
    comments = json.loads((out / "comments.json").read_text())
    assert comments[0]["issue_number"] == 878 and comments[0]["id"] == 9
    meta = json.loads((out / "snapshot.json").read_text())
    assert meta["snapshot_utc"].endswith("Z")
    assert meta["issues_sha256"] == hashlib.sha256((out / "issues.json").read_bytes()).hexdigest()
    assert meta["comments_sha256"] == hashlib.sha256(
        (out / "comments.json").read_bytes()).hexdigest()
    assert set(meta["attachments_md5"]) == {TIER1, TIER2A, LICHEN}
    assert meta["lists"]["878"]["comment_ids"] == []  # body-only list
    assert meta["lists"]["878"]["body_sha256"] == hashlib.sha256(A.encode()).hexdigest()
    assert (out / "attachments" / TIER1).is_file()
    with pytest.raises(mod.RemovalError):
        mod.fetch_snapshot(out, fetcher=_fake_fetcher([], []), downloader=lambda u, d: None)


def test_lists_unclassified_issue(tmp_path, monkeypatch):
    issues = [_issue(878, f"{A}"), _issue(99999, f"{B} {C}"), _issue(1)]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [_comment(1, 99999, f"{D}")])
    assert mod.unclassified_issues(snap) == [(99999, "t", 3)]
