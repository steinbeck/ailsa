"""Tests for the additive ``coconut_removed`` table."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ailsa.database import DatabaseManager
from ailsa.database.schema import ensure_coconut_removed_table


def test_removed_table_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "x.db"
    with DatabaseManager(db_path) as db:
        db.create_tables()
        db.connection.execute("UPDATE schema_meta SET value = '7' WHERE key = 'schema_version'")
        db.connection.commit()

    conn = sqlite3.connect(db_path)
    try:
        assert ensure_coconut_removed_table(conn) is True
        assert ensure_coconut_removed_table(conn) is False
        names = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE name LIKE '%coconut_removed%' "
                "AND name NOT LIKE 'sqlite_autoindex%'"
            )
        }
        assert names == {"coconut_removed", "idx_coconut_removed_block1"}
        cols = [r[1] for r in conn.execute("PRAGMA table_info(coconut_removed)")]
        assert cols == [
            "coconut_id",
            "molecule_id",
            "inchi_key",
            "inchi_key_block1",
            "issue",
            "reason",
            "source_list",
            "via_constitution",
        ]
        version = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()
        assert version == ("7",)
    finally:
        conn.close()
