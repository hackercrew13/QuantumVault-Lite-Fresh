from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

import app.db as db_module
from app.db import connect, initialize_database


def test_connection_can_be_used_and_closed_from_worker_thread(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))
    connection = connect()

    def query_and_close():
        value = connection.execute("SELECT 1").fetchone()[0]
        connection.close()
        return value

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            assert executor.submit(query_and_close).result() == 1
    finally:
        connection.close()


def test_initial_migration_is_idempotent_and_preserves_data(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))

    initialize_database()
    connection = connect()
    try:
        versions = connection.execute(
            "SELECT version FROM schema_version ORDER BY version"
        ).fetchall()
        assert [row["version"] for row in versions] == [1]
        connection.execute(
            "INSERT INTO users(id, email, name, password_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("user-1", "migration@example.test", "Migration Test", "hash", "2026-01-01"),
        )
        connection.commit()
    finally:
        connection.close()

    initialize_database()
    connection = connect()
    try:
        assert connection.execute(
            "SELECT email FROM users WHERE id = ?", ("user-1",)
        ).fetchone()["email"] == "migration@example.test"
        assert connection.execute(
            "SELECT COUNT(*) AS count FROM schema_version"
        ).fetchone()["count"] == 1
    finally:
        connection.close()


def test_newer_schema_version_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))
    initialize_database()
    connection = connect()
    try:
        connection.execute(
            "INSERT INTO schema_version(version) VALUES (?)",
            (len(db_module.MIGRATIONS) + 1,),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(RuntimeError, match="newer than supported"):
        initialize_database()


def test_malformed_schema_version_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))
    initialize_database()
    connection = connect()
    try:
        connection.execute("INSERT INTO schema_version(version) VALUES ('invalid')")
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(RuntimeError, match="Invalid database schema version"):
        initialize_database()


def test_failed_migration_rolls_back_ddl_and_version(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(
        db_module,
        "MIGRATIONS",
        ("CREATE TABLE partial_change (id INTEGER PRIMARY KEY);\nINVALID SQL;\n",),
    )

    with pytest.raises(sqlite3.OperationalError):
        initialize_database()

    connection = connect()
    try:
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE name = 'partial_change'"
        ).fetchone() is None
        assert connection.execute(
            "SELECT COUNT(*) AS count FROM schema_version"
        ).fetchone()["count"] == 0
    finally:
        connection.close()