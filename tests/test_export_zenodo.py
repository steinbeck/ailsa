"""Tests for scripts/export_zenodo.py on a synthetic derived SDF."""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_zenodo.py"


def _load():
    spec = importlib.util.spec_from_file_location("export_zenodo", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _record(name: str, atoms: list[int], shifts: list[str], status: list[str]) -> str:
    n = 3
    lines = [name, "  test", "", f"{n:3d}  2  0  0  0  0  0  0  0  0999 V2000"]
    for k, el in enumerate(["C", "C", "O"]):
        lines.append(f"    {k:.4f}    0.0000    0.0000 {el:<3} 0  0  0  0  0  0  0  0  0  0  0  0")
    lines += ["  1  2  1  0", "  2  3  1  0", "M  END"]
    props = {
        "COCONUT_ID": name,
        "INCHIKEY": f"KEY{name}",
        "SMILES": "CCO",
        "SHIFTPRED_ATOMS": ";".join(str(a) for a in atoms),
        "SHIFTPRED_SHIFTS": ";".join(shifts),
        "SHIFTPRED_SIGMA": ";".join(["1.20"] * len(atoms)),
        "SHIFTPRED_STATUS": ";".join(status),
        "SHIFTPRED_SUPPORT": ";".join(["3"] * len(atoms)),
        "CARBON_H_COUNT": ";".join(["2"] * len(atoms)),
        "SHIFTPRED_VERSION": "1.2.0",
        "SHIFTPRED_TIER": "accurate",
    }
    body = "\n".join(lines) + "\n"
    for k, v in props.items():
        body += f"> <{k}>\n{v}\n\n"
    return body + "$$$$\n"


@pytest.fixture
def inputs(tmp_path: Path):
    sdf = tmp_path / "derived.sdf"
    sdf.write_text(
        _record("TEST0001", [1, 2], ["18.40", "58.00"], ["ok", "low support"])
        + _record("TEST0002", [2], ["57.10"], ["ok"])
    )
    prov = tmp_path / "provenance.json"
    prov.write_text(json.dumps({"shifts_source": "shiftpred"}))
    report = tmp_path / "merge-report.json"
    report.write_text(json.dumps({"records_skipped": 5}))
    return sdf, prov, report


def test_export_tsv_manifest_checksums(tmp_path: Path, inputs) -> None:
    mod = _load()
    sdf, prov, report = inputs
    out = tmp_path / "out"
    have_pyarrow = mod._pyarrow_available()
    if not have_pyarrow:
        # without pyarrow the script must refuse with exit 2 and create nothing
        assert mod.main(["--derived-sdf", str(sdf), "--out", str(out)]) == 2
        assert not out.exists()
        # run the rest (TSV, manifest, checksums) with a stand-in Parquet writer
        mod._pyarrow_available = lambda: True
        mod._write_parquet = lambda src, dst: Path(dst).write_bytes(b"PAR1stub")

    rc = mod.main(
        ["--derived-sdf", str(sdf), "--provenance", str(prov), "--merge-report", str(report),
         "--out", str(out), "--basename", "ds"]
    )
    assert rc == 0
    with gzip.open(out / "ds.tsv.gz", "rt") as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh]
    assert rows[0] == [
        "coconut_id", "inchikey", "smiles", "atom_index", "shift", "sigma", "status",
        "support", "h_count",
    ]
    assert len(rows) == 4
    assert rows[1][:5] == ["TEST0001", "KEYTEST0001", "CCO", "1", "18.40"]

    manifest = json.loads((out / "MANIFEST.json").read_text())
    assert manifest["records"] == 2
    assert manifest["carbon_rows"] == 3
    assert manifest["rows_by_status"] == {"ok": 2, "low support": 1}
    assert manifest["records_skipped"] == 5
    assert manifest["shiftpred_version"] == "1.2.0"
    assert manifest["shiftpred_tier"] == "accurate"
    assert manifest["atom_index_base"] == 1
    assert manifest["solvent"] == "unknown"
    assert manifest["provenance"] == {"shifts_source": "shiftpred"}

    sums = dict(
        reversed(ln.split("  ", 1)) for ln in (out / "SHA256SUMS").read_text().splitlines()
    )
    md5s = dict(reversed(ln.split("  ", 1)) for ln in (out / "MD5SUMS").read_text().splitlines())
    expected = {"ds-nmredata.sdf.gz", "ds.tsv.gz", "ds.parquet", "MANIFEST.json"}
    assert set(sums) == expected == set(md5s)
    for name, digest in sums.items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest

    if not have_pyarrow:
        assert mod.main(["--derived-sdf", str(sdf), "--out", str(out)]) == 1
        pytest.skip("Parquet content check needs pyarrow (runs in the export venv)")
    pq = pytest.importorskip("pyarrow.parquet")
    table = pq.read_table(out / "ds.parquet")
    assert table.column_names == rows[0]
    assert table.num_rows == 3

    assert mod.main(["--derived-sdf", str(sdf), "--out", str(out)]) == 1


def test_iter_rows_and_refusal_without_pyarrow_free_parts(tmp_path: Path, inputs) -> None:
    mod = _load()
    sdf, _, _ = inputs
    rows = list(mod.iter_rows(sdf))
    assert [r[3] for r in rows] == [1, 2, 2]
    assert rows[1][6] == "low support"
    assert rows[0][5] == 1.2

    existing = tmp_path / "exists"
    existing.mkdir()
    assert mod.main(["--derived-sdf", str(sdf), "--out", str(existing)]) == 1
