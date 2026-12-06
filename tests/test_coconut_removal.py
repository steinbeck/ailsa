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


def _dump_text(rows: list[dict[str, str]], cols: list[str], extra: str = "") -> str:
    out = [
        *([extra] if extra else []),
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
    # byte escapes are UTF-8 bytes, not code points
    assert mod.unescape_copy_field("caf\\303\\251") == "café"
    assert mod.unescape_copy_field("\\xc3\\xa9\\tü") == "é\tü"
    with pytest.raises(mod.RemovalError):
        mod.unescape_copy_field("\\xff")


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
    assert "molecule_organism" not in r.tables_seen and r.has_evidence(1) is False


EVIDENCE_BLOCKS = "\n".join([
    "COPY public.molecule_organism (id, organism_id, molecule_id, citation_ids) FROM stdin;",
    "1\t10\t2\t[500]",
    "2\t10\t3\t[]",
    "3\t11\t5\t[999]",
    "4\t12\t9\t[500,501]",
    "5\t12\t6\t\\N",
    "\\.",
    "",
    "COPY public.citations (id, doi) FROM stdin;",
    "500\t10.1000/x",
    "501\t\\N",
    "\\.",
    "",
])


def test_dump_evidence_tables(tmp_path):
    p = tmp_path / "d.sql"
    p.write_text(_dump_text([_row(1, "CNP9999001.1", "CCO")], COLS, EVIDENCE_BLOCKS))
    r = mod.read_molecules(p)
    assert {"molecule_organism", "citations"} <= r.tables_seen
    assert r.organism_molecules == {2, 3, 5, 9, 6}
    assert r.organism_citations == {2: {500}, 5: {999}, 9: {500, 501}}
    assert r.citation_ids == {500, 501}
    # organism with a citation present in the dump; [] and a dangling citation id are not
    assert [m for m in (2, 3, 5, 6, 9) if r.has_evidence(m)] == [2, 9]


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


def test_damaged_empty_keys_never_match(monkeypatch):
    c = mod.check_structure("CNP9999001.1", "CCO", "")
    assert c.reasons == ["inchikey mismatch (constitution)"]
    # InChI generation failing ("" key) with an empty stored key is no match either
    monkeypatch.setattr(Chem, "MolToInchiKey", lambda mol: "")
    c2 = mod.check_structure("CNP9999001.1", "CCO", "")
    assert c2.reasons == ["inchikey mismatch (constitution)"]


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


NAMED_759 = (7458310578, 7458310959)


def _complete(issues, comments):
    """Add every list issue and the two named #759 comments that a test leaves out (empty)."""
    have = {i["number"] for i in issues}
    issues = list(issues)
    for number in dict.fromkeys(r["issue"] for r in mod.LIST_RULES.values()):
        if number not in have:
            issues.append(_issue(number))
    have_c = {c["id"] for c in comments}
    comments = list(comments) + [_comment(n, 759, "") for n in NAMED_759 if n not in have_c]
    return issues, comments


def make_snapshot(tmp_path, monkeypatch, issues, comments, files=None, complete=True):
    if complete:
        issues, comments = _complete(issues, comments)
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
    text = "CNP9999002 and CNP123.0 and CNP9999001.12 and CNP99990031 and CNP9999002.0"
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(880, text), _issue(1)], [])
    # a bare id means its ".0" parent; 8 digits are no id
    assert mod.extract_lists(snap)["880"].ids == ["CNP9999002.0", "CNP9999001.12"]


def test_guard_sees_bare_ids(tmp_path, monkeypatch):
    issues = [_issue(99998, "please check CNP9999005 and CNP9999006"), _issue(1)]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [])
    assert mod.unclassified_issues(snap) == [(99998, "t", 2)]
    for n in (51, 483, 527, 720):
        assert mod.ISSUE_CLASSES[n] == "other"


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
    make_snapshot(tmp_path, monkeypatch, issues, [_comment(9, 878, f"{B}")], complete=False)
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


def test_lists_missing_issue_stops(tmp_path, monkeypatch):
    issues = [_issue(n) for n in (878, 880, 428, 759, 882, 354)]  # 881 missing
    snap = make_snapshot(tmp_path, monkeypatch, issues,
                         [_comment(n, 759, "") for n in NAMED_759], complete=False)
    with pytest.raises(mod.RemovalError, match="issue #881 is not in the snapshot"):
        mod.extract_lists(snap)


def test_lists_missing_named_comment_stops(tmp_path, monkeypatch):
    issues = [_issue(n) for n in (878, 880, 428, 759, 881, 882, 354)]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [_comment(7458310578, 759, f"{A}")],
                         complete=False)
    with pytest.raises(mod.RemovalError, match=r"\[7458310959\]"):
        mod.extract_lists(snap)


def test_snapshot_dedups_shifted_pages(tmp_path, monkeypatch):
    issues = [_issue(878, f"{A}"), _issue(880), _issue(880), _issue(5)]  # 880 twice
    for i in issues:  # page 1 ends and page 2 starts with the same issue
        i["id"] = 1000 + i["number"]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [], complete=False)
    numbers = [i["number"] for i in snap.issues]
    assert numbers.count(880) == 1 and numbers == sorted(numbers)


def test_lists_unclassified_issue(tmp_path, monkeypatch):
    issues = [_issue(878, f"{A}"), _issue(99999, f"{B} {C}"), _issue(1)]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [_comment(1, 99999, f"{D}")])
    assert mod.unclassified_issues(snap) == [(99999, "t", 3)]


# ----------------------------------------------------------------------------------------------
# Plan 05: expansion, dispositions, build outputs

import gzip  # noqa: E402

from ailsa.database import coconut_replace as cr  # noqa: E402

ALA_L, ALA_D, ALA_FLAT = "C[C@H](N)C(=O)O", "C[C@@H](N)C(=O)O", "CC(N)C(=O)O"
LAC_L, LAC_D, LAC_FLAT = "C[C@H](O)C(=O)O", "C[C@@H](O)C(=O)O", "CC(O)C(=O)O"
BUT_R, BUT_S = "C[C@H](O)CC", "C[C@@H](O)CC"
SALT = "CCCCCCCCCC(=O)[O-].[Na+]"


def cid(n: int) -> str:
    return f"CNP99990{n:02d}.1"


ABSENT = "CNP9999099.1"

# (molecule id, smiles, status, stored key override, identifier override)
SCENARIO = [
    (1, ALA_L, "APPROVED", None, None),
    (2, SALT, "APPROVED", None, None),
    (3, ALA_FLAT, "APPROVED", None, None),
    (4, ALA_D, "REVOKED", None, None),
    (5, "CCO", "APPROVED", None, None),
    (6, "CCCC", "REVOKED", None, None),
    (7, "CCCCC", "DRAFT", None, None),
    (8, "CCCCCC", "APPROVED", None, None),
    (9, BUT_R, "APPROVED", None, None),
    (10, BUT_S, "APPROVED", None, None),
    (11, LAC_L, "APPROVED", _key(LAC_D), None),
    (12, LAC_D, "APPROVED", None, None),
    (13, LAC_FLAT, "APPROVED", None, None),
    (14, ALA_D, "APPROVED", None, None),
    (15, "CCCCCCO", "APPROVED", None, "\\N"),
]


def scenario_dump(tmp_path) -> Path:
    rows = []
    for mid, smi, status, key, ident in SCENARIO:
        r = _row(mid, ident or cid(mid), smi, status)
        r["standard_inchi_key"] = key or _key(smi)
        rows.append(r)
    p = tmp_path / "dump.sql"
    p.write_text(_dump_text(rows, COLS))
    return p


def scenario_snapshot(tmp_path, monkeypatch):
    issues = [_issue(878, f"flag {cid(1)}"), _issue(880, f"{cid(6)} {ABSENT}"),
              _issue(428, f"{cid(7)}")]
    files = {
        TIER1: _csv_text(["identifier"], [[cid(10)]]),
        LICHEN: _csv_text(["identifier", "only_lichen_database", "ldb_metabolite",
                           "schembl_triage"],
                          [[cid(8), "True", "", "keep"], [cid(9), "True", "", "keep"]]),
    }
    return make_snapshot(tmp_path, monkeypatch, issues, [], files)


def scenario_result(tmp_path, monkeypatch):
    dump = mod.read_molecules(scenario_dump(tmp_path))
    snap = scenario_snapshot(tmp_path, monkeypatch)
    checks = mod.check_entries(dump.entries)
    lists = mod.extract_lists(snap)
    res = mod.build_removal(dump, checks, lists, mod.extract_lichen_kept(snap))
    return dump, res


def _rows_of(res, **match):
    return [r for r in res.removed_rows if all(r[k] == v for k, v in match.items())]


def _db_removed(tmp_path, res, tag="a"):
    """The rows the DB import stores (read back through coconut_replace)."""
    path = tmp_path / f"removed-{tag}.tsv.gz"
    mod._write_tsv(path, mod.REMOVED_COLUMNS, res.removed_rows)
    return cr.read_removed_table(path)


def test_expansion_adds_siblings():
    got = mod.expand_by_constitution([1], {"B1": [1, 2, 3], "B2": [4]})
    assert got == {1: False, 2: True, 3: True}


def test_expansion_siblings_in_build(tmp_path, monkeypatch):
    _dump, res = scenario_result(tmp_path, monkeypatch)
    rows = _rows_of(res, issue="878")
    assert {r["coconut_id"]: (r["via_constitution"], r["disposition"]) for r in rows} == {
        cid(1): ("0", "removed"),
        cid(3): ("1", mod.DISP_SIBLING_CONFLICT),
        cid(14): ("1", mod.DISP_SIBLING_CONFLICT),
    }  # revoked sibling (4) is not added


def test_sibling_conflicts_listed_with_own_reason(tmp_path, monkeypatch):
    _dump, res = scenario_result(tmp_path, monkeypatch)
    sib = _rows_of(res, issue="878", coconut_id=cid(3))[0]
    flagged = _rows_of(res, issue="878", coconut_id=cid(1))[0]
    assert sib["reason"] != flagged["reason"]
    assert sib["reason"] == (
        "constitution sibling of an entry flagged for: "
        f"{mod.LIST_RULES['878']['reason']}; not itself on the list")
    c = res.counts["lists"]["878"]
    assert (c["entries_after_expansion"], c["sibling_conflicts"], c["siblings_kept_evidence"],
            c["entries_removed"]) == (3, 2, 0, 3)
    assert res.counts["sibling_policy"] == "remove-all"
    # both dispositions are removals for the DB table
    assert {r[0] for r in _db_removed(tmp_path, res)} >= {cid(1), cid(3), cid(14)}


def test_sibling_882_reason_names_the_failed_criterion(tmp_path, monkeypatch):
    rows = []
    for mid, smi in ((1, LAC_L), (2, LAC_D), (3, LAC_FLAT)):
        r = _row(mid, cid(mid), smi)
        r["standard_inchi_key"] = _key(smi)
        rows.append(r)
    p = tmp_path / "d.sql"
    p.write_text(_dump_text(rows, COLS))
    head = ["identifier", "only_lichen_database", "ldb_metabolite", "schembl_triage"]
    lichen_csv = _csv_text(head, [[cid(1), "True", "", "tier1"], [cid(2), "False", "", ""]])
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(1)], [], {LICHEN: lichen_csv})
    dump = mod.read_molecules(p)
    lichen = {r["identifier"]: r for r in mod._read_csv(snap, LICHEN, mod._LICHEN_COLUMNS)}
    res = mod.build_removal(dump, mod.check_entries(dump.entries), mod.extract_lists(snap),
                            mod.extract_lichen_kept(snap), lichen=lichen)
    reasons = {r["coconut_id"]: r["reason"] for r in _rows_of(res, issue="882")}
    assert reasons[cid(1)] == mod.LIST_RULES["882"]["reason"]
    assert reasons[cid(2)].endswith("not itself on the list (also in other COCONUT collections)")
    assert reasons[cid(3)].endswith("(not in the Lichen Database collection)")
    assert res.counts["lists"]["882"]["sibling_conflicts"] == 2


# keep-evidenced scenario: (molecule id, smiles, stored key override)
EVIDENCE_SCENARIO = [
    (1, LAC_L, None),          # flagged by 878
    (2, LAC_D, None),          # sibling, organism with a citation -> kept
    (3, LAC_FLAT, None),       # sibling, organism without citation -> removed
    (4, ALA_L, None),          # flagged by 880
    (5, ALA_D, None),          # sibling, citation id not in the dump -> removed
    (6, "CCO", None),          # clean
    (8, BUT_S, None),          # flagged by 428
    (9, BUT_R, _key(BUT_S)),   # sibling with evidence, but damaged (stereo-layer mismatch)
]


def evidence_result(tmp_path, monkeypatch, policy):
    rows = []
    for mid, smi, key in EVIDENCE_SCENARIO:
        r = _row(mid, cid(mid), smi)
        r["standard_inchi_key"] = key or _key(smi)
        rows.append(r)
    p = tmp_path / "d.sql"
    p.write_text(_dump_text(rows, COLS, EVIDENCE_BLOCKS))
    issues = [_issue(878, cid(1)), _issue(880, cid(4)), _issue(428, cid(8))]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [])
    dump = mod.read_molecules(p)
    res = mod.build_removal(dump, mod.check_entries(dump.entries), mod.extract_lists(snap),
                            mod.extract_lichen_kept(snap), sibling_policy=policy)
    return dump, res


def test_keep_evidenced_keeps_siblings_with_own_evidence(tmp_path, monkeypatch):
    _dump, res = evidence_result(tmp_path, monkeypatch, "keep-evidenced")
    disp = {(r["issue"], r["coconut_id"]): r["disposition"] for r in res.removed_rows}
    assert disp[("878", cid(2))] == mod.DISP_SIBLING_KEPT
    assert disp[("878", cid(3))] == mod.DISP_SIBLING_CONFLICT
    assert disp[("880", cid(5))] == mod.DISP_SIBLING_CONFLICT
    assert disp[("428", cid(9))] == mod.DISP_SIBLING_KEPT_CONFLICT  # removed as damaged
    kept_row = _rows_of(res, issue="878", coconut_id=cid(2))[0]
    assert "own natural-origin evidence" in kept_row["reason"]
    clean = {r["identifier"] for r in res.clean_rows}
    assert clean == {cid(2), cid(6)}
    c = res.counts
    assert c["sibling_policy"] == "keep-evidenced"
    assert c["evidence"] == {"approved_with_organism": 5,
                             "approved_with_organism_and_citation": 2}
    assert c["siblings"] == {"conflict_entries_removed": 2, "kept_for_evidence": 1,
                             "kept_for_evidence_but_removed_otherwise": 1}
    l878 = c["lists"]["878"]
    assert (l878["sibling_conflicts"], l878["siblings_kept_evidence"],
            l878["entries_removed"]) == (1, 1, 2)
    # kept rows are not removals: the DB table never sees cid(2)
    assert cid(2) not in {r[0] for r in _db_removed(tmp_path, res)}
    assert {cid(3), cid(5), cid(9)} <= {r[0] for r in _db_removed(tmp_path, res, "b")}


def test_remove_all_removes_every_sibling(tmp_path, monkeypatch):
    _dump, res = evidence_result(tmp_path, monkeypatch, "remove-all")
    sib = {r["coconut_id"]: r["disposition"] for r in res.removed_rows
           if r["via_constitution"] == "1"}
    assert sib == {cid(n): mod.DISP_SIBLING_CONFLICT for n in (2, 3, 5, 9)}
    assert {r["identifier"] for r in res.clean_rows} == {cid(6)}
    assert res.counts["siblings"]["kept_for_evidence"] == 0


def test_keep_evidenced_needs_evidence_tables(tmp_path, monkeypatch):
    dump = mod.read_molecules(scenario_dump(tmp_path))
    snap = scenario_snapshot(tmp_path, monkeypatch)
    with pytest.raises(mod.RemovalError, match="molecule_organism"):
        mod.build_removal(dump, mod.check_entries(dump.entries), mod.extract_lists(snap),
                          mod.extract_lichen_kept(snap), sibling_policy="keep-evidenced")
    with pytest.raises(mod.RemovalError, match="unknown sibling policy"):
        mod.build_removal(dump, [], {}, [], sibling_policy="keep-some")


def test_expansion_ignores_revoked(tmp_path, monkeypatch):
    _dump, res = scenario_result(tmp_path, monkeypatch)
    assert [r["disposition"] for r in _rows_of(res, coconut_id=cid(6))] == ["revoked in dump"]
    assert [r["disposition"] for r in _rows_of(res, coconut_id=ABSENT)] == ["not in dump"]
    assert [r["disposition"] for r in _rows_of(res, coconut_id=cid(7))] == ["draft in dump"]
    assert _rows_of(res, coconut_id=cid(4)) == []


def test_expansion_kept_conflict(tmp_path, monkeypatch):
    _dump, res = scenario_result(tmp_path, monkeypatch)
    assert [r["disposition"] for r in _rows_of(res, coconut_id=cid(8))] == ["checked and kept"]
    nine = {r["disposition"] for r in _rows_of(res, coconut_id=cid(9))}
    assert nine == {"checked and kept, removed by another list", mod.DISP_SIBLING_CONFLICT}
    clean_ids = {r["identifier"] for r in res.clean_rows}
    assert cid(8) in clean_ids and cid(9) not in clean_ids
    assert res.counts["kept"]["conflicts"] == 1


def test_kept_salt_entry_is_a_conflict(tmp_path, monkeypatch):
    """A 'checked and kept' entry the structure check removes is not listed as kept (CR-02)."""
    dump = mod.read_molecules(scenario_dump(tmp_path))
    head = ["identifier", "only_lichen_database", "ldb_metabolite", "schembl_triage"]
    files = {LICHEN: _csv_text(head, [[cid(2), "True", "", "keep"],
                                      [cid(8), "True", "", "keep"]])}
    snap = make_snapshot(tmp_path, monkeypatch, [_issue(1)], [], files)
    res = mod.build_removal(dump, mod.check_entries(dump.entries), mod.extract_lists(snap),
                            mod.extract_lichen_kept(snap))
    salt = {r["issue"]: r["disposition"] for r in _rows_of(res, coconut_id=cid(2))}
    assert salt == {"882": "checked and kept, removed by the structure check",
                    "structure-check": "removed"}
    assert [r["disposition"] for r in _rows_of(res, coconut_id=cid(8))] == ["checked and kept"]
    assert res.counts["kept"]["conflicts"] == 1
    assert res.counts["kept"]["conflicts_structure_check"] == 1
    clean = {r["identifier"] for r in res.clean_rows}
    assert cid(2) not in clean and cid(8) in clean
    # the kept row is documentation only; the DB table stores the damage row
    assert [r[4] for r in _db_removed(tmp_path, res) if r[0] == cid(2)] == ["structure-check"]


def test_expansion_damage_entry_level(tmp_path, monkeypatch):
    _dump, res = scenario_result(tmp_path, monkeypatch)
    rows = _rows_of(res, coconut_id=cid(11))
    assert [(r["issue"], r["reason"], r["via_constitution"]) for r in rows] == [
        ("structure-check", "inchikey mismatch (stereo layer)", "0")]
    assert rows[0]["source_list"].startswith("structure check (RDKit ")
    clean_ids = {r["identifier"] for r in res.clean_rows}
    assert {cid(12), cid(13)} <= clean_ids and cid(11) not in clean_ids
    no_ident = _rows_of(res, issue="structure-check", reason="no identifier")
    assert [r["coconut_id"] for r in no_ident] == ["(no identifier) molecule.id=15"]


def test_build_accounting_in_result(tmp_path, monkeypatch):
    dump, res = scenario_result(tmp_path, monkeypatch)
    approved = dump.status_counts["APPROVED"]
    removed_ids = {r["molecule_id"] for r in res.removed_rows
                   if r["disposition"] in mod.REMOVAL_DISPOSITIONS}
    assert len(res.clean_rows) + len(removed_ids) == approved == 12
    c = res.counts
    assert c["lists"]["878"]["entries_after_expansion"] == 3
    assert c["lists"]["880"]["revoked_in_dump"] == 1 and c["lists"]["880"]["not_in_dump"] == 1
    assert c["lists"]["428"]["draft_in_dump"] == 1
    assert c["union_entries"] == 5 and c["union_constitutions"] == 2
    assert c["removed"] == {"flagged": 5, "damaged_only": 3, "total": 8}
    assert c["clean"]["entries"] == 4
    assert c["damaged"]["per_reason"]["counter-ion"] == 1
    assert c["damaged"]["entries"] == 3
    assert c["damaged"]["per_collection"] == {"Synthetic collection": 1}


def test_criteria_patterns():
    assert mod._criteria_one("c1ccc2c(c1)-c1cccc3cccc-2c13") == (False, True)
    assert mod._criteria_one("c1ccc2ccccc2c1") == (False, False)
    assert mod._criteria_one("CF") == (True, False)
    assert mod._criteria_one("[Fe]") == (False, False)


def _build(tmp_path, monkeypatch, name="out", pinned=False, **kw):
    dump = tmp_path / "dump.sql"
    if not dump.exists():
        scenario_dump(tmp_path)
        scenario_snapshot(tmp_path, monkeypatch)
    out = tmp_path / name
    args = ["build", "--dump", str(dump), "--snapshot-dir", str(tmp_path / "snap"),
            "--out-dir", str(out)]
    if not pinned:
        args.append("--allow-other-dump")  # the synthetic dump is not the pinned release
    for k, v in kw.items():
        args += [f"--{k.replace('_', '-')}", str(v)]
    return mod.main(args), out


def _read_tsv(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    header = lines[0].split("\t")
    return header, [line.split("\t") for line in lines[1:] if line]


OUTPUTS = ["coconut-removed-entries.tsv.gz", "coconut-clean.tsv.gz",
           "coconut-status-lookup.tsv.gz", "counts.json", "counts.md", "manifest.json",
           "db-provenance.json"]


def test_build_outputs_and_accounting(tmp_path, monkeypatch):
    rc, out = _build(tmp_path, monkeypatch)
    assert rc == 0
    assert sorted(p.name for p in out.iterdir()) == sorted(OUTPUTS)
    _, clean = _read_tsv(out / "coconut-clean.tsv.gz")
    _, removed = _read_tsv(out / "coconut-removed-entries.tsv.gz")
    _, status = _read_tsv(out / "coconut-status-lookup.tsv.gz")
    assert len(status) == len(SCENARIO)
    removed_approved = {r[1] for r in removed if r[8] in mod.REMOVAL_DISPOSITIONS}
    assert len(clean) + len(removed_approved) == 12
    counts = json.loads((out / "counts.json").read_text())
    assert counts["dump_status_counts"] == {"APPROVED": 12, "REVOKED": 2, "DRAFT": 1}
    assert counts["clean"]["entries"] == len(clean)
    md = (out / "counts.md").read_text()
    assert "878" in md and "CNP99990" not in md


def test_build_header_contract(tmp_path, monkeypatch):
    _rc, out = _build(tmp_path, monkeypatch)
    assert tuple(_read_tsv(out / "coconut-clean.tsv.gz")[0]) == cr.CLEAN_COLUMNS
    assert tuple(_read_tsv(out / "coconut-removed-entries.tsv.gz")[0]) == cr.REMOVED_COLUMNS
    assert tuple(_read_tsv(out / "coconut-status-lookup.tsv.gz")[0]) == mod.STATUS_COLUMNS
    assert mod.REMOVED_COLUMNS == cr.REMOVED_COLUMNS and mod.CLEAN_COLUMNS == cr.CLEAN_COLUMNS
    # the DB replacement reads both tables back
    assert len(cr.read_clean_table(out / "coconut-clean.tsv.gz")) == 4
    assert cr.read_removed_table(out / "coconut-removed-entries.tsv.gz")


def test_build_provenance_keys(tmp_path, monkeypatch):
    _rc, out = _build(tmp_path, monkeypatch)
    prov = json.loads((out / "db-provenance.json").read_text())
    assert sorted(prov) == sorted([
        "coconut_release", "coconut_dump_url", "coconut_dump_sha256", "coconut_dump_bytes",
        "coconut_entries_approved", "coconut_entries_removed", "coconut_entries_removed_flagged",
        "coconut_entries_removed_damaged", "coconut_entries_in_db",
        "coconut_removal_list_sha256", "coconut_removal_snapshot_utc",
        "coconut_removal_sibling_policy", "coconut_rdkit_version", "coconut_structure_source"])
    assert prov["coconut_removal_sibling_policy"] == "remove-all"
    assert all(isinstance(v, str) for v in prov.values())
    removed_sha = hashlib.sha256((out / "coconut-removed-entries.tsv.gz").read_bytes())
    assert prov["coconut_removal_list_sha256"] == removed_sha.hexdigest()
    assert prov["coconut_entries_removed_flagged"] == "5"
    assert prov["coconut_entries_removed_damaged"] == "3"
    assert prov["coconut_entries_removed"] == "8" and prov["coconut_entries_in_db"] == "4"


def test_build_reproducible(tmp_path, monkeypatch):
    _rc, a = _build(tmp_path, monkeypatch, "a")
    _rc, b = _build(tmp_path, monkeypatch, "b")
    for name in OUTPUTS:
        if name == "manifest.json":
            continue
        assert (a / name).read_bytes() == (b / name).read_bytes(), name
    ma = json.loads((a / "manifest.json").read_text())
    mb = json.loads((b / "manifest.json").read_text())
    for m in (ma, mb):
        m.pop("started_utc")
        m.pop("finished_utc")
    assert ma == mb


def test_build_expect_sha256_mismatch(tmp_path, monkeypatch):
    rc, out = _build(tmp_path, monkeypatch, expect_dump_sha256="0" * 64)
    assert rc == 1
    assert not (out / "coconut-removed-entries.tsv.gz").exists()
    assert not (out / "coconut-clean.tsv.gz").exists()


def test_build_requires_the_pinned_dump_by_default(tmp_path, monkeypatch, capsys):
    rc, out = _build(tmp_path, monkeypatch, "pinned", pinned=True)
    assert rc == 1
    assert "pinned release" in capsys.readouterr().err
    assert not out.exists()
    # an explicit expectation that matches, or a smoke run, needs no --allow-other-dump
    real = hashlib.sha256((tmp_path / "dump.sql").read_bytes()).hexdigest()
    rc, out = _build(tmp_path, monkeypatch, "explicit", pinned=True, expect_dump_sha256=real)
    assert rc == 0
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["dump"]["checked_sha256"] == real
    assert manifest["dump"]["allow_other_dump"] is False
    rc, _out = _build(tmp_path, monkeypatch, "smoke", pinned=True, limit_molecules=100)
    assert rc == 0


def test_build_pinned_dump_size_checked_before_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(mod, "read_molecules",
                        lambda *a, **k: pytest.fail("dump read despite a wrong size"))
    scenario_dump(tmp_path)
    with pytest.raises(mod.RemovalError, match="bytes"):
        mod.run_build(tmp_path / "dump.sql", tmp_path / "snap", tmp_path / "out")


def test_build_unclassified_issue_stops(tmp_path, monkeypatch, capsys):
    dump = scenario_dump(tmp_path)
    issues = [_issue(878, cid(1)), _issue(77777, f"{cid(2)} {cid(3)}")]
    snap = make_snapshot(tmp_path, monkeypatch, issues, [])
    out = tmp_path / "out"
    rc = mod.main(["build", "--dump", str(dump), "--snapshot-dir", str(snap.directory),
                   "--out-dir", str(out), "--allow-other-dump"])
    assert rc == 1
    assert "77777" in capsys.readouterr().err
    assert not out.exists()


def test_build_cli_sibling_policy(tmp_path, monkeypatch, capsys):
    rc, out = _build(tmp_path, monkeypatch, "kept", sibling_policy="keep-evidenced")
    assert rc == 1  # the scenario dump has no organism/citation blocks
    assert "molecule_organism" in capsys.readouterr().err
    assert not out.exists()
    with pytest.raises(SystemExit):
        _build(tmp_path, monkeypatch, "bad", sibling_policy="keep-some")
    rc, out = _build(tmp_path, monkeypatch, "default")
    assert rc == 0
    assert json.loads((out / "manifest.json").read_text())["sibling_policy"] == "remove-all"
    assert "Sibling policy: remove-all" in (out / "counts.md").read_text()


def test_build_refuses_existing_out_dir(tmp_path, monkeypatch):
    _rc, out = _build(tmp_path, monkeypatch)
    assert mod.main(["build", "--dump", str(tmp_path / "dump.sql"),
                     "--snapshot-dir", str(tmp_path / "snap"), "--out-dir", str(out),
                     "--allow-other-dump"]) == 1


def test_build_reads_no_truth():
    text = SCRIPT.read_text()
    for word in ("truth", "benchmark-grading", "grade_blind"):
        assert word not in text
