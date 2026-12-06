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


def _record(name: str, atoms: list[int], shifts: list[str], status: list[str],
            stereo_differs: str = "0") -> str:
    n = 3
    lines = [name, "  test", "", f"{n:3d}  2  0  0  0  0  0  0  0  0999 V2000"]
    for k, el in enumerate(["C", "C", "O"]):
        lines.append(f"    {k:.4f}    0.0000    0.0000 {el:<3} 0  0  0  0  0  0  0  0  0  0  0  0")
    lines += ["  1  2  1  0", "  2  3  1  0", "M  END"]
    props = {
        "COCONUT_ID": name,
        "INCHIKEY": f"KEY{name}",
        "SMILES": "CCO",
        "MOLBLOCK_STEREO_DIFFERS": stereo_differs,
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
        + _record("TEST0002", [2], ["57.10"], ["ok"], stereo_differs="1")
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
    assert manifest["molblock_stereo_differs"] == 1
    assert "MOLBLOCK_STEREO_DIFFERS" in manifest["molblock_stereo_differs_meaning"]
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


def _stub_parquet(mod) -> None:
    if not mod._pyarrow_available():
        mod._pyarrow_available = lambda: True
        mod._write_parquet = lambda src, dst: Path(dst).write_bytes(b"PAR1stub")


@pytest.fixture
def removal_inputs(tmp_path: Path):
    removed = tmp_path / "removed.tsv.gz"
    with gzip.open(removed, "wt") as fh:
        fh.write("coconut_id\tissue\treason\n")
        fh.write("TEST0001\ti1\tnot a natural product\n")
        fh.write("TEST0002\ti2\tdamaged\n")
    manifest = tmp_path / "rm.json"
    manifest.write_text(json.dumps({"lists": 2}))
    counts = tmp_path / "rc.json"
    counts.write_text(json.dumps({"removed": 2}))
    return removed, manifest, counts


def test_export_with_removal_list(tmp_path: Path, inputs, removal_inputs) -> None:
    mod = _load()
    _stub_parquet(mod)
    sdf, _, _ = inputs
    removed, manifest, counts = removal_inputs
    out = tmp_path / "out"
    rc = mod.main(
        ["--derived-sdf", str(sdf), "--out", str(out), "--basename", "ds",
         "--removed", str(removed), "--removal-manifest", str(manifest),
         "--removal-counts", str(counts)]
    )
    assert rc == 0
    names = {
        "removed": "coconut-removed-entries-2026-12.tsv.gz",
        "manifest": "coconut-removal-manifest-2026-12.json",
        "counts": "coconut-removal-counts-2026-12.json",
    }
    assert (out / names["removed"]).read_bytes() == removed.read_bytes()
    assert (out / names["manifest"]).read_bytes() == manifest.read_bytes()
    assert (out / names["counts"]).read_bytes() == counts.read_bytes()
    m = json.loads((out / "MANIFEST.json").read_text())
    sec = m["removal"]
    assert sec["removed_entries"]["file"] == names["removed"]
    assert sec["removed_entries"]["rows"] == 2
    assert sec["removed_entries"]["sha256"] == hashlib.sha256(removed.read_bytes()).hexdigest()
    assert sec["removed_entries"]["md5"] == hashlib.md5(removed.read_bytes()).hexdigest()
    assert sec["manifest"]["file"] == names["manifest"]
    assert sec["counts"]["file"] == names["counts"]
    for sumfile in ("SHA256SUMS", "MD5SUMS"):
        listed = {ln.split("  ", 1)[1] for ln in (out / sumfile).read_text().splitlines()}
        assert set(names.values()) <= listed


def test_export_refuses_compression_mismatch(tmp_path: Path, inputs, removal_inputs,
                                             capsys) -> None:
    mod = _load()
    _stub_parquet(mod)
    sdf, _, _ = inputs
    _removed, manifest, counts = removal_inputs
    plain = tmp_path / "plain.tsv"
    plain.write_text("coconut_id\tissue\treason\nTEST0001\ti1\tx\n")
    out = tmp_path / "out"
    rc = mod.main(["--derived-sdf", str(sdf), "--out", str(out), "--removed", str(plain),
                   "--removal-manifest", str(manifest), "--removal-counts", str(counts)])
    assert rc == 1
    assert "compression" in capsys.readouterr().err
    assert not out.exists()  # nothing half-written
    fake_gz = tmp_path / "derived.sdf.gz"
    fake_gz.write_bytes(sdf.read_bytes())  # plain text under a .gz name
    assert mod.main(["--derived-sdf", str(fake_gz), "--out", str(out)]) == 1
    assert not out.exists()
    # a plain removal list under a plain name is fine
    assert mod.main(["--derived-sdf", str(sdf), "--out", str(out), "--removed", str(plain),
                     "--removed-name", "removed.tsv"]) == 0


def test_export_removed_name_option(tmp_path: Path, inputs, removal_inputs) -> None:
    mod = _load()
    _stub_parquet(mod)
    sdf, _, _ = inputs
    removed, manifest, counts = removal_inputs
    out = tmp_path / "out"
    rc = mod.main(
        ["--derived-sdf", str(sdf), "--out", str(out), "--basename", "ds",
         "--removed", str(removed), "--removal-manifest", str(manifest),
         "--removal-counts", str(counts), "--removed-name", "other.tsv.gz"]
    )
    assert rc == 0
    assert (out / "other.tsv.gz").exists()
    assert not (out / "coconut-removed-entries-2026-12.tsv.gz").exists()


def test_export_default_basename(tmp_path: Path, inputs) -> None:
    mod = _load()
    _stub_parquet(mod)
    sdf, _, _ = inputs
    out = tmp_path / "out"
    assert mod.main(["--derived-sdf", str(sdf), "--out", str(out)]) == 0
    assert (out / "coconut-2026-12-shiftpred-1.2.0.tsv.gz").exists()


def test_export_without_removal_unchanged(tmp_path: Path, inputs) -> None:
    mod = _load()
    _stub_parquet(mod)
    sdf, _, _ = inputs
    out = tmp_path / "out"
    assert mod.main(["--derived-sdf", str(sdf), "--out", str(out), "--basename", "ds"]) == 0
    assert {p.name for p in out.iterdir()} == {
        "ds-nmredata.sdf.gz", "ds.tsv.gz", "ds.parquet", "MANIFEST.json", "SHA256SUMS", "MD5SUMS",
    }
    assert "removal" not in json.loads((out / "MANIFEST.json").read_text())
