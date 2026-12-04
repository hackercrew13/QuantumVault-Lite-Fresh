import argparse
import base64
import hmac
import sqlite3
import sys
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv

from .config import get_settings
from .pq import decrypt_private_key, encrypt_private_key


def rotate_master_key(
    database_path: Path, old_master_key: bytes, new_master_key: bytes
) -> int:
    if len(old_master_key) != 32 or len(new_master_key) != 32:
        raise ValueError("Master keys must each be exactly 32 bytes.")
    if hmac.compare_digest(old_master_key, new_master_key):
        raise ValueError("The new master key must differ from the current key.")
    if not database_path.is_file():
        raise FileNotFoundError(f"Database not found: {database_path}")

    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            "SELECT id, user_id, encrypted_private_key FROM crypto_keys ORDER BY id"
        ).fetchall()
        replacements = [
            (
                encrypt_private_key(
                    decrypt_private_key(
                        bytes(row["encrypted_private_key"]),
                        row["user_id"],
                        row["id"],
                        master_key=old_master_key,
                    ),
                    row["user_id"],
                    row["id"],
                    master_key=new_master_key,
                ),
                row["id"],
                row["user_id"],
            )
            for row in rows
        ]
        connection.executemany(
            """
            UPDATE crypto_keys SET encrypted_private_key = ?
            WHERE id = ? AND user_id = ?
            """,
            replacements,
        )
        connection.commit()
        return len(replacements)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def decode_master_key(value: str, label: str) -> bytes:
    try:
        key = base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise ValueError(f"{label} must be valid base64.") from exc
    if len(key) != 32:
        raise ValueError(f"{label} must decode to exactly 32 bytes.")
    return key


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Re-encrypt all stored private-key envelopes with a new master key."
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        help="Optional environment file containing the current QV_MASTER_KEY and app settings.",
    )
    args = parser.parse_args()

    try:
        if args.env_file is not None:
            if not args.env_file.is_file():
                raise FileNotFoundError(f"Environment file not found: {args.env_file}")
            load_dotenv(args.env_file, override=False)
        settings = get_settings()

        first = getpass("New QV_MASTER_KEY (base64 for 32 random bytes): ")
        second = getpass("Confirm new QV_MASTER_KEY: ")
        if not hmac.compare_digest(first, second):
            raise ValueError("The new master key entries do not match.")
        new_master_key = decode_master_key(first, "New QV_MASTER_KEY")
        count = rotate_master_key(
            settings.data_dir / "quantumvault.sqlite3",
            settings.master_key,
            new_master_key,
        )
    except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
        print(f"Master-key rotation failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Re-encrypted {count} private-key envelope(s). "
        "Update QV_MASTER_KEY to the new value before restarting the API."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
