import hashlib
import hmac
import json
import secrets
import sqlite3
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status

from .config import get_settings
from .db import get_db

SESSION_COOKIE = "qv_session"
CSRF_COOKIE = "qv_csrf"
SESSION_TTL_SECONDS = 60 * 60 * 8
PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


def client_key(request: Request, label: str) -> str:
    client_host = request.client.host if request.client else "unknown"
    return f"{label}:{client_host}"


def enforce_rate_limit(db: sqlite3.Connection, bucket: str, limit: int, window: int = 60) -> None:
    now = int(time.time())
    start = now - (now % window)
    db.execute(
        """
        INSERT INTO rate_limits(bucket, window_start, request_count) VALUES (?, ?, 1)
        ON CONFLICT(bucket) DO UPDATE SET
            window_start = excluded.window_start,
            request_count = CASE
                WHEN rate_limits.window_start = excluded.window_start
                THEN rate_limits.request_count + 1
                ELSE 1
            END
        """,
        (bucket, start),
    )
    count = db.execute(
        "SELECT request_count FROM rate_limits WHERE bucket = ?", (bucket,)
    ).fetchone()["request_count"]
    if count > limit:
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")


def make_csrf_token() -> str:
    settings = get_settings()
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(
        settings.session_secret.encode("utf-8"), nonce.encode("ascii"), hashlib.sha256
    ).hexdigest()
    return f"{nonce}.{signature}"


def require_csrf(request: Request) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("X-CSRF-Token", "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")
    try:
        nonce, provided_signature = cookie_token.rsplit(".", 1)
        nonce_bytes = nonce.encode("ascii")
    except (ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(status_code=403, detail="CSRF validation failed.") from exc
    expected_signature = hmac.new(
        get_settings().session_secret.encode("utf-8"), nonce_bytes, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(provided_signature, expected_signature):
        raise HTTPException(status_code=403, detail="CSRF validation failed.")
    origin = request.headers.get("Origin")
    if origin and origin not in get_settings().allowed_origins:
        raise HTTPException(status_code=403, detail="Request origin is not allowed.")


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        CSRF_COOKIE,
        token,
        httponly=False,
        secure=get_settings().cookie_secure,
        samesite="strict",
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )


def create_session(
    db: sqlite3.Connection, response: Response, user_id: str, csrf_token: str
) -> None:
    raw_token = secrets.token_urlsafe(48)
    expires_at = int(time.time()) + SESSION_TTL_SECONDS
    db.execute(
        "INSERT INTO sessions(token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (
            hashlib.sha256(raw_token.encode("ascii")).hexdigest(),
            user_id,
            expires_at,
            timestamp(),
        ),
    )
    response.set_cookie(
        SESSION_COOKIE,
        raw_token,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )
    set_csrf_cookie(response, csrf_token)


def get_current_user(
    request: Request, db: sqlite3.Connection = Depends(get_db)
) -> sqlite3.Row:
    raw_token = request.cookies.get(SESSION_COOKIE, "")
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    token_hash = hashlib.sha256(raw_token.encode("ascii", errors="ignore")).hexdigest()
    row = db.execute(
        """
        SELECT users.id, users.email, users.name, users.created_at
        FROM sessions JOIN users ON users.id = sessions.user_id
        WHERE sessions.token_hash = ? AND sessions.expires_at > ?
        """,
        (token_hash, int(time.time())),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return row


def audit(
    db: sqlite3.Connection,
    user_id: str,
    event_type: str,
    entity_id: str | None,
    details: dict[str, Any],
) -> None:
    db.execute(
        """
        INSERT INTO audit_events(id, user_id, event_type, entity_id, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            str(uuid.uuid4()),
            user_id,
            event_type,
            entity_id,
            json.dumps(details, separators=(",", ":"), sort_keys=True),
            timestamp(),
        ),
    )


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_hash(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def session_expiry() -> str:
    return (datetime.now(UTC) + timedelta(seconds=SESSION_TTL_SECONDS)).isoformat()
