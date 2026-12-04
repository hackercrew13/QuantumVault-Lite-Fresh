import io
import sqlite3
import tarfile

import pytest

from app.db import connect, initialize_database
from app.pq import (
    CryptoProviderError,
    decrypt_private_key,
    encrypt_private_key,
)
from app.recovery import _extract_archive, create_backup, restore_backup
from app.rotate_master_key import rotate_master_key


OLD_MASTER_KEY = b"o" * 32
NEW_MASTER_KEY = b"n" * 32
BACKUP_PASSPHRASE = "a-long-backup-passphrase-2026"


def prepare_data_dir(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setenv("QV_DATA_DIR", str(data_dir))
    initialize_database()
    (data_dir / "storage").mkdir(mode=0o700)
    return data_dir


def insert_user(connection):
    connection.execute(
        "INSERT INTO users(id, email, name, password_hash, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        ("user-1", "recovery@example.test", "Recovery Test", "hash", "2026-01-01"),
    )


def insert_crypto_key(connection, key_id, user_id, envelope):
    connection.execute(
        """
        INSERT INTO crypto_keys(
            id, user_id, purpose, algorithm, public_key, encrypted_private_key,
            key_version, created_at
        ) VALUES (?, ?, 'signature', 'ML-DSA-65', ?, ?, 1, ?)
        """,
        (key_id, user_id, b"public", envelope, "2026-01-01"),
    )


def test_encrypted_backup_restores_database_and_storage(tmp_path, monkeypatch):
    data_dir = prepare_data_dir(tmp_path, monkeypatch)
    payload = b"synthetic recovered file"
    private_key = b"synthetic private key for recovery"
    encrypted_private_key = encrypt_private_key(
        private_key, "user-1", "key-1", master_key=OLD_MASTER_KEY
    )
    (data_dir / "storage" / "sample.bin").write_bytes(payload)
    connection = connect()
    try:
        insert_user(connection)
        insert_crypto_key(
            connection, "key-1", "user-1", encrypted_private_key
        )
        connection.commit()
    finally:
        connection.close()

    backup_path = create_backup(
        data_dir, tmp_path / "backup.qvb", BACKUP_PASSPHRASE
    )
    encrypted_backup = backup_path.read_bytes()
    assert payload not in encrypted_backup
    assert b"recovery@example.test" not in encrypted_backup

    restored_dir = restore_backup(
        backup_path, tmp_path / "restored-data", BACKUP_PASSPHRASE
    )
    assert (restored_dir / "storage" / "sample.bin").read_bytes() == payload
    with sqlite3.connect(restored_dir / "quantumvault.sqlite3") as restored:
        assert restored.execute(
            "SELECT email FROM users WHERE id = 'user-1'"
        ).fetchone()[0] == "recovery@example.test"
        restored_envelope = restored.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'key-1'"
        ).fetchone()[0]
    assert decrypt_private_key(
        restored_envelope, "user-1", "key-1", master_key=OLD_MASTER_KEY
    ) == private_key
    with pytest.raises(CryptoProviderError):
        decrypt_private_key(
            restored_envelope, "user-1", "key-1", master_key=NEW_MASTER_KEY
        )


def test_backup_authentication_failure_does_not_create_restore_target(
    tmp_path, monkeypatch
):
    data_dir = prepare_data_dir(tmp_path, monkeypatch)
    backup_path = create_backup(
        data_dir, tmp_path / "backup.qvb", BACKUP_PASSPHRASE
    )

    with pytest.raises(ValueError, match="Backup authentication failed"):
        restore_backup(backup_path, tmp_path / "wrong-passphrase", "wrong-passphrase")
    assert not (tmp_path / "wrong-passphrase").exists()

    tampered_path = tmp_path / "tampered.qvb"
    tampered = bytearray(backup_path.read_bytes())
    tampered[-1] ^= 1
    tampered_path.write_bytes(tampered)
    with pytest.raises(ValueError, match="Backup authentication failed"):
        restore_backup(tampered_path, tmp_path / "tampered-restore", BACKUP_PASSPHRASE)
    assert not (tmp_path / "tampered-restore").exists()


def test_restore_rejects_existing_destination_and_unsafe_archive_entry(
    tmp_path, monkeypatch
):
    data_dir = prepare_data_dir(tmp_path, monkeypatch)
    backup_path = create_backup(
        data_dir, tmp_path / "backup.qvb", BACKUP_PASSPHRASE
    )
    existing_destination = tmp_path / "existing-data"
    existing_destination.mkdir()
    with pytest.raises(FileExistsError, match="must not exist"):
        restore_backup(backup_path, existing_destination, BACKUP_PASSPHRASE)
    with pytest.raises(FileExistsError, match="Backup already exists"):
        create_backup(data_dir, backup_path, BACKUP_PASSPHRASE)

    from app.recovery import _extract_archive

    unsafe_archive = tmp_path / "unsafe.tar.gz"
    with tarfile.open(unsafe_archive, "w:gz") as archive:
        member = tarfile.TarInfo("../outside")
        member.size = len(b"unsafe")
        archive.addfile(member, io.BytesIO(b"unsafe"))
    staging = tmp_path / "staging"
    staging.mkdir()
    with pytest.raises(ValueError, match="Unsafe path"):
        _extract_archive(unsafe_archive, staging)
    assert not (tmp_path / "outside").exists()


def test_master_key_rotation_reencrypts_private_keys(tmp_path, monkeypatch):
    data_dir = prepare_data_dir(tmp_path, monkeypatch)
    private_key = b"synthetic private key material"
    envelope = encrypt_private_key(
        private_key, "user-1", "key-1", master_key=OLD_MASTER_KEY
    )
    connection = connect()
    try:
        insert_user(connection)
        insert_crypto_key(connection, "key-1", "user-1", envelope)
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(CryptoProviderError):
        rotate_master_key(
            data_dir / "quantumvault.sqlite3", b"w" * 32, NEW_MASTER_KEY
        )
    connection = connect()
    try:
        unchanged = connection.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'key-1'"
        ).fetchone()["encrypted_private_key"]
    finally:
        connection.close()
    assert bytes(unchanged) == envelope

    count = rotate_master_key(
        data_dir / "quantumvault.sqlite3", OLD_MASTER_KEY, NEW_MASTER_KEY
    )
    assert count == 1
    connection = connect()
    try:
        rotated = connection.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'key-1'"
        ).fetchone()["encrypted_private_key"]
    finally:
        connection.close()
    assert decrypt_private_key(
        bytes(rotated), "user-1", "key-1", master_key=NEW_MASTER_KEY
    ) == private_key
    with pytest.raises(CryptoProviderError):
        decrypt_private_key(
            bytes(rotated), "user-1", "key-1", master_key=OLD_MASTER_KEY
        )
    with pytest.raises(CryptoProviderError):
        decrypt_private_key(
            bytes(rotated), "another-user", "key-1", master_key=NEW_MASTER_KEY
        )


def test_master_key_rotation_is_atomic_on_invalid_envelope(tmp_path, monkeypatch):
    data_dir = prepare_data_dir(tmp_path, monkeypatch)
    good_envelope = encrypt_private_key(
        b"synthetic key", "user-1", "key-good", master_key=OLD_MASTER_KEY
    )
    bad_envelope = b"\x01" + (b"x" * 40)
    connection = connect()
    try:
        insert_user(connection)
        insert_crypto_key(connection, "key-good", "user-1", good_envelope)
        insert_crypto_key(connection, "key-bad", "user-1", bad_envelope)
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(CryptoProviderError):
        rotate_master_key(
            data_dir / "quantumvault.sqlite3", OLD_MASTER_KEY, NEW_MASTER_KEY
        )

    connection = connect()
    try:
        after_failure = connection.execute(
            "SELECT encrypted_private_key FROM crypto_keys WHERE id = 'key-good'"
        ).fetchone()["encrypted_private_key"]
    finally:
        connection.close()
    assert bytes(after_failure) == good_envelope
