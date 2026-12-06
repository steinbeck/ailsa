"""Tests for scripts/build_shift_sdf.py on synthetic records (no real compounds)."""
from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("rdkit")
from rdkit import Chem  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_shift_sdf.py"
SHA = "a" * 64
HEADER1 = f"# shiftpred 1.2.0 tier accurate model sha256 {SHA}"
COLS = "mol_id\tatom_idx\tshift\tsigma\tstatus\tsupport"


def _load():
    spec = importlib.util.spec_from_file_location("build_shift_sdf", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _record(smiles: str, title: str) -> str:
    mol = Chem.MolFromSmiles(smiles)
    block = Chem.MolToMolBlock(mol)
    lines = block.split("\n")
    lines[0] = title
    return "\n".join(lines) + f"\n> <SMILES_ID>\n{title}\n\n$$$$\n"


def _write_parts(tmp: Path, parts: dict[int, list[str]], skipped: dict[int, list[str]],
                 header: str = HEADER1, nparts: int = 2) -> str:
    prefix = str(tmp / "sp")
    for i in range(nparts):
        with gzip.open(f"{prefix}.part{i}.tsv.gz", "wt") as fh:
            fh.write(header + "\n")
            fh.write(f"# input src.sdf part {i}/{nparts} solvent None max_heavy 120\n")
            fh.write(COLS + "\n")
            for row in parts.get(i, []):
                fh.write(row + "\n")
        with open(f"{prefix}.part{i}.skipped.tsv", "w") as fh:
            fh.write("mol_id\trecord\treason\n")
            for row in skipped.get(i, []):
                fh.write(row + "\n")
    return prefix


@pytest.fixture
def dataset(tmp_path):
    # ethanol (C0 C1 O2): carbons 0, 1; ester CC(=O)OC (C0 C1 O2 O3 C4): carbons 0, 1, 4
    src = tmp_path / "src.sdf"
    src.write_text(_record("CCO", "TEST0001") + _record("CC(=O)OC", "TEST0002")
                   + _record("CCCCCC", "TEST0003"))
    parts = {
        0: ["TEST0001\t0\t18.40\t1.20\tok\t3", "TEST0001\t1\t58.00\t1.50\tok\t4"],
        1: ["TEST0002\t0\t20.80\t1.10\tok\t3", "TEST0002\t1\t171.00\t2.00\tlow support\t1",
            "TEST0002\t4\t51.50\t1.30\tok\t"],
    }
    skipped = {0: ["TEST0003\t2\tmore than 120 heavy atoms (130)"]}
    return tmp_path, src, parts, skipped


def _args(mod, tmp, src, prefix, **extra):
    argv = ["--source", str(src), "--parts-prefix", prefix, "--nparts", "2",
            "--out-sdf", str(tmp / "out.sdf"), "--out-skipped", str(tmp / "skipped.tsv"),
            "--report", str(tmp / "report.json"), "--provenance", str(tmp / "prov.json"),
            "--expect-version", "1.2.0", "--expect-tier", "accurate",
            "--expect-sha256", f"accurate/model.pt={SHA}",
            "--expect-sha256", f"accurate/support.spft={'b' * 64}",
            "--expect-sha256", f"accurate/conformal.json={'c' * 64}",
            "--shiftpred-commit", "f" * 40, "--source-sha256", "e" * 64,
            "--structure-source", "test structure source"]
    for k, v in extra.items():
        argv += [f"--{k.replace('_', '-')}", str(v)]
    return argv


def test_merge_ok(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 0
    mols = [m for m in Chem.SDMolSupplier(str(tmp / "out.sdf"), removeHs=False) if m is not None]
    assert [m.GetProp("COCONUT_ID") for m in mols] == ["TEST0001", "TEST0002"]
    m2 = mols[1]
    atoms = [int(a) for a in m2.GetProp("SHIFTPRED_ATOMS").split(";")]
    assert atoms == [1, 2, 5]
    assert all(m2.GetAtomWithIdx(a - 1).GetAtomicNum() == 6 for a in atoms)
    assert m2.GetProp("SHIFTPRED_STATUS") == "ok;low support;ok"
    assert m2.GetProp("SHIFTPRED_SUPPORT") == "3;1;"
    assert m2.GetProp("CARBON_H_COUNT") == "3;0;3"
    assert m2.GetProp("SHIFTPRED_VERSION") == "1.2.0"
    assert m2.GetProp("SHIFTPRED_TIER") == "accurate"
    report = json.loads((tmp / "report.json").read_text())
    assert report["records_in"] == report["records_written"] + report["records_skipped"] == 3
    assert report["records_skipped"] == 1
    assert (tmp / "skipped.tsv").read_text().splitlines()[1].startswith("TEST0003\t2\t")


def test_single_line_properties(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 0
    text = (tmp / "out.sdf").read_text()
    for rec in text.split("$$$$\n")[:-1]:
        props = rec.split("M  END\n", 1)[1].split("\n\n")
        for chunk in props:
            chunk = chunk.strip("\n")
            if not chunk:
                continue
            lines = chunk.split("\n")
            if lines[0] == "> <NMREDATA_ASSIGNMENT>":
                assert all(" \\" in ln for ln in lines[1:-1])
                assert not lines[-1].endswith("\\")
                assert all(ln.count(",") == 2 for ln in lines[1:])
            else:
                assert len(lines) == 2, chunk


def test_id_mismatch_exits_1(dataset, capsys):
    tmp, src, parts, skipped = dataset
    parts[1] = [r.replace("TEST0002", "TESTXXXX") for r in parts[1]]
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 1
    assert "record 1" in capsys.readouterr().err


def test_header_mismatch_exits_1(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped, header=HEADER1.replace("1.2.0", "1.1.0"))
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 1


def test_model_sha_mismatch_exits_1(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped, header=HEADER1.replace(SHA, "d" * 64))
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 1


def test_unaccounted_record_exits_1(dataset):
    tmp, src, parts, _ = dataset
    prefix = _write_parts(tmp, parts, {})  # TEST0003 neither predicted nor skipped
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 1


def test_non_carbon_index_exits_1(dataset):
    tmp, src, parts, skipped = dataset
    parts[0] = ["TEST0001\t2\t18.40\t1.20\tok\t3"]  # atom 2 of ethanol is oxygen
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 1


def test_missing_shift_not_listed(dataset):
    tmp, src, parts, skipped = dataset
    parts[1][1] = "TEST0002\t1\t\t2.00\tfailed\t1"
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 0
    mols = [m for m in Chem.SDMolSupplier(str(tmp / "out.sdf"), removeHs=False) if m is not None]
    assert mols[1].GetProp("SHIFTPRED_ATOMS") == "1;5"
    report = json.loads((tmp / "report.json").read_text())
    assert report["carbons_without_value"] == {"failed": 1}


def test_provenance_keys(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 0
    prov = json.loads((tmp / "prov.json").read_text())
    keys = {"shifts_source", "shiftpred_version", "shiftpred_tier", "shiftpred_commit",
            "shiftpred_model_sha256", "shiftpred_support_sha256", "shiftpred_conformal_sha256",
            "shiftpred_solvent", "shiftpred_support_semantics", "coconut_structure_source",
            "coconut_shiftpred_skipped", "shifts_built_utc"}
    assert set(prov) == keys
    assert all(isinstance(v, str) for v in prov.values())
    assert prov["shifts_source"] == "shiftpred"
    assert prov["coconut_shiftpred_skipped"] == "1"
    # expected but never measured by the array: not recorded as if it described the run
    assert prov["shiftpred_support_sha256"] == ""
    assert prov["shiftpred_conformal_sha256"] == ""
    assert prov["shiftpred_model_sha256"] == SHA


def _write_models_sums(prefix: str, sums: dict[str, str], parts=(0, 1)) -> None:
    for i in parts:
        Path(f"{prefix}.part{i}.models.sha256").write_text(
            "".join(f"{h}  {rel}\n" for rel, h in sums.items())
        )


MEASURED = {"accurate/model.pt": SHA, "accurate/support.spft": "b" * 64,
            "accurate/conformal.json": "c" * 64}


def test_measured_checksums_reach_provenance(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    _write_models_sums(prefix, MEASURED)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix) + ["--require-measured"]) == 0
    prov = json.loads((tmp / "prov.json").read_text())
    assert prov["shiftpred_support_sha256"] == "b" * 64
    assert prov["shiftpred_conformal_sha256"] == "c" * 64
    report = json.loads((tmp / "report.json").read_text())
    assert report["models_sha256_measured"] == MEASURED


@pytest.mark.parametrize(
    "case", ["expect_differs", "parts_differ", "part_missing", "header_differs", "required"]
)
def test_measured_checksums_must_agree(dataset, case):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    extra: list[str] = []
    if case == "expect_differs":
        _write_models_sums(prefix, {**MEASURED, "accurate/support.spft": "d" * 64})
    elif case == "parts_differ":
        _write_models_sums(prefix, MEASURED, parts=(0,))
        _write_models_sums(prefix, {**MEASURED, "accurate/conformal.json": "d" * 64}, parts=(1,))
    elif case == "part_missing":
        _write_models_sums(prefix, MEASURED, parts=(1,))
    elif case == "header_differs":
        _write_models_sums(prefix, {**MEASURED, "accurate/model.pt": "d" * 64})
    else:
        extra = ["--require-measured"]  # no measured files at all
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix) + extra) == 1


def test_limited_merge_marks_provenance_partial(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix, limit_records=1)) == 0
    prov = json.loads((tmp / "prov.json").read_text())
    assert prov["partial"] == "true" and prov["partial_limit_records"] == "1"


def _prop_record(smiles_flat: str, title: str, dump_smiles: str | None,
                 dump_key: str | None) -> str:
    rec = _record(smiles_flat, title)
    extra = ""
    if dump_smiles is not None:
        extra += f"> <DUMP_SMILES>\n{dump_smiles}\n\n"
    if dump_key is not None:
        extra += f"> <DUMP_INCHIKEY>\n{dump_key}\n\n"
    return rec.replace("$$$$\n", extra + "$$$$\n")


def _alanine_source(tmp: Path, dump_smiles, dump_key) -> tuple[Path, str]:
    src = tmp / "src.sdf"
    src.write_text(_prop_record("CC(N)C(=O)O", "TEST0001", dump_smiles, dump_key))
    parts = {0: ["TEST0001\t0\t18.40\t1.20\tok\t3"]}
    return src, _write_parts(tmp, parts, {})


def test_source_props_carried(tmp_path):
    smi = "C[C@H](N)C(=O)O"
    key = Chem.MolToInchiKey(Chem.MolFromSmiles(smi))
    src, prefix = _alanine_source(tmp_path, smi, key)
    mod = _load()
    assert mod.main(_args(mod, tmp_path, src, prefix)) == 0
    mol = next(iter(Chem.SDMolSupplier(str(tmp_path / "out.sdf"), removeHs=False)))
    assert mol.GetProp("SMILES") == smi
    assert mol.GetProp("INCHIKEY") == key
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["source_props_used"] == 1
    assert report["molblock_key_differs_from_source"] == 1
    # the flat molblock lost the stereo of the dump key: flagged per record
    assert mol.GetProp("MOLBLOCK_STEREO_DIFFERS") == "1"


def test_stereo_flag_zero_when_molblock_matches(tmp_path):
    key = Chem.MolToInchiKey(Chem.MolFromSmiles("CC(N)C(=O)O"))
    src, prefix = _alanine_source(tmp_path, "CC(N)C(=O)O", key)
    mod = _load()
    assert mod.main(_args(mod, tmp_path, src, prefix)) == 0
    mol = next(iter(Chem.SDMolSupplier(str(tmp_path / "out.sdf"), removeHs=False)))
    assert mol.GetProp("MOLBLOCK_STEREO_DIFFERS") == "0"
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["molblock_key_differs_from_source"] == 0


def test_source_props_constitution_mismatch_exits_1(tmp_path, capsys):
    other = Chem.MolToInchiKey(Chem.MolFromSmiles("CCO"))
    src, prefix = _alanine_source(tmp_path, "CCO", other)
    mod = _load()
    assert mod.main(_args(mod, tmp_path, src, prefix)) == 1
    assert "TEST0001" in capsys.readouterr().err


def test_require_source_props(tmp_path):
    src, prefix = _alanine_source(tmp_path, None, None)
    mod = _load()
    assert mod.main(_args(mod, tmp_path, src, prefix) + ["--require-source-props"]) == 1
    assert mod.main(_args(mod, tmp_path, src, prefix)) == 0
    mol = next(iter(Chem.SDMolSupplier(str(tmp_path / "out.sdf"), removeHs=False)))
    assert mol.GetProp("INCHIKEY") == Chem.MolToInchiKey(Chem.MolFromSmiles("CC(N)C(=O)O"))


def test_structure_source_in_provenance(dataset):
    tmp, src, parts, skipped = dataset
    prefix = _write_parts(tmp, parts, skipped)
    mod = _load()
    assert mod.main(_args(mod, tmp, src, prefix)) == 0
    prov = json.loads((tmp / "prov.json").read_text())
    assert prov["coconut_structure_source"] == "test structure source"
    text = SCRIPT.read_text()
    assert "predicted_coconut.sdf" not in text
    assert "zenodo.6561449" not in text
