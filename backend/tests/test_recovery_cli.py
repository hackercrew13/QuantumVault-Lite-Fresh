import base64
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from app.db import connect, initialize_database
from app.pq import CryptoProviderError, decrypt_private_key, encrypt_private_key


OLD_MASTER_KEY = b"o" * 32
NEW_MASTER_KEY = b"n" * 32
BACKUP_PASSPHRASE = "synthetic-cli-backup-passphrase"
BACKEND_DIR = Path(__file__).resolve().parents[1]


def write_env_file(path: Path, data_dir: Path, master_key: bytes) -> None:
    path.write_text(
        "\n".join(
            (
                f"QV_DATA_DIR={data_dir}",
                "QV_SESSION_SECRET=synthetic-cli-session-secret-at-least-32-bytes",
                f"QV_MASTER_KEY={base64.b64encode(master_key).decode()}",
                f"QV_OPENSSL_BINARY={shutil.which('openssl') or 'openssl'}",
            )
        )
        + "\n",
        encoding="utf-8",
    )
    path.chmod(0o600)


def run_cli(module: str, env_file: Path, args: list[str], input_text: str):
    child_env = os.environ.copy()
    for name in (
        "QV_DATA_DIR",
        "QV_MASTER_KEY",
        "QV_SESSION_SECRET",
        "QV_OPENSSL_BINARY",
    ):
        child_env.pop(name, None)
    child_env["PYTHONPATH"] = str(BACKEND_DIR)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            module,
            "--env-file",
            str(env_file),
            *args,
        ],
        cwd=BACKEND_DIR,
        env=child_env,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, (
        f"{module} exited {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return result


def test_backup_restore_and_rotation_clis(tmp_path, monkeypatch):
    source_dir = tmp_path / "source-data"
    monkeypatch.setenv("QV_DATA_DIR", str(source_dir))
    monkeypatch.setenv("QV_MASTER_KEY", base64.b64encode(OLD_MASTER_KEY).decode())
    monkeypatch.setenv("QV_SESSION_SECRET", "synthetic-cli-session-secret-at-least-32-bytes")
    initialize_database()
    (source_dir / "storage").mkdir(mode=0o700)
    file_payload = b"synthetic CLI recovery payload"
    (source_dir / "storage" / "sample.bin").write_bytes(file_payload)

    private_key = b"synthetic CLI private-key bytes"
    envelope = encrypt_private_key(
        private_key, "cli-user", "cli-key", master_key=OLD_MASTER_KEY
    )
    connection = connect()
    try:
        connection.execute(
            "INSERT INTO users(id,email,name,password_hash,created_at) "
            "VALUES(?,?,?,?,?)",
            ("cli-user", "cli@example.test", "CLI Test", "synthetic-hash", "2026-11-16"),
        )
        connection.execute(
            "INSERT INTO crypto_keys(id,user_id,purpose,algorithm,public_key,"
            "encrypted_private_key,key_version,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                "cli-key",
                "cli-user",
                "signature",
                "ML-DSA-65",
                b"synthetic public key",
                envelope,
                1,
                "2026-11-16",
            ),
        )
        connection.commit()
    finally:
        connection.close()

    source_env = tmp_path / "source.env"
    write_env_file(source_env, source_dir, OLD_MASTER_KEY)
    backup_path = tmp_path / "recovery.qvb"
    backup_result = run_cli(
        "app.recovery",
        source_env,
        ["backup", str(backup_path)],
        f"{BACKUP_PASSPHRASE}\n{BACKUP_PASSPHRASE}\n",
    )
    assert "Encrypted backup created" in backup_result.stdout
    assert file_payload not in backup_path.read_bytes()

    restored_dir = tmp_path / "restored-data"
    restore_result = run_cli(
        "app.recovery",
        source_env,
        ["restore", str(backup_path), str(restored_dir)],
        f"{BACKUP_PASSPHRASE}\n",
    )
    assert "Backup restored" in restore_result.stdout
    assert (restored_dir / "storage" / "sample.bin").read_bytes() == file_payload

    restored_database = restored_dir / "quantumvault.sqlite3"
    with sqlite3.connect(restored_database) as connection:
        restored_envelope = connection.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'cli-key'"
        ).fetchone()[0]
    assert decrypt_private_key(
        restored_envelope, "cli-user", "cli-key", master_key=OLD_MASTER_KEY
    ) == private_key

    restored_env = tmp_path / "restored.env"
    write_env_file(restored_env, restored_dir, OLD_MASTER_KEY)
    encoded_new_key = base64.b64encode(NEW_MASTER_KEY).decode()
    rotation_result = run_cli(
        "app.rotate_master_key",
        restored_env,
        [],
        f"{encoded_new_key}\n{encoded_new_key}\n",
    )
    assert "Re-encrypted 1 private-key envelope(s)" in rotation_result.stdout

    with sqlite3.connect(restored_database) as connection:
        rotated_envelope = connection.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'cli-key'"
        ).fetchone()[0]
    assert decrypt_private_key(
        rotated_envelope, "cli-user", "cli-key", master_key=NEW_MASTER_KEY
    ) == private_key
    with pytest.raises(CryptoProviderError):
        decrypt_private_key(
            rotated_envelope, "cli-user", "cli-key", master_key=OLD_MASTER_KEY
        )
