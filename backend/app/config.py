import base64
import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    session_secret: str
    master_key: bytes
    openssl_binary: str
    cookie_secure: bool
    allowed_origins: tuple[str, ...]
    allowed_binary_extensions: tuple[str, ...]
    max_upload_bytes: int


def get_settings() -> Settings:
    project_data = Path(__file__).resolve().parents[1] / "data"
    data_dir = Path(os.environ.get("QV_DATA_DIR", str(project_data))).expanduser().resolve()
    session_secret = os.environ.get("QV_SESSION_SECRET", "")
    encoded_master_key = os.environ.get("QV_MASTER_KEY", "")
    if not session_secret or len(session_secret.encode("utf-8")) < 32:
        raise RuntimeError("QV_SESSION_SECRET must be set to at least 32 bytes.")
    if not encoded_master_key:
        raise RuntimeError("QV_MASTER_KEY must be set to a base64-encoded 32-byte key.")
    try:
        master_key = base64.b64decode(encoded_master_key, validate=True)
    except ValueError as exc:
        raise RuntimeError("QV_MASTER_KEY must be valid base64.") from exc
    if len(master_key) != 32:
        raise RuntimeError("QV_MASTER_KEY must decode to exactly 32 bytes.")

    openssl_setting = os.environ.get("QV_OPENSSL_BINARY", "openssl")
    openssl_binary = shutil.which(openssl_setting)
    if not openssl_binary:
        raise RuntimeError("OpenSSL executable was not found; set QV_OPENSSL_BINARY.")

    origins = tuple(
        origin.strip()
        for origin in os.environ.get(
            "QV_ALLOWED_ORIGINS",
            "http://localhost:5174,http://127.0.0.1:5174,http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )
    extensions = tuple(
        extension.strip().lower()
        for extension in os.environ.get("QV_ALLOWED_BINARY_EXTENSIONS", "").split(",")
        if extension.strip()
    )
    max_upload_bytes = int(os.environ.get("QV_MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
    if not 1 <= max_upload_bytes <= 100 * 1024 * 1024:
        raise RuntimeError("QV_MAX_UPLOAD_BYTES must be between 1 byte and 100 MiB.")

    return Settings(
        data_dir=data_dir,
        session_secret=session_secret,
        master_key=master_key,
        openssl_binary=openssl_binary,
        cookie_secure=os.environ.get("QV_COOKIE_SECURE", "true").lower() not in {"0", "false", "no"},
        allowed_origins=origins,
        allowed_binary_extensions=extensions,
        max_upload_bytes=max_upload_bytes,
    )
