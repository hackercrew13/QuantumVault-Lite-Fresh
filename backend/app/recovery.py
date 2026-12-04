import argparse
import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
from getpass import getpass
from pathlib import Path, PurePosixPath, PureWindowsPath

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from dotenv import load_dotenv

from .config import get_settings
from .db import MIGRATIONS

BACKUP_MAGIC = b"QVLTBACKUP1"
SALT_SIZE = 16
NONCE_SIZE = 12
TAG_SIZE = 16
CHUNK_SIZE = 1024 * 1024
DATABASE_NAME = "quantumvault.sqlite3"


def _validate_passphrase(passphrase: str) -> None:
    if len(passphrase) < 16:
        raise ValueError("Backup passphrases must contain at least 16 characters.")


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    _validate_passphrase(passphrase)
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(
        passphrase.encode("utf-8")
    )


def _add_tar_file(archive: tarfile.TarFile, source: Path, name: str) -> None:
    info = tarfile.TarInfo(name)
    info.size = source.stat().st_size
    info.mode = 0o600
    with source.open("rb") as stream:
        archive.addfile(info, stream)


def create_backup(data_dir: Path, output_path: Path, passphrase: str) -> Path:
    data_dir = data_dir.expanduser().resolve()
    output_path = output_path.expanduser()
    if output_path.is_symlink():
        raise FileExistsError(f"Backup destination must not be a symbolic link: {output_path}")
    output_path = output_path.resolve()
    database_path = data_dir / DATABASE_NAME
    storage_path = data_dir / "storage"
    if not database_path.is_file() or database_path.is_symlink():
        raise FileNotFoundError(f"Database not found: {database_path}")
    if not storage_path.is_dir() or storage_path.is_symlink():
        raise FileNotFoundError(f"Storage directory not found: {storage_path}")
    if output_path.is_relative_to(data_dir):
        raise ValueError("The backup file must be outside the application data directory.")
    if output_path.exists():
        raise FileExistsError(f"Backup already exists: {output_path}")
    _validate_passphrase(passphrase)
    output_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="qv-backup-") as work_dir_name:
        work_dir = Path(work_dir_name)
        snapshot_path = work_dir / DATABASE_NAME
        archive_path = work_dir / "payload.tar.gz"
        with sqlite3.connect(database_path) as source, sqlite3.connect(
            snapshot_path
        ) as snapshot:
            source.backup(snapshot)

        with tarfile.open(archive_path, mode="w:gz") as archive:
            _add_tar_file(archive, snapshot_path, DATABASE_NAME)
            storage_info = tarfile.TarInfo("storage")
            storage_info.type = tarfile.DIRTYPE
            storage_info.mode = 0o700
            archive.addfile(storage_info)
            for entry in sorted(storage_path.iterdir()):
                if entry.is_symlink() or not entry.is_file():
                    raise ValueError(f"Unexpected entry in storage directory: {entry.name}")
                if not entry.name or entry.name in {".", ".."} or "\\" in entry.name:
                    raise ValueError(f"Unsafe storage file name: {entry.name!r}")
                _add_tar_file(archive, entry, f"storage/{entry.name}")

        salt = os.urandom(SALT_SIZE)
        nonce = os.urandom(NONCE_SIZE)
        header = BACKUP_MAGIC + salt + nonce
        encryptor = Cipher(algorithms.AES(_derive_key(passphrase, salt)), modes.GCM(nonce)).encryptor()
        encryptor.authenticate_additional_data(header)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".qv-backup-", dir=output_path.parent, delete=False
            ) as encrypted:
                temporary_path = Path(encrypted.name)
                os.chmod(temporary_path, 0o600)
                encrypted.write(header)
                with archive_path.open("rb") as archive_stream:
                    while chunk := archive_stream.read(CHUNK_SIZE):
                        encrypted.write(encryptor.update(chunk))
                encrypted.write(encryptor.finalize())
                encrypted.write(encryptor.tag)
                encrypted.flush()
                os.fsync(encrypted.fileno())
            os.link(temporary_path, output_path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    return output_path


def _decrypt_backup(backup_path: Path, archive_path: Path, passphrase: str) -> None:
    with backup_path.open("rb") as source:
        size = backup_path.stat().st_size
        header_size = len(BACKUP_MAGIC) + SALT_SIZE + NONCE_SIZE
        if size < header_size + TAG_SIZE:
            raise ValueError("Backup file is truncated.")
        header = source.read(header_size)
        if len(header) != header_size or not header.startswith(BACKUP_MAGIC):
            raise ValueError("Backup file has an unsupported format.")
        salt_start = len(BACKUP_MAGIC)
        salt = header[salt_start : salt_start + SALT_SIZE]
        nonce = header[salt_start + SALT_SIZE :]
        source.seek(-TAG_SIZE, os.SEEK_END)
        tag = source.read(TAG_SIZE)
        encrypted_size = size - header_size - TAG_SIZE
        source.seek(header_size)

        decryptor = Cipher(
            algorithms.AES(_derive_key(passphrase, salt)), modes.GCM(nonce, tag)
        ).decryptor()
        decryptor.authenticate_additional_data(header)
        try:
            with archive_path.open("xb") as archive:
                remaining = encrypted_size
                while remaining:
                    chunk = source.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        raise ValueError("Backup file is truncated.")
                    remaining -= len(chunk)
                    archive.write(decryptor.update(chunk))
                archive.write(decryptor.finalize())
        except InvalidTag as exc:
            archive_path.unlink(missing_ok=True)
            raise ValueError(
                "Backup authentication failed; check the passphrase and archive integrity."
            ) from exc
        except Exception:
            archive_path.unlink(missing_ok=True)
            raise


def _safe_storage_name(name: str) -> str:
    path = PurePosixPath(name)
    windows_path = PureWindowsPath(name)
    if (
        len(path.parts) != 2
        or path.parts[0] != "storage"
        or path.is_absolute()
        or windows_path.is_absolute()
        or windows_path.drive
        or path.parts[1] in {"", ".", ".."}
        or "\\" in path.parts[1]
    ):
        raise ValueError(f"Unsafe path in backup: {name!r}")
    return path.parts[1]


def _extract_archive(archive_path: Path, destination: Path) -> None:
    database_seen = False
    storage_seen = False
    storage_names: set[str] = set()
    storage_path = destination / "storage"
    try:
        with tarfile.open(archive_path, mode="r:gz") as archive:
            for member in archive:
                if member.name == DATABASE_NAME and member.isreg() and not database_seen:
                    target = destination / DATABASE_NAME
                    source = archive.extractfile(member)
                    if source is None:
                        raise ValueError("Backup database entry is unreadable.")
                    with source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
                    os.chmod(target, 0o600)
                    database_seen = True
                elif member.name == "storage" and member.isdir() and not storage_seen:
                    storage_path.mkdir(mode=0o700)
                    storage_seen = True
                elif member.isreg():
                    filename = _safe_storage_name(member.name)
                    if not storage_seen or filename in storage_names:
                        raise ValueError(f"Unexpected or duplicate entry in backup: {member.name!r}")
                    source = archive.extractfile(member)
                    if source is None:
                        raise ValueError(f"Backup entry is unreadable: {member.name!r}")
                    target = storage_path / filename
                    with source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
                    os.chmod(target, 0o600)
                    storage_names.add(filename)
                else:
                    raise ValueError(f"Unsupported entry in backup: {member.name!r}")
    except tarfile.TarError as exc:
        raise ValueError("Backup payload is not a valid tar archive.") from exc

    if not database_seen or not storage_seen:
        raise ValueError("Backup is missing the database or storage directory.")
    database_path = destination / DATABASE_NAME
    with sqlite3.connect(database_path) as connection:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ValueError("Restored database failed SQLite integrity_check.")
        try:
            version = connection.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_version"
            ).fetchone()[0]
        except sqlite3.Error as exc:
            raise ValueError("Restored database has no supported schema version.") from exc
        if type(version) is not int or not 1 <= version <= len(MIGRATIONS):
            raise ValueError(f"Unsupported restored database schema version: {version}.")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Restored database failed SQLite foreign_key_check.")


def restore_backup(backup_path: Path, data_dir: Path, passphrase: str) -> Path:
    backup_path = backup_path.expanduser().resolve()
    data_dir = data_dir.expanduser()
    if data_dir.is_symlink():
        raise FileExistsError(
            f"Restore destination must not be a symbolic link: {data_dir}"
        )
    data_dir = data_dir.resolve()
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    if data_dir.exists() or data_dir.is_symlink():
        raise FileExistsError(
            f"Restore destination must not exist; choose a new directory: {data_dir}"
        )
    data_dir.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="qv-restore-", dir=data_dir.parent) as work_dir_name:
        work_dir = Path(work_dir_name)
        archive_path = work_dir / "payload.tar.gz"
        _decrypt_backup(backup_path, archive_path, passphrase)
        staged_data = work_dir / "data"
        staged_data.mkdir(mode=0o700)
        _extract_archive(archive_path, staged_data)
        os.chmod(staged_data / "storage", 0o700)
        os.rename(staged_data, data_dir)
    return data_dir


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create or restore an encrypted QuantumVault SQLite/data backup."
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        help="Optional environment file used to locate the application data directory.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    backup_parser = commands.add_parser("backup")
    backup_parser.add_argument("output", type=Path)
    restore_parser = commands.add_parser("restore")
    restore_parser.add_argument("backup", type=Path)
    restore_parser.add_argument("destination", type=Path)
    args = parser.parse_args()

    try:
        if args.env_file is not None:
            if not args.env_file.is_file():
                raise FileNotFoundError(f"Environment file not found: {args.env_file}")
            load_dotenv(args.env_file, override=False)
        if args.command == "backup":
            settings = get_settings()
            passphrase = getpass("Backup passphrase (minimum 16 characters): ")
            confirmation = getpass("Confirm backup passphrase: ")
            if passphrase != confirmation:
                raise ValueError("Backup passphrases do not match.")
            path = create_backup(settings.data_dir, args.output, passphrase)
            print(f"Encrypted backup created: {path}")
        else:
            passphrase = getpass("Backup passphrase: ")
            path = restore_backup(args.backup, args.destination, passphrase)
            print(f"Backup restored to: {path}")
    except (OSError, RuntimeError, sqlite3.Error, ValueError) as exc:
        print(f"Recovery operation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
