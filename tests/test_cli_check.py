"""Tests for ``ailsa check`` (readiness probes) on synthetic fixtures only."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from ailsa import readiness
from ailsa.database.manager import DatabaseManager
from ailsa.fragments.db import FragmentDatabaseManager
from tests.conftest import requires_shiftpred
from tests.record.conftest import make_shim

REQUIRED_IDS = [
    "ailsa",
    "lsd",
    "outlsd",
    "rdkit",
    "hosegen",
    "shiftpred",
    "reference-db",
    "reference-db-columns",
    "detection-hybridisation-data",
    "detection-neighbours-data",
    "detection-hhb-data",
    "fragment-db",
]
ALL_IDS = REQUIRED_IDS + ["python3", "nmrpipe", "skill-installed", "shiftpred-accurate"]


class _Env:
    def __init__(self, tmp: Path, bin_dir: Path) -> None:
        self.tmp = tmp
        self.bin = bin_dir
        self.db = tmp / "ref.db"
        self.frag = tmp / "frag.db"


def _make_ref_db(
    path: Path, *, hose_row: bool = True, bond_row: bool = True, sp2: int = 1, oxy: int = 1
) -> None:
    mgr = DatabaseManager(path)
    mgr.create_tables()
    mgr.close()
    conn = sqlite3.connect(path)
    if hose_row:
        conn.execute(
            "INSERT INTO hose_stats (hose_code, radius, mean, std, count, sp2_count, "
            "has_oxygen_neighbor) VALUES ('C-4;C(//)', 1, 10.0, 1.0, 5, ?, ?)",
            (sp2, oxy),
        )
    if bond_row:
        conn.execute(
            "INSERT INTO bond_pair_stats VALUES ('C2H6O', 'C', 'O', 1, 1, 1.0)",
        )
    conn.commit()
    conn.close()


def _make_old_schema_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE hose_stats (hose_code TEXT, radius INTEGER, mean REAL, std REAL, "
        "count INTEGER)"
    )
    conn.execute("INSERT INTO hose_stats VALUES ('x', 1, 1.0, 1.0, 1)")
    conn.commit()
    conn.close()


def _make_frag_db(path: Path, *, ssc_row: bool = True, bitset_row: bool = True) -> None:
    mgr = FragmentDatabaseManager(path)
    mgr.create_tables()
    mgr.close()
    conn = sqlite3.connect(path)
    if ssc_row:
        conn.execute(
            "INSERT INTO ssc (id, smiles, atom_count, shift_list, avg_shift, min_shift, "
            "max_shift) VALUES (1, 'CC', 2, '[10.0]', 10.0, 10.0, 10.0)"
        )
    if bitset_row:
        conn.execute("INSERT INTO ssc_bitset (ssc_id, bitset) VALUES (1, x'00')")
    conn.commit()
    conn.close()


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Env:
    """A fully green environment; every test breaks one thing."""
    monkeypatch.delenv("LUCY_DATABASE", raising=False)
    monkeypatch.delenv("LUCY_FRAGMENTS_DATABASE", raising=False)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    real_run = subprocess.run

    def no_mdfind(cmd, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        # The patch target is the shared subprocess module: block mdfind only, so the
        # LSD/outlsd execution probes still run the shims.
        if cmd and str(cmd[0]).endswith("mdfind"):
            raise FileNotFoundError("mdfind disabled in tests")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr("ailsa.database.finder.subprocess.run", no_mdfind)

    bin_dir = tmp_path / "bin"
    make_shim(bin_dir, "LSD", "#!/bin/sh\necho 'LSD-3.5.3'\n")
    make_shim(bin_dir, "outlsd", "#!/bin/sh\nexit 0\n")
    make_shim(bin_dir, "nmrPipe", "#!/bin/sh\nexit 0\n")
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")

    e = _Env(tmp_path, bin_dir)
    _make_ref_db(e.db)
    _make_frag_db(e.frag)
    monkeypatch.setenv("LUCY_DATABASE", str(e.db))
    monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", str(e.frag))
    monkeypatch.setattr("ailsa.prediction.hose.HOSEGEN_AVAILABLE", True)
    return e


def _run() -> tuple[dict[str, readiness.CheckItem], int]:
    items, probe_failed = readiness.run_checks()
    return {i.id: i for i in items}, readiness.exit_code(items, probe_failed)


def _assert_fail(items: dict[str, readiness.CheckItem], code: int, id_: str) -> None:
    assert code == 1
    assert items[id_].status == "fail"
    assert items[id_].fix
    assert items[id_].detail


@requires_shiftpred


def test_all_green(env: _Env) -> None:
    items, code = _run()
    assert list(items) == ALL_IDS
    for id_ in REQUIRED_IDS:
        assert items[id_].status == "ok", (id_, items[id_].detail)
    assert code == 0
    assert str(env.db) in items["reference-db"].detail
    assert "LUCY_DATABASE" in items["reference-db"].detail


def test_lsd_missing(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(readiness, "probe_lsd", lambda: {"path": None})
    items, code = _run()
    _assert_fail(items, code, "lsd")


@pytest.mark.parametrize(
    ("name", "body"),
    [
        ("LSD", b"\x00\x01garbage"),  # exec format error, like a wrong-architecture binary
        ("LSD", b"#!/bin/sh\nexit 3\n"),  # runs but prints no banner
        ("LSD", b"#!/bin/sh\nkill -9 $$\n"),  # killed by a signal
        ("outlsd", b"\x00\x01garbage"),
        ("outlsd", b"#!/bin/sh\nkill -9 $$\n"),
    ],
    ids=["lsd-exec-format", "lsd-no-banner", "lsd-signal", "outlsd-exec-format", "outlsd-signal"],
)
def test_binary_that_does_not_run_fails(env: _Env, name: str, body: bytes) -> None:
    (env.bin / name).write_bytes(body)  # the shim keeps its executable bit
    items, code = _run()
    _assert_fail(items, code, name.lower())


@requires_shiftpred


def test_outlsd_usage_exit_code_is_not_a_failure(env: _Env) -> None:
    (env.bin / "outlsd").write_text("#!/bin/sh\necho 'outlsd: usage: outlsd p'\nexit 1\n")
    items, code = _run()
    assert items["outlsd"].status == "ok" and code == 0


def test_outlsd_missing(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(readiness, "probe_outlsd", lambda: {"path": None})
    items, code = _run()
    _assert_fail(items, code, "outlsd")


def test_database_env_set_to_missing_file(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LUCY_DATABASE", str(env.tmp / "nope.db"))
    items, code = _run()
    _assert_fail(items, code, "reference-db")
    assert "LUCY_DATABASE" in items["reference-db"].detail
    assert items["reference-db-columns"].detail.startswith("not checked")
    assert items["detection-hhb-data"].detail == "not checked: reference database missing"
    assert items["detection-hybridisation-data"].status == "fail"


def test_no_reference_db_anywhere(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LUCY_DATABASE")
    items, code = _run()
    _assert_fail(items, code, "reference-db")
    assert "bundled" in items["reference-db"].detail


def test_old_schema_columns(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    old = env.tmp / "old.db"
    _make_old_schema_db(old)
    monkeypatch.setenv("LUCY_DATABASE", str(old))
    items, code = _run()
    _assert_fail(items, code, "reference-db-columns")
    assert items["detection-hybridisation-data"].status == "fail"
    assert items["detection-neighbours-data"].status == "fail"


def test_columns_present_but_zero(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    zero = env.tmp / "zero.db"
    _make_ref_db(zero, sp2=0, oxy=0)
    monkeypatch.setenv("LUCY_DATABASE", str(zero))
    items, code = _run()
    assert code == 1
    assert items["reference-db-columns"].status == "ok"
    _assert_fail(items, code, "detection-hybridisation-data")
    _assert_fail(items, code, "detection-neighbours-data")


@requires_shiftpred


def test_bond_pair_stats_empty(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = env.tmp / "nobond.db"
    _make_ref_db(empty, bond_row=False)
    monkeypatch.setenv("LUCY_DATABASE", str(empty))
    items, code = _run()
    _assert_fail(items, code, "detection-hhb-data")
    failing = [i.id for i in items.values() if i.status == "fail"]
    assert failing == ["detection-hhb-data"]


def test_fragment_env_set_to_missing_file(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", str(env.tmp / "nope.db"))
    items, code = _run()
    _assert_fail(items, code, "fragment-db")
    assert "LUCY_FRAGMENTS_DATABASE" in items["fragment-db"].detail


def test_fragment_env_set_to_empty_string(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", "")
    items, code = _run()
    _assert_fail(items, code, "fragment-db")
    assert "''" in items["fragment-db"].detail


def test_fragment_db_absent(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LUCY_FRAGMENTS_DATABASE")
    items, code = _run()
    _assert_fail(items, code, "fragment-db")


def test_fragment_db_empty_ssc(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = env.tmp / "emptyfrag.db"
    _make_frag_db(empty, ssc_row=False, bitset_row=False)
    monkeypatch.setenv("LUCY_FRAGMENTS_DATABASE", str(empty))
    items, code = _run()
    _assert_fail(items, code, "fragment-db")


def test_hosegen_unavailable(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ailsa.prediction.hose.HOSEGEN_AVAILABLE", False)
    items, code = _run()
    _assert_fail(items, code, "hosegen")


def test_missing_rdkit_is_a_missing_capability(
    env: _Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_rdkit() -> bool:
        raise ModuleNotFoundError("No module named 'rdkit'")

    monkeypatch.setattr(readiness, "_hosegen_available", no_rdkit)
    items, code = _run()
    _assert_fail(items, code, "hosegen")  # exit 1, not 2
    assert "rdkit" in items["hosegen"].detail


@requires_shiftpred


def test_shiftpred_ok_names_version_and_tier(env: _Env) -> None:
    items, code = _run()
    assert items["shiftpred"].status == "ok"
    assert "1.2.0" in items["shiftpred"].detail and "fast" in items["shiftpred"].detail
    assert code == 0


def test_shiftpred_not_importable(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "shiftpred", None)
    items, code = _run()
    _assert_fail(items, code, "shiftpred")
    assert "shiftpred@v1.2.0" in (items["shiftpred"].fix or "")


@requires_shiftpred


def test_shiftpred_checksum_mismatch(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    from ailsa.prediction import shiftpred_backend as sb

    monkeypatch.setattr(sb, "_verified", {})
    monkeypatch.setattr(sb, "MODEL_SHA256", {**sb.MODEL_SHA256, "accurate/model.pt": "0" * 64})
    items, code = _run()
    _assert_fail(items, code, "shiftpred")
    assert "accurate/model.pt" in items["shiftpred"].detail


@requires_shiftpred


def test_shiftpred_wrong_version(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    from ailsa.prediction import shiftpred_backend as sb

    monkeypatch.setattr(sb, "EXPECTED_VERSION", "9.9.9")
    items, code = _run()
    _assert_fail(items, code, "shiftpred")
    assert "1.2.0" in items["shiftpred"].detail and "9.9.9" in items["shiftpred"].detail


@requires_shiftpred


def test_shiftpred_accurate_without_torch_is_a_warning(
    env: _Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "torch", None)
    items, code = _run()
    assert items["shiftpred-accurate"].status == "warn"
    assert not items["shiftpred-accurate"].required
    assert "download.pytorch.org/whl/cpu" in (items["shiftpred-accurate"].fix or "")
    assert code == 0


class _FakeAccurate:
    """Stands in for the accurate-tier predictor; the fast tier stays real."""

    def __init__(self, mode: str) -> None:
        self.mode = mode

    def predict_from_smiles(self, smiles: str) -> object:
        from ailsa.prediction import shiftpred_backend as sb

        if self.mode == "raise":
            raise sb.ShiftpredUnavailable("accurate tier broken\nFix: reinstall")
        return object()


def _fake_accurate(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    import types

    from ailsa.prediction import shiftpred_backend as sb

    real = sb.ShiftpredPredictor
    monkeypatch.setitem(sys.modules, "torch", types.ModuleType("torch"))
    monkeypatch.setattr(
        sb,
        "ShiftpredPredictor",
        lambda tier, *a, **k: _FakeAccurate(mode) if tier == "accurate" else real(tier, *a, **k),
    )


@requires_shiftpred
def test_require_accurate_without_torch_fails(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "torch", None)
    items, code = readiness.run_checks(require_accurate=True)
    by_id = {i.id: i for i in items}
    assert readiness.exit_code(items, False) == 1
    item = by_id["shiftpred-accurate"]
    assert item.required and item.status == "fail" and item.fix and item.detail
    assert code is False


@requires_shiftpred
def test_require_accurate_predicts_is_ok(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_accurate(monkeypatch, "ok")
    items, _ = readiness.run_checks(require_accurate=True)
    by_id = {i.id: i for i in items}
    assert by_id["shiftpred-accurate"].required
    assert by_id["shiftpred-accurate"].status == "ok"
    assert readiness.exit_code(items, False) == 0


@requires_shiftpred
def test_require_accurate_unavailable_fails(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_accurate(monkeypatch, "raise")
    items, _ = readiness.run_checks(require_accurate=True)
    by_id = {i.id: i for i in items}
    assert by_id["shiftpred-accurate"].status == "fail" and by_id["shiftpred-accurate"].required
    assert readiness.exit_code(items, False) == 1


@requires_shiftpred
def test_plain_check_keeps_the_accurate_warning(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_accurate(monkeypatch, "raise")
    items, _ = readiness.run_checks()
    by_id = {i.id: i for i in items}
    assert by_id["shiftpred-accurate"].status == "warn"
    assert not by_id["shiftpred-accurate"].required
    assert readiness.exit_code(items, False) == 0


@requires_shiftpred
def test_cli_require_accurate_flag(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    monkeypatch.setitem(sys.modules, "torch", None)
    result = _invoke("--require-accurate", "--format", "json")
    assert result.exit_code == 1
    item = next(c for c in json.loads(result.output)["checks"] if c["id"] == "shiftpred-accurate")
    assert item["required"] is True and item["status"] == "fail" and item["fix"]
    plain = _invoke("--format", "json")
    assert plain.exit_code == 0
    warn = next(c for c in json.loads(plain.output)["checks"] if c["id"] == "shiftpred-accurate")
    assert warn["status"] == "warn"


def test_probe_error_gives_exit_2(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> dict:
        raise RuntimeError("kaputt")

    monkeypatch.setattr(readiness, "probe_lsd", boom)
    items, code = _run()
    assert code == 2
    assert items["lsd"].status == "fail"
    assert items["lsd"].detail == "probe error: RuntimeError: kaputt"


@requires_shiftpred


def test_nmrpipe_missing_is_only_a_warning(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    real_which = readiness.shutil.which
    monkeypatch.setattr(
        readiness.shutil, "which", lambda name: None if name == "nmrPipe" else real_which(name)
    )
    items, code = _run()
    assert items["nmrpipe"].status == "warn"
    assert items["python3"].status == "ok"
    assert code == 0


# ------------------------------------------------------------------ CLI level


def _invoke(*args: str):
    from click.testing import CliRunner

    from ailsa.cli import cli

    return CliRunner().invoke(cli, ["check", *args])


@requires_shiftpred


def test_cli_json_all_green(env: _Env) -> None:
    import json

    result = _invoke("--format", "json")
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["ok"] is True
    assert data["exit_code"] == 0
    assert [c["id"] for c in data["checks"]] == ALL_IDS
    assert set(data["checks"][0]) == {"id", "required", "status", "detail", "fix"}


def test_cli_json_missing_capability(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    monkeypatch.delenv("LUCY_FRAGMENTS_DATABASE")
    result = _invoke("--format", "json")
    assert result.exit_code == 1
    data = json.loads(result.output)
    assert data["ok"] is False
    frag = next(c for c in data["checks"] if c["id"] == "fragment-db")
    assert frag["status"] == "fail" and frag["fix"]


def test_cli_probe_error_exit_2(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> dict:
        raise RuntimeError("kaputt")

    monkeypatch.setattr(readiness, "probe_outlsd", boom)
    assert _invoke("--format", "json").exit_code == 2


@requires_shiftpred


def test_cli_text_output(env: _Env, monkeypatch: pytest.MonkeyPatch) -> None:
    ok = _invoke()
    assert ok.exit_code == 0
    assert "OK    lsd  " in ok.output
    assert ok.output.rstrip().endswith("Ready.")
    monkeypatch.delenv("LUCY_FRAGMENTS_DATABASE")
    bad = _invoke()
    assert bad.exit_code == 1
    assert "FAIL  fragment-db  " in bad.output
    assert "Fix: fragment-db: " in bad.output
    assert "NOT READY: 1 required check(s) failed." in bad.output
