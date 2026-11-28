"""EVAL-03: per-host fingerprint, comparison with explicit waivers, remote leg, CLI."""

from __future__ import annotations

import platform
import sqlite3
import subprocess
from pathlib import Path

import pytest

from ailsa.record import env, parity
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
