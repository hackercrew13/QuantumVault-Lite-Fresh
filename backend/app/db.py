import sqlite3
from collections.abc import Generator

from .config import get_settings


INITIAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions(user_id);
CREATE TABLE IF NOT EXISTS rate_limits (
    bucket TEXT PRIMARY KEY,
    window_start INTEGER NOT NULL,
    request_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    storage_name TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    file_type TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS files_user_created_idx ON files(user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS analyses_user_created_idx ON analyses(user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS crypto_keys (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    purpose TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    public_key BLOB NOT NULL,
    encrypted_private_key BLOB NOT NULL,
    key_version INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS crypto_keys_user_idx ON crypto_keys(user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS crypto_operations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_id TEXT REFERENCES files(id) ON DELETE SET NULL,
    key_id TEXT REFERENCES crypto_keys(id) ON DELETE SET NULL,
    operation_type TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    key_version INTEGER NOT NULL,
    file_sha256 TEXT,
    encapsulation BLOB,
    salt BLOB,
    signature BLOB,
    encrypted_name TEXT,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS crypto_ops_user_created_idx ON crypto_operations(user_id, created_at DESC);
CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    analysis_id TEXT REFERENCES analyses(id) ON DELETE SET NULL,
    operation_id TEXT REFERENCES crypto_operations(id) ON DELETE SET NULL,
    original_sha256 TEXT NOT NULL,
    current_sha256 TEXT NOT NULL,
    algorithm TEXT,
    signature_status TEXT NOT NULL,
    verification_timestamp TEXT NOT NULL,
    result TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS evidence_user_created_idx ON evidence(user_id, verification_timestamp DESC);
CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    entity_id TEXT,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_user_created_idx ON audit_events(user_id, created_at DESC);
"""

MIGRATIONS = (INITIAL_SCHEMA,)


def connect() -> sqlite3.Connection:
    settings = get_settings()
    settings.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    connection = sqlite3.connect(
        settings.data_dir / "quantumvault.sqlite3",
        timeout=10,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def initialize_database() -> None:
    connection = connect()
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)"
        )
        connection.commit()
        while True:
            connection.execute("BEGIN IMMEDIATE")
            try:
                current = connection.execute(
                    "SELECT COALESCE(MAX(version), 0) AS version FROM schema_version"
                ).fetchone()["version"]
                if type(current) is not int or current < 0:
                    raise RuntimeError(f"Invalid database schema version: {current}.")
                if current > len(MIGRATIONS):
                    raise RuntimeError(
                        f"Database schema version {current} is newer than supported "
                        f"version {len(MIGRATIONS)}."
                    )
                if current == len(MIGRATIONS):
                    connection.commit()
                    break

                next_version = current + 1
                statement = ""
                for line in MIGRATIONS[current].splitlines():
                    statement += line + "\n"
                    if sqlite3.complete_statement(statement):
                        if statement.strip():
                            connection.execute(statement)
                        statement = ""
                if statement.strip():
                    raise RuntimeError(f"Migration {next_version} has an incomplete SQL statement.")
                connection.execute(
                    "INSERT INTO schema_version(version) VALUES (?)", (next_version,)
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
    finally:
        connection.close()


def get_db() -> Generator[sqlite3.Connection, None, None]:
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
