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
