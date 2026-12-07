"""EVAL-03: per-host fingerprint, comparison with explicit waivers, remote leg, CLI."""

from __future__ import annotations

import json
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ailsa.record import env, parity
from tests.conftest import requires_shiftpred
from tests.record._fake_ssh import install_fake_ssh
from tests.record.conftest import make_shim


def _make_db(path: Path, *, extra_index: bool = False) -> Path:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE compounds (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("CREATE TABLE shifts (id INTEGER PRIMARY KEY, v REAL)")
    conn.execute("CREATE TABLE hose_stats (id INTEGER PRIMARY KEY, code TEXT)")
    conn.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute("CREATE TABLE bond_pair_stats (id INTEGER PRIMARY KEY, x TEXT)")
    conn.executemany("INSERT INTO compounds VALUES (?, ?)", [(i, f"c{i}") for i in range(1, 5001)])
    conn.executemany("INSERT INTO shifts VALUES (?, ?)", [(i, i * 0.5) for i in range(1, 6001)])
    conn.executemany("INSERT INTO hose_stats VALUES (?, ?)", [(i, f"h{i}") for i in range(1, 3001)])
    conn.executemany("INSERT INTO schema_meta VALUES (?, ?)", [("schema_version", "3"), ("a", "b")])
    if extra_index:
        conn.execute("CREATE INDEX ix_shifts_v ON shifts(v)")
    conn.commit()
    conn.close()
    return path


@pytest.fixture
def shims(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "shims"
    claude = make_shim(bin_dir, "claude", "#!/bin/sh\necho '2.1.332 (Claude Code)'\n")
    lsd = make_shim(bin_dir, "LSD", "#!/bin/sh\necho 'LSD-3.5.3'\nexit 1\n")
    outlsd = make_shim(bin_dir, "outlsd", "#!/bin/sh\nexit 0\n")
    return {"claude_bin": str(claude), "lsd": str(lsd), "outlsd": str(outlsd)}


def test_fingerprint(tmp_path: Path, shims: dict[str, str]) -> None:
    db = _make_db(tmp_path / "ref.db")
    fp = parity.fingerprint(database=db, fragments=tmp_path / "missing.db", **shims)
    d = fp["database"]
    assert d["present"] is True
    assert d["user_version"] == 0
    assert d["page_size"] > 0 and d["page_count"] > 0
    assert d["schema_meta"] == {"schema_version": "3", "a": "b"}
    assert len(d["ddl_sha256"]) == 64
    assert d["max_rowid"]["compounds"] == 5000
    assert d["max_rowid"]["shifts"] == 6000
    assert set(d["samples"]) == {"compounds", "shifts", "hose_stats"}
    assert all(len(v) == 64 for v in d["samples"].values())
    assert d["empty_tables"] == ["bond_pair_stats"]
    assert "sha256" not in d
    assert fp["fragments"]["present"] is False
    assert fp["python"]["version"] == platform.python_version()
    assert fp["tools"]["claude"]["version"] == "2.1.332 (Claude Code)"
    assert fp["tools"]["lsd"]["version"] == "3.5.3"
    assert fp["tools"]["outlsd"]["present"] is True
    assert len(fp["tools"]["lsd"]["sha256"]) == 64
    assert set(fp["libraries"]) == set(parity.KEY_LIBRARIES)


def test_change_detection(tmp_path: Path, shims: dict[str, str]) -> None:
    base = parity.fingerprint(database=_make_db(tmp_path / "a.db"), **shims)["database"]
    changed = _make_db(tmp_path / "b.db")
    conn = sqlite3.connect(changed)
    conn.execute("UPDATE compounds SET name = 'other' WHERE id = 1")
    conn.commit()
    conn.close()
    fp_changed = parity.fingerprint(database=changed, **shims)["database"]
    assert fp_changed["samples"]["compounds"] != base["samples"]["compounds"]
    assert fp_changed["samples"]["shifts"] == base["samples"]["shifts"]
    indexed = parity.fingerprint(
        database=_make_db(tmp_path / "c.db", extra_index=True), **shims
    )["database"]
    assert indexed["ddl_sha256"] != base["ddl_sha256"]


def test_vacuum_keeps_content_checks(tmp_path: Path, shims: dict[str, str]) -> None:
    db = _make_db(tmp_path / "v.db")
    before = parity.fingerprint(database=db, **shims)["database"]
    conn = sqlite3.connect(db)
    conn.execute("VACUUM")
    conn.close()
    after = parity.fingerprint(database=db, **shims)["database"]
    for key in ("ddl_sha256", "max_rowid", "samples"):
        assert before[key] == after[key]


def test_unsafe_table_name_is_listed_not_used(tmp_path: Path, shims: dict[str, str]) -> None:
    db = _make_db(tmp_path / "u.db")
    conn = sqlite3.connect(db)
    conn.execute('CREATE TABLE "bad name; drop" (x INTEGER)')
    conn.commit()
    conn.close()
    d = parity.fingerprint(database=db, **shims)["database"]
    assert d["skipped_tables"] == ["bad name; drop"]
    assert "bad name; drop" not in d["max_rowid"]


def test_deep_fills_sha256(
    tmp_path: Path, shims: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    db = _make_db(tmp_path / "d.db")
    fp = parity.fingerprint(database=db, deep=True, **shims)
    assert len(fp["database"]["sha256"]) == 64


def test_missing_database(tmp_path: Path, shims: dict[str, str]) -> None:
    fp = parity.fingerprint(database=tmp_path / "nope.db", fragments=tmp_path / "x.db", **shims)
    assert fp["database"]["present"] is False


def test_code_tree_hash(
    tmp_path: Path, shims: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    (repo / "src" / "ailsa").mkdir(parents=True)
    (repo / "src" / "ailsa" / "f.py").write_text("x = 1\n")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
    monkeypatch.setattr(env, "_package_root", lambda: repo)
    fp = parity.fingerprint(database=tmp_path / "n.db", fragments=tmp_path / "m.db", **shims)
    assert len(fp["code"]["tree_hash"]) == 40
    assert fp["code"]["dirty"] is False


# ---------------------------------------------------------------- comparison


def _fp(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema": 1,
        "host": {"system": "Darwin", "machine": "x86_64"},
        "code": {"tree_hash": "a" * 40, "dirty": False},
        "python": {"version": "3.12.15", "executable": "~/venv/bin/python"},
        "libraries": {"rdkit": "2026.03.5", "numpy": "2.0.0", "shiftpred": "1.2.0", "torch": None},
        "prediction": {
            "default_backend": "shiftpred-fast",
            "shiftpred_version": "1.2.0",
            "tier": "fast",
            "model_sha256": {"fast/table.spft": "f" * 64, "accurate/model.pt": "e" * 64},
            "scoring_sha256": "c" * 64,
        },
        "tools": {
            "claude": {"version": "2.1.332", "path": "/x/claude", "sha256": "1"},
            "lsd": {"version": "3.5.3", "path": "/x/LSD", "sha256": "2"},
            "outlsd": {"present": True, "path": "/x/outlsd", "sha256": "3"},
        },
        "skill": {"files": {"INDEX.md": "h"}},
        "database": {
            "present": True,
            "path": "~/db",
            "user_version": 0,
            "page_size": 4096,
            "page_count": 10,
            "schema_meta": {"schema_version": "3"},
            "ddl_sha256": "d" * 64,
            "max_rowid": {"compounds": 5},
            "samples": {"compounds": "s" * 64},
            "empty_tables": [],
        },
        "fragments": {"present": True, "max_rowid": {"frag": 7}},
    }
    for dotted, value in over.items():
        node = base
        *parents, last = dotted.split(".")
        for p in parents:
            node = node[p]
        node[last] = value
    return base


def _fails(diffs: list[parity.Difference]) -> list[str]:
    return [d.field for d in diffs if d.severity == "FAIL"]


def test_identical_has_no_fail() -> None:
    assert _fails(parity.compare(_fp(), _fp())) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("tools.lsd.version", "3.4.9"),
        ("fragments.present", False),
        ("libraries.rdkit", "2026.03.3"),
        ("python.version", "3.12.12"),
        ("libraries.shiftpred", "1.2.1"),
        ("prediction.tier", "accurate"),
        ("database.max_rowid.compounds", 6),
    ],
)
def test_compare_exit_codes(field: str, value: Any) -> None:
    diffs = parity.compare(_fp(), _fp(**{field: value}))
    assert _fails(diffs) == [field]
    assert parity.result_exit_code(diffs, None) == 1
    waived = parity.compare(_fp(), _fp(**{field: value}), waive=(field,))
    assert [d.severity for d in waived if d.field == field] == ["WAIVED"]
    assert parity.result_exit_code(waived, None) == 0


def _fake_accurate(monkeypatch: pytest.MonkeyPatch, *, fail: bool = False) -> None:
    from ailsa.prediction import shiftpred_backend as sb

    real = sb.ShiftpredPredictor

    class Fake:
        def predict_from_smiles(self, smiles: str) -> object:
            if fail:
                raise sb.ShiftpredUnavailable("accurate tier broken")
            return object()

    monkeypatch.setattr(
        sb,
        "ShiftpredPredictor",
        lambda tier, *a, **k: Fake() if tier == "accurate" else real(tier, *a, **k),
    )


@requires_shiftpred


def test_prediction_fingerprint_fields(
    tmp_path: Path, shims: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_accurate(monkeypatch)
    fp = parity.fingerprint(database=_make_db(tmp_path / "p.db"), **shims)
    assert fp["libraries"]["shiftpred"] == "1.2.0"
    pred = fp["prediction"]
    assert pred["accurate_loads"] is True
    assert pred["torch_version"] == fp["libraries"]["torch"]
    assert pred["default_backend"] == "shiftpred-fast"
    assert pred["tier"] == "fast"
    assert pred["shiftpred_version"] == "1.2.0"
    assert set(pred["model_sha256"]) == {
        "fast/table.spft",
        "fast/scoring.json",
        "accurate/model.pt",
        "accurate/support.spft",
        "accurate/conformal.json",
        "accurate/scoring.json",
    }
    assert pred["scoring_sha256"] == pred["model_sha256"]["fast/scoring.json"]


def test_prediction_section_fails_soft_without_shiftpred(
    tmp_path: Path, shims: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "shiftpred", None)
    fp = parity.fingerprint(database=_make_db(tmp_path / "q.db"), **shims)
    assert "error" in fp["prediction"]
    assert parity.probe_errors(fp, "local")  # reported, never read as equal


@requires_shiftpred


def test_accurate_tier_failure_is_a_probe_error(
    tmp_path: Path, shims: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_accurate(monkeypatch, fail=True)
    fp = parity.fingerprint(database=_make_db(tmp_path / "r.db"), **shims)
    assert "error" in fp["prediction"]
    errors = parity.probe_errors(fp, "local")
    assert errors
    assert parity.result_exit_code([], "; ".join(errors)) == 2


def test_torch_build_label_is_info_only(monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.metadata as md

    real = md.version
    monkeypatch.setattr(md, "version", lambda n: "2.15.0+cpu" if n == "torch" else real(n))
    assert parity._library_versions()["torch"] == "2.15.0"
    assert parity._torch_build() == "2.15.0+cpu"
    a = _fp(**{"libraries.torch": "2.15.0", "prediction.torch_version": "2.15.0"})
    b = _fp(**{"libraries.torch": "2.15.0", "prediction.torch_version": "2.15.0"})
    a["host"]["torch_build"] = "2.15.0"
    b["host"]["torch_build"] = "2.15.0+cpu"
    diffs = parity.compare(a, b)
    assert _fails(diffs) == []
    assert [d.field for d in diffs if d.severity == "INFO"] == ["host.torch_build"]


def test_model_checksum_difference_fails() -> None:
    other = _fp()
    other["prediction"]["model_sha256"]["fast/table.spft"] = "0" * 64
    assert _fails(parity.compare(_fp(), other)) == ["prediction.model_sha256.fast/table.spft"]


def test_torch_none_on_both_hosts_is_equal() -> None:
    assert _fails(parity.compare(_fp(), _fp())) == []


def test_unknown_waiver_refused() -> None:
    with pytest.raises(ValueError, match="no.such.field"):
        parity.compare(_fp(), _fp(), waive=("no.such.field",))


def test_table_missing_on_one_side_fails() -> None:
    remote = _fp()
    del remote["database"]["max_rowid"]["compounds"]
    remote["database"]["max_rowid"]["other"] = 1
    assert set(_fails(parity.compare(_fp(), remote))) == {
        "database.max_rowid.compounds",
        "database.max_rowid.other",
    }


def test_info_fields_never_fail() -> None:
    remote = _fp(**{"host.system": "Linux", "tools.lsd.sha256": "zz", "python.executable": "/o"})
    remote["database"]["path"] = "/other"
    diffs = parity.compare(_fp(), remote)
    assert _fails(diffs) == []
    assert {d.severity for d in diffs} == {"INFO"}


def test_warnings_do_not_fail() -> None:
    local = _fp(**{"database.empty_tables": ["bond_pair_stats"], "code.dirty": True})
    remote = _fp(**{"fragments": {"present": False}, "database.page_count": 11})
    remote["skill"] = {"files": None}
    warns = parity.warnings(local, remote)
    text = " | ".join(w.message for w in warns)
    assert "bond_pair_stats" in text
    assert "no fragment DB" in text
    assert "dirty" in text
    assert "page_count" in text
    assert "no frontier skill" in text
    assert parity.result_exit_code(warns, None) == 0


def test_no_reference_database_on_either_host_fails() -> None:
    """Both sides equal (None) is no parity when neither host has the reference DB."""
    missing = {"database": {"present": False, "path": None}}
    diffs = parity.compare(_fp(**missing), _fp(**missing))
    assert _fails(diffs) == ["database.present"]
    assert "either host" in diffs[0].message
    assert parity.result_exit_code(diffs, None) == 1
    waived = parity.compare(_fp(**missing), _fp(**missing), waive=("database.present",))
    assert [d.severity for d in waived] == ["WAIVED"]
    assert parity.result_exit_code(waived, None) == 0


@pytest.mark.parametrize("name", ["a?b.db", "c#d.db", "e%41f.db", "g h.db"])
def test_database_path_with_uri_characters(
    tmp_path: Path, shims: dict[str, str], name: str
) -> None:
    """The read-only URI is percent-encoded: '?', '#' and '%' in a path open that file."""
    db = _make_db(tmp_path / name)
    d = parity.fingerprint(database=db, fragments=tmp_path / "no.db", **shims)["database"]
    assert "error" not in d, d
    assert d["max_rowid"]["compounds"] == 5000


def test_remote_ssh_oserror_is_a_probe_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_ssh(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError(2, "No such file or directory: 'ssh'")

    monkeypatch.setattr(parity, "_ssh", no_ssh)
    with pytest.raises(parity.ProbeError, match="ssh"):
        parity.check_remote("sheldon", "/abs/ailsa")


def test_probe_error_is_exit_two() -> None:
    assert parity.result_exit_code([], "boom") == 2


def test_soft_probe_errors_are_collected_not_dropped() -> None:
    """A section that failed soft is a probe failure on either side, never "no difference"."""
    local = _fp(**{"database": {"error": "DatabaseError: file is not a database"}})
    remote = _fp(**{"database": {"error": "DatabaseError: disk I/O error"}})
    assert _fails(parity.compare(local, remote)) == []  # nothing left to compare ...
    errs = parity.probe_errors(local, "local") + parity.probe_errors(remote, "remote")
    assert errs == [  # ... so the errors themselves must decide
        "local database.error: DatabaseError: file is not a database",
        "remote database.error: DatabaseError: disk I/O error",
    ]
    per_table = _fp(**{"database.max_rowid": {"compounds": {"error": "OperationalError: x"}}})
    assert parity.probe_errors(per_table, "remote") == [
        "remote database.max_rowid.compounds.error: OperationalError: x"
    ]
    tool = _fp(**{"tools.claude": {"error": "OSError: y"}})
    assert parity.probe_errors(tool, "local") == ["local tools.claude.error: OSError: y"]
    assert parity.probe_errors(_fp(), "local") == []


def _db_with_unreadable_table(path: Path) -> Path:
    """A reference DB with a virtual table whose module this host does not have."""
    _make_db(path)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA writable_schema=ON")
    conn.execute(
        "INSERT INTO sqlite_master VALUES "
        "('table', 'vt', 'vt', 0, 'CREATE VIRTUAL TABLE vt USING nosuchmodule(x)')"
    )
    conn.commit()
    conn.close()
    return path


def test_unreadable_table_keeps_the_database_section(tmp_path: Path, shims: dict[str, str]) -> None:
    db = _db_with_unreadable_table(tmp_path / "vt.db")
    d = parity.fingerprint(database=db, fragments=tmp_path / "no.db", **shims)["database"]
    assert "error" not in d  # one bad table does not hide the whole section
    assert d["max_rowid"]["compounds"] == 5000
    assert "error" in d["max_rowid"]["vt"]
    assert "error" in d["empty_errors"]["vt"]
    assert d["empty_tables"] == ["bond_pair_stats"]
    fp = {"database": d}
    assert any("database.max_rowid.vt.error" in e for e in parity.probe_errors(fp, "local"))


def _fake_remote_ailsa(root: Path, fingerprint: dict[str, Any]) -> Path:
    payload = root / "fp.json"
    payload.write_text(json.dumps(fingerprint))
    script = root / "bin" / "ailsa"
    script.write_text(f'#!/bin/sh\ncat "{payload}"\n')
    script.chmod(0o755)
    return script


def test_remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "remote"
    ssh_bin = install_fake_ssh(tmp_path / "sshbin", root)
    monkeypatch.setenv("PATH", f"{ssh_bin}:/usr/bin:/bin")
    script = _fake_remote_ailsa(root, _fp())
    assert parity.check_remote("sheldon", str(script)) == _fp()
    with pytest.raises(parity.ProbeError):
        parity.check_remote("unreachable", str(script))
    with pytest.raises(parity.ProbeError, match="absolute"):
        parity.check_remote("sheldon", "ailsa")
    with pytest.raises(parity.ProbeError):
        parity.check_remote("bad alias;", str(script))


# ---------------------------------------------------------------- CLI


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Fake ssh on PATH; the local fingerprint is pinned to ``_fp()``."""
    root = tmp_path / "remote"
    ssh_bin = install_fake_ssh(tmp_path / "sshbin", root)
    monkeypatch.setenv("PATH", f"{ssh_bin}:/usr/bin:/bin")
    monkeypatch.setattr(parity, "fingerprint", lambda **kw: _fp())
    return root, _fake_remote_ailsa(root, _fp())


def _run(args: list[str]) -> Any:
    from click.testing import CliRunner

    from ailsa.cli.main import cli

    return CliRunner().invoke(cli, ["parity", *args])


def _remote_with(root: Path, **over: Any) -> Path:
    return _fake_remote_ailsa(root, _fp(**over))


def test_cli_equal_exit_zero(cli_env: tuple[Path, Path]) -> None:
    root, script = cli_env
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", str(script)])
    assert res.exit_code == 0, res.output
    assert "parity: 0 FAIL, 0 WAIVED" in res.output


def test_cli_one_fail_exit_one(cli_env: tuple[Path, Path]) -> None:
    root, _ = cli_env
    script = _remote_with(root, **{"tools.lsd.version": "3.4.9"})
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", str(script)])
    assert res.exit_code == 1
    assert "FAIL tools.lsd.version: local=\"3.5.3\" remote=\"3.4.9\"" in res.output


def test_cli_waived_plus_other_fail(cli_env: tuple[Path, Path], tmp_path: Path) -> None:
    root, _ = cli_env
    script = _remote_with(root, **{"libraries.rdkit": "2026.03.3", "python.version": "3.12.12"})
    out = tmp_path / "result.json"
    res = _run(
        [
            "check", "--remote", "sheldon", "--remote-ailsa", str(script),
            "--waive", "libraries.rdkit", "--out", str(out),
        ]
    )
    assert res.exit_code == 1
    assert "WAIVED libraries.rdkit" in res.output
    assert "FAIL python.version" in res.output
    assert json.loads(out.read_text())["waived"][0]["field"] == "libraries.rdkit"


def test_cli_only_waived_exit_zero_json(cli_env: tuple[Path, Path]) -> None:
    root, _ = cli_env
    script = _remote_with(root, **{"python.version": "3.12.12"})
    res = _run(
        [
            "check", "--remote", "sheldon", "--remote-ailsa", str(script),
            "--waive", "python.version", "--format", "json",
        ]
    )
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert data["exit_code"] == 0 and data["fail"] == []
    assert data["waived"][0]["field"] == "python.version"


def test_cli_unreachable_exit_two(cli_env: tuple[Path, Path]) -> None:
    _, script = cli_env
    res = _run(["check", "--remote", "unreachable", "--remote-ailsa", str(script)])
    assert res.exit_code == 2
    assert "probe failed" in res.output


def test_cli_probe_error_on_both_hosts_exit_two(
    cli_env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = cli_env
    broken = {"database": {"error": "DatabaseError: file is not a database"}}
    monkeypatch.setattr(parity, "fingerprint", lambda **kw: _fp(**broken))
    script = _remote_with(root, **broken)
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", str(script)])
    assert res.exit_code == 2, res.output
    assert "probe failed" in res.output
    assert "local database.error" in res.output and "remote database.error" in res.output


def test_cli_probe_error_on_one_host_exit_two_with_its_text(cli_env: tuple[Path, Path]) -> None:
    root, _ = cli_env
    script = _remote_with(root, **{"tools.claude": {"error": "OSError: no claude"}})
    res = _run(
        ["check", "--remote", "sheldon", "--remote-ailsa", str(script), "--format", "json"]
    )
    assert res.exit_code == 2
    data = json.loads(res.output)
    assert data["exit_code"] == 2
    assert "remote tools.claude.error: OSError: no claude" in data["probe_error"]


def test_cli_no_database_anywhere_fails(
    cli_env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _ = cli_env
    missing = {"database": {"present": False, "path": None}}
    monkeypatch.setattr(parity, "fingerprint", lambda **kw: _fp(**missing))
    script = _remote_with(root, **missing)
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", str(script)])
    assert res.exit_code == 1, res.output
    assert "FAIL database.present" in res.output and "either host" in res.output


def test_cli_ssh_missing_exit_two(
    cli_env: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, script = cli_env

    def no_ssh(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError(2, "No such file or directory: 'ssh'")

    monkeypatch.setattr(parity, "_ssh", no_ssh)
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", str(script)])
    assert res.exit_code == 2
    assert "probe failed" in res.output


def test_cli_relative_remote_ailsa_exit_two(cli_env: tuple[Path, Path]) -> None:
    res = _run(["check", "--remote", "sheldon", "--remote-ailsa", "ailsa"])
    assert res.exit_code == 2


def test_cli_unknown_waiver_refused(cli_env: tuple[Path, Path]) -> None:
    _, script = cli_env
    res = _run(
        ["check", "--remote", "sheldon", "--remote-ailsa", str(script), "--waive", "no.such"]
    )
    assert res.exit_code == 2


def test_cli_fingerprint_json(tmp_path: Path, shims: dict[str, str]) -> None:
    db = _make_db(tmp_path / "r.db")
    res = _run(
        [
            "fingerprint", "--database", str(db), "--fragments", str(tmp_path / "no.db"),
            "--claude-bin", shims["claude_bin"], "--lsd", shims["lsd"],
            "--outlsd", shims["outlsd"],
        ]
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["database"]["max_rowid"]["compounds"] == 5000


def test_registry_and_exclusion() -> None:
    from ailsa.cli.main import _COMMANDS
    from ailsa.record import toolrec

    assert _COMMANDS["parity"] == "ailsa.cli.parity:parity"
    assert "parity" in toolrec.EXCLUDED
