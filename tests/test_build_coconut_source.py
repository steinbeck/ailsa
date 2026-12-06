"""Tests for the `source` subcommand of scripts/build_coconut_removal_list.py (synthetic data)."""
from __future__ import annotations

import gzip
import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("rdkit")
from rdkit import Chem  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m  # dataclasses and pickling (pool workers) need this
    spec.loader.exec_module(m)
    return m


mod = _load("coconut_source_under_test", ROOT / "scripts" / "build_coconut_removal_list.py")
sdf_mod = _load("shift_sdf_under_test", ROOT / "scripts" / "build_shift_sdf.py")

ROWS = [
    ("CNP9999001.1", "CCO"),
    ("CNP9999002.1", "C[C@H](N)C(=O)O"),
    ("CNP9999003.1", "C/C=C/C"),
]


def _clean_table(path: Path, rows=ROWS) -> Path:
    with gzip.open(path, "wt") as fh:
        fh.write("\t".join(mod.CLEAN_COLUMNS) + "\n")
        for i, (ident, smi) in enumerate(rows, 1):
            m = Chem.MolFromSmiles(smi)
            key = Chem.MolToInchiKey(m)
            values = {
                "identifier": ident, "molecule_id": str(i), "dump_smiles": smi,
                "canonical_smiles": Chem.MolToSmiles(m), "inchi_key": key,
                "inchi_key_block1": key[:14], "formula": "X", "carbon_count": "1",
                "heavy_atoms": str(m.GetNumHeavyAtoms()), "over_120_heavy_atoms": "0",
            }
            fh.write("\t".join(values[c] for c in mod.CLEAN_COLUMNS) + "\n")
    return path


def _key(smi: str) -> str:
    return Chem.MolToInchiKey(Chem.MolFromSmiles(smi))


def test_source_order_and_alignment(tmp_path):
    clean = _clean_table(tmp_path / "clean.tsv.gz")
    smi, sdf = tmp_path / "a.smi", tmp_path / "a.sdf"
    mod.write_source(clean, smi, sdf)
    assert smi.read_text().splitlines() == [f"{s} {i}" for i, s in ROWS]
    recs = list(sdf_mod.iter_source(str(sdf)))
    assert [r[1] for r in recs] == [i for i, _ in ROWS]
    text = sdf.read_text()
    assert text.count("$$$$") == 3
    for _ident, s in ROWS:
        assert f"> <DUMP_SMILES>\n{s}\n" in text
        assert f"> <DUMP_INCHIKEY>\n{_key(s)}\n" in text


def test_source_stereo_loss_counted(tmp_path, monkeypatch):
    def no_stereo(mol, identifier):
        m = Chem.Mol(mol)
        Chem.RemoveStereochemistry(m)
        lines = Chem.MolToMolBlock(m).split("\n")
        lines[0] = identifier
        return "\n".join(lines)

    monkeypatch.setattr(mod, "_molblock_for", no_stereo)
    clean = _clean_table(tmp_path / "clean.tsv.gz", ROWS[1:2])
    report = mod.write_source(clean, tmp_path / "a.smi", tmp_path / "a.sdf")
    assert report["stereo_fragile"] == 1
    assert f"> <DUMP_INCHIKEY>\n{_key(ROWS[1][1])}\n" in (tmp_path / "a.sdf").read_text()


def test_source_first_block_mismatch_is_error(tmp_path, monkeypatch):
    def other(mol, identifier):
        lines = Chem.MolToMolBlock(Chem.MolFromSmiles("CCC")).split("\n")
        lines[0] = identifier
        return "\n".join(lines)

    monkeypatch.setattr(mod, "_molblock_for", other)
    clean = _clean_table(tmp_path / "clean.tsv.gz", [("CNP9999004.1", "CCN")])
    with pytest.raises(mod.RemovalError):
        mod.write_source(clean, tmp_path / "a.smi", tmp_path / "a.sdf")
    argv = ["source", "--clean", str(clean), "--out-smi", str(tmp_path / "b.smi"),
            "--out-sdf", str(tmp_path / "b.sdf"), "--report", str(tmp_path / "b.json")]
    assert mod.main(argv) == 1


def test_source_refuses_existing_outputs(tmp_path):
    clean = _clean_table(tmp_path / "clean.tsv.gz")
    smi = tmp_path / "a.smi"
    smi.write_text("keep\n")
    argv = ["source", "--clean", str(clean), "--out-smi", str(smi),
            "--out-sdf", str(tmp_path / "a.sdf"), "--report", str(tmp_path / "r.json")]
    assert mod.main(argv) == 1
    assert smi.read_text() == "keep\n"
    assert not (tmp_path / "a.sdf").exists()


def test_source_parallel_identical(tmp_path):
    clean = _clean_table(tmp_path / "clean.tsv.gz")
    mod.write_source(clean, tmp_path / "s1.smi", tmp_path / "s1.sdf", workers=1)
    mod.write_source(clean, tmp_path / "s2.smi", tmp_path / "s2.sdf", workers=2)
    assert (tmp_path / "s1.smi").read_bytes() == (tmp_path / "s2.smi").read_bytes()
    assert (tmp_path / "s1.sdf").read_bytes() == (tmp_path / "s2.sdf").read_bytes()


def test_source_cli_report(tmp_path):
    clean = _clean_table(tmp_path / "clean.tsv.gz")
    rep = tmp_path / "source-report.json"
    argv = ["source", "--clean", str(clean), "--out-smi", str(tmp_path / "a.smi"),
            "--out-sdf", str(tmp_path / "a.sdf"), "--report", str(rep)]
    assert mod.main(argv) == 0
    data = json.loads(rep.read_text())
    assert data["records"] == 3
    assert data["first_block_mismatch"] == 0
    assert data["stereo_fragile"] == 0
    assert len(data["smi_sha256"]) == 64 and len(data["sdf_sha256"]) == 64
    assert data["rdkit_version"]


def test_read_clean_table_rejects_wrong_header(tmp_path):
    p = tmp_path / "bad.tsv.gz"
    with gzip.open(p, "wt") as fh:
        fh.write("a\tb\n")
    with pytest.raises(mod.RemovalError):
        list(mod.read_clean_table(p))
