import csv
import hashlib
import io
import json
import logging
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from starlette import status

from .analysis import analyze, identify_file, safe_filename
from .config import get_settings
from .db import get_db, initialize_database
from .pq import (
    CryptoProviderError,
    aes_gcm_decrypt,
    aes_gcm_encrypt,
    b64,
    check_provider,
    decapsulate,
    decrypt_private_key,
    encapsulate,
    generate_keypair,
    hkdf_file_key,
    sha256,
    sign,
    verify,
)
from .schemas import CreateKeyRequest, LoginRequest, RegisterRequest, SignRequest
from .security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    audit,
    client_key,
    create_session,
    enforce_rate_limit,
    get_current_user,
    make_csrf_token,
    password_hash,
    require_csrf,
    set_csrf_cookie,
    timestamp,
    verify_password,
)

logging.basicConfig(level=os.environ.get("QV_LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("quantumvault")

API_REQUESTS_PER_MINUTE = 120
UPLOAD_REQUESTS_PER_MINUTE = 10
CRYPTO_REQUESTS_PER_MINUTE = 30
REPORT_REQUESTS_PER_MINUTE = 10


def enforce_api_rate_limits(
    request: Request, db: sqlite3.Connection = Depends(get_db)
) -> None:
    path = request.url.path
    if not path.startswith("/api/"):
        return

    bucket = client_key(request, "api")
    enforce_rate_limit(db, bucket, API_REQUESTS_PER_MINUTE)
    if request.method == "POST" and path == "/api/files":
        enforce_rate_limit(
            db, client_key(request, "upload"), UPLOAD_REQUESTS_PER_MINUTE
        )
    if request.method == "POST" and path.startswith("/api/crypto/"):
        enforce_rate_limit(
            db, client_key(request, "crypto"), CRYPTO_REQUESTS_PER_MINUTE
        )
    if request.method == "GET" and (
        path.endswith("/report.pdf") or path.startswith("/api/analytics/export.")
    ):
        enforce_rate_limit(
            db, client_key(request, "report"), REPORT_REQUESTS_PER_MINUTE
        )


class UploadRequestTooLarge(Exception):
    pass


class UploadSizeLimitMiddleware:
    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes + 1024 * 1024

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/api/files" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise UploadRequestTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except UploadRequestTooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send):
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store")],
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": b'{"detail":"Request exceeds the configured upload limit."}',
            }
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    (settings.data_dir / "storage").mkdir(mode=0o700, exist_ok=True)
    initialize_database()
    check_provider()
    logger.info("QuantumVault API ready; data_dir=%s", settings.data_dir)
    yield


app = FastAPI(
    title="QuantumVault Lite API",
    description="Research prototype API for authenticated file analysis and standardized cryptographic workflows.",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
    dependencies=[Depends(enforce_api_rate_limits)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().allowed_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)
app.add_middleware(UploadSizeLimitMiddleware, max_bytes=get_settings().max_upload_bytes)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def sanitized_server_error(_: Request, exc: Exception):
    logger.exception("Unhandled API error", exc_info=exc)
    return Response(
        content='{"detail":"Internal server error."}',
        status_code=500,
        media_type="application/json",
    )


def storage_directory() -> Path:
    directory = get_settings().data_dir / "storage"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def owned_file(db: sqlite3.Connection, file_id: str, user_id: str) -> sqlite3.Row:
    record = db.execute(
        "SELECT * FROM files WHERE id = ? AND user_id = ?", (file_id, user_id)
    ).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="File not found.")
    return record


def owned_key(db: sqlite3.Connection, key_id: str, user_id: str) -> sqlite3.Row:
    record = db.execute(
        "SELECT * FROM crypto_keys WHERE id = ? AND user_id = ?", (key_id, user_id)
    ).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="Cryptographic key not found.")
    return record


def parse_date(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{field} must be an ISO date (YYYY-MM-DD).") from exc


def exclusive_date_end(value: str) -> str:
    return f"{(date.fromisoformat(value) + timedelta(days=1)).isoformat()}T00:00:00"


def validate_date_range(start: str | None, end: str | None) -> None:
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to.")


def filtered_files_query(
    user_id: str,
    search: str | None,
    file_status: str | None,
    date_from: str | None,
    date_to: str | None,
) -> tuple[str, list[Any]]:
    clauses = ["files.user_id = ?"]
    values: list[Any] = [user_id]
    if search:
        clauses.append("files.original_name LIKE ?")
        values.append(f"%{search[:100]}%")
    if file_status:
        clauses.append("files.status = ?")
        values.append(file_status)
    if date_from:
        clauses.append("files.created_at >= ?")
        values.append(f"{date_from}T00:00:00")
    if date_to:
        clauses.append("files.created_at < ?")
        values.append(exclusive_date_end(date_to))
    return " AND ".join(clauses), values


def pdf_report(title: str, lines: list[str]) -> bytes:
    buffer = io.BytesIO()
    document = canvas.Canvas(buffer, pagesize=letter, pageCompression=1)
    width, height = letter
    document.setTitle(title)
    document.setFont("Helvetica-Bold", 16)
    document.drawString(48, height - 52, title[:100])
    document.setFont("Helvetica", 9)
    y = height - 82
    for line in lines:
        if y < 48:
            document.showPage()
            document.setFont("Helvetica", 9)
            y = height - 48
        document.drawString(48, y, line.encode("latin-1", errors="replace").decode("latin-1")[:120])
        y -= 15
    document.save()
    return buffer.getvalue()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ready", "cryptography": "OpenSSL ML-KEM-768 and ML-DSA-65"}


@app.get("/api/auth/csrf")
def csrf_token(response: Response) -> dict[str, str]:
    token = make_csrf_token()
    set_csrf_cookie(response, token)
    return {"csrf_token": token}


@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: sqlite3.Connection = Depends(get_db),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    enforce_rate_limit(db, client_key(request, "register"), 5)
    user_id = str(uuid.uuid4())
    try:
        db.execute(
            "INSERT INTO users(id, email, name, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, payload.email, payload.name, password_hash(payload.password), timestamp()),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="An account with that email already exists.") from exc
    token = make_csrf_token()
    create_session(db, response, user_id, token)
    audit(db, user_id, "account_registered", user_id, {})
    return {
        "id": user_id,
        "email": payload.email,
        "name": payload.name,
        "csrf_token": token,
    }


@app.post("/api/auth/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: sqlite3.Connection = Depends(get_db),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    enforce_rate_limit(db, client_key(request, "login"), 10)
    user = db.execute(
        "SELECT id, email, name, password_hash, created_at FROM users WHERE email = ?",
        (payload.email,),
    ).fetchone()
    if user is None or not verify_password(user["password_hash"] if user else "", payload.password):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    token = make_csrf_token()
    create_session(db, response, user["id"], token)
    audit(db, user["id"], "account_login", user["id"], {})
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "csrf_token": token,
    }


@app.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    db: sqlite3.Connection = Depends(get_db),
    _: None = Depends(require_csrf),
) -> dict[str, str]:
    raw_token = request.cookies.get(SESSION_COOKIE, "")
    if raw_token:
        token_hash = hashlib.sha256(raw_token.encode("ascii", errors="ignore")).hexdigest()
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="lax")
    response.delete_cookie(CSRF_COOKIE, path="/", samesite="strict")
    return {"status": "signed_out"}


@app.get("/api/auth/me")
def current_user(user: sqlite3.Row = Depends(get_current_user)) -> dict[str, Any]:
    return {key: user[key] for key in ("id", "email", "name", "created_at")}


@app.post("/api/files", status_code=status.HTTP_201_CREATED)
def upload_file(
    upload: UploadFile = File(...),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    settings = get_settings()
    try:
        filename = safe_filename(upload.filename or "")
        content = bytearray()
        while chunk := upload.file.read(64 * 1024):
            if len(content) + len(chunk) > settings.max_upload_bytes:
                raise HTTPException(status_code=413, detail="File exceeds the configured upload limit.")
            content.extend(chunk)
        if not content:
            raise HTTPException(status_code=422, detail="Empty files are not accepted.")
        data = bytes(content)
        file_type, archive = identify_file(filename, data, settings.allowed_binary_extensions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        upload.file.close()

    file_id = str(uuid.uuid4())
    analysis_id = str(uuid.uuid4())
    storage_name = f"{uuid.uuid4().hex}.blob"
    storage_path = storage_directory() / storage_name
    storage_path.write_bytes(data)
    os.chmod(storage_path, 0o600)
    file_hash = sha256(data)
    result = analyze(data, filename, file_type, archive)
    created_at = timestamp()
    db.execute(
        """
        INSERT INTO files(id, user_id, original_name, storage_name, sha256, size_bytes, file_type, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (file_id, user["id"], filename, storage_name, file_hash, len(data), file_type, "completed", created_at),
    )
    db.execute(
        "INSERT INTO analyses(id, user_id, file_id, status, result_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (analysis_id, user["id"], file_id, "completed", json.dumps(result), created_at),
    )
    audit(db, user["id"], "file_uploaded_and_analyzed", file_id, {"sha256": file_hash, "file_type": file_type})
    logger.info("file_analyzed user_id=%s file_id=%s type=%s", user["id"], file_id, file_type)
    return {
        "id": file_id,
        "analysis_id": analysis_id,
        "name": filename,
        "sha256": file_hash,
        "size_bytes": len(data),
        "file_type": file_type,
        "status": "completed",
        "analysis": result,
        "created_at": created_at,
    }


@app.get("/api/files")
def list_files(
    search: str | None = Query(default=None, max_length=100),
    file_status: str | None = Query(default=None, alias="status", max_length=30),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    start = parse_date(date_from, "date_from")
    end = parse_date(date_to, "date_to")
    validate_date_range(start, end)
    where, values = filtered_files_query(user["id"], search, file_status, start, end)
    total = db.execute(f"SELECT COUNT(*) AS count FROM files WHERE {where}", values).fetchone()["count"]
    rows = db.execute(
        f"""
        SELECT id, original_name, sha256, size_bytes, file_type, status, created_at
        FROM files WHERE {where} ORDER BY created_at DESC LIMIT ? OFFSET ?
        """,
        (*values, page_size, (page - 1) * page_size),
    ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/files/{file_id}")
def file_detail(
    file_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    record = owned_file(db, file_id, user["id"])
    analysis = db.execute(
        "SELECT id, status, result_json, created_at FROM analyses WHERE file_id = ? AND user_id = ?",
        (file_id, user["id"]),
    ).fetchone()
    return {
        "id": record["id"],
        "name": record["original_name"],
        "sha256": record["sha256"],
        "size_bytes": record["size_bytes"],
        "file_type": record["file_type"],
        "status": record["status"],
        "created_at": record["created_at"],
        "analysis": {
            "id": analysis["id"],
            "status": analysis["status"],
            "result": json.loads(analysis["result_json"]),
            "created_at": analysis["created_at"],
        } if analysis else None,
    }


@app.post("/api/files/{file_id}/verify")
def verify_file_integrity(
    file_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    record = owned_file(db, file_id, user["id"])
    path = storage_directory() / record["storage_name"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    current_hash = sha256(path.read_bytes())
    result = "Verified" if current_hash == record["sha256"] else "Modified"
    analysis = db.execute(
        "SELECT id FROM analyses WHERE file_id = ? AND user_id = ?", (file_id, user["id"])
    ).fetchone()
    evidence_id = str(uuid.uuid4())
    created_at = timestamp()
    db.execute(
        """
        INSERT INTO evidence(
            id, user_id, file_id, analysis_id, operation_id, original_sha256, current_sha256,
            algorithm, signature_status, verification_timestamp, result
        ) VALUES (?, ?, ?, ?, NULL, ?, ?, 'SHA-256', 'not_applicable', ?, ?)
        """,
        (
            evidence_id,
            user["id"],
            file_id,
            analysis["id"] if analysis else None,
            record["sha256"],
            current_hash,
            created_at,
            result,
        ),
    )
    audit(db, user["id"], "file_integrity_verified", file_id, {"result": result})
    return {
        "evidence_id": evidence_id,
        "file_id": file_id,
        "original_sha256": record["sha256"],
        "current_sha256": current_hash,
        "result": result,
        "verification_timestamp": created_at,
    }


@app.get("/api/files/{file_id}/report.pdf")
def analysis_report(
    file_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> Response:
    detail = file_detail(file_id, db, user)
    result = detail["analysis"]["result"] if detail["analysis"] else {}
    lines = [
        f"File: {detail['name']}",
        f"SHA-256: {detail['sha256']}",
        f"Type: {detail['file_type']}",
        f"Status: {detail['status']}",
        f"Verdict: {result.get('verdict', 'not_assessed')}",
        f"Entropy: {result.get('entropy', 'not available')}",
        "Uploaded samples are never executed by this analysis service.",
        "Unsupported: " + ", ".join(result.get("unsupported_analysis", [])),
    ]
    return Response(
        pdf_report("QuantumVault File Analysis", lines),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="analysis-{file_id}.pdf"'},
    )


@app.post("/api/crypto/keys", status_code=status.HTTP_201_CREATED)
def create_key(
    payload: CreateKeyRequest,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    key_id = str(uuid.uuid4())
    try:
        public_key, encrypted_private_key = generate_keypair(
            payload.algorithm, user["id"], key_id
        )
    except CryptoProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    created_at = timestamp()
    db.execute(
        """
        INSERT INTO crypto_keys(id, user_id, purpose, algorithm, public_key, encrypted_private_key, key_version, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            key_id,
            user["id"],
            payload.purpose,
            payload.algorithm,
            public_key,
            encrypted_private_key,
            created_at,
        ),
    )
    audit(db, user["id"], "cryptographic_key_created", key_id, {"algorithm": payload.algorithm})
    return {
        "id": key_id,
        "purpose": payload.purpose,
        "algorithm": payload.algorithm,
        "public_key_pem": public_key.decode("ascii"),
        "key_version": 1,
        "created_at": created_at,
    }


@app.get("/api/crypto/keys")
def list_keys(
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    rows = db.execute(
        """
        SELECT id, purpose, algorithm, public_key, key_version, created_at
        FROM crypto_keys WHERE user_id = ? ORDER BY created_at DESC
        """,
        (user["id"],),
    ).fetchall()
    return {
        "items": [
            {
                "id": row["id"],
                "purpose": row["purpose"],
                "algorithm": row["algorithm"],
                "public_key_pem": bytes(row["public_key"]).decode("ascii"),
                "key_version": row["key_version"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    }


@app.get("/api/crypto/operations")
def list_crypto_operations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    total = db.execute(
        "SELECT COUNT(*) AS count FROM crypto_operations WHERE user_id = ?",
        (user["id"],),
    ).fetchone()["count"]
    rows = db.execute(
        """
        SELECT id, file_id, key_id, operation_type, algorithm, key_version,
               file_sha256, result, created_at
        FROM crypto_operations WHERE user_id = ?
        ORDER BY created_at DESC LIMIT ? OFFSET ?
        """,
        (user["id"], page_size, (page - 1) * page_size),
    ).fetchall()
    return {
        "items": [dict(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.post("/api/crypto/encrypt/{file_id}", status_code=status.HTTP_201_CREATED)
def encrypt_file(
    file_id: str,
    key_id: str = Query(min_length=1, max_length=64),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    record = owned_file(db, file_id, user["id"])
    key = owned_key(db, key_id, user["id"])
    if key["purpose"] != "kem":
        raise HTTPException(status_code=422, detail="An ML-KEM key is required.")
    source = storage_directory() / record["storage_name"]
    if not source.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    try:
        encapsulation, shared_secret = encapsulate(bytes(key["public_key"]))
        salt = os.urandom(16)
        derived_key = hkdf_file_key(shared_secret, salt)
        nonce, encrypted = aes_gcm_encrypt(derived_key, source.read_bytes())
    except CryptoProviderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    encrypted_name = f"{uuid.uuid4().hex}.qvenc"
    encrypted_path = storage_directory() / encrypted_name
    encrypted_path.write_bytes(nonce + encrypted)
    os.chmod(encrypted_path, 0o600)
    operation_id = str(uuid.uuid4())
    created_at = timestamp()
    db.execute(
        """
        INSERT INTO crypto_operations(
            id, user_id, file_id, key_id, operation_type, algorithm, file_sha256,
            key_version, encapsulation, salt, signature, encrypted_name, result, created_at
        ) VALUES (?, ?, ?, ?, 'encrypt', ?, ?, ?, ?, ?, NULL, ?, 'completed', ?)
        """,
        (
            operation_id,
            user["id"],
            file_id,
            key_id,
            "ML-KEM-768 + HKDF-SHA-256 + AES-256-GCM",
            record["sha256"],
            key["key_version"],
            encapsulation,
            salt,
            encrypted_name,
            created_at,
        ),
    )
    audit(db, user["id"], "file_encrypted", file_id, {"operation_id": operation_id})
    return {
        "id": operation_id,
        "file_id": file_id,
        "key_id": key_id,
        "algorithm": "ML-KEM-768 + HKDF-SHA-256 + AES-256-GCM",
        "encapsulation_b64": b64(encapsulation),
        "result": "completed",
        "ciphertext_download": f"/api/crypto/operations/{operation_id}/ciphertext",
        "created_at": created_at,
    }


@app.get("/api/crypto/operations/{operation_id}/ciphertext")
def encrypted_download(
    operation_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> Response:
    operation = db.execute(
        "SELECT * FROM crypto_operations WHERE id = ? AND user_id = ? AND operation_type = 'encrypt'",
        (operation_id, user["id"]),
    ).fetchone()
    if operation is None:
        raise HTTPException(status_code=404, detail="Encrypted operation not found.")
    path = storage_directory() / operation["encrypted_name"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Encrypted output is missing.")
    return Response(
        path.read_bytes(),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="quantumvault-{operation_id}.qvenc"'},
    )


@app.post("/api/crypto/operations/{operation_id}/decrypt")
def decrypt_file(
    operation_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> Response:
    operation = db.execute(
        """
        SELECT crypto_operations.*, crypto_keys.encrypted_private_key, files.original_name,
               files.file_type
        FROM crypto_operations
        JOIN crypto_keys ON crypto_keys.id = crypto_operations.key_id
        JOIN files ON files.id = crypto_operations.file_id
        WHERE crypto_operations.id = ? AND crypto_operations.user_id = ?
          AND crypto_operations.operation_type = 'encrypt'
          AND crypto_keys.user_id = ? AND files.user_id = ?
        """,
        (operation_id, user["id"], user["id"], user["id"]),
    ).fetchone()
    if operation is None:
        raise HTTPException(status_code=404, detail="Encrypted operation not found.")
    encrypted_path = storage_directory() / operation["encrypted_name"]
    if not encrypted_path.is_file():
        raise HTTPException(status_code=404, detail="Encrypted output is missing.")
    encrypted = encrypted_path.read_bytes()
    if len(encrypted) < 13:
        raise HTTPException(status_code=422, detail="Encrypted output is malformed.")
    try:
        private_key = decrypt_private_key(
            bytes(operation["encrypted_private_key"]), user["id"], operation["key_id"]
        )
        shared_secret = decapsulate(private_key, bytes(operation["encapsulation"]))
        key = hkdf_file_key(shared_secret, bytes(operation["salt"]))
        plaintext = aes_gcm_decrypt(key, encrypted[:12], encrypted[12:])
    except CryptoProviderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if sha256(plaintext) != operation["file_sha256"]:
        raise HTTPException(status_code=422, detail="Decrypted content failed its SHA-256 integrity check.")
    return Response(
        plaintext,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{operation["original_name"]}"',
            "X-Content-SHA256": operation["file_sha256"],
        },
    )


@app.post("/api/crypto/sign/{file_id}", status_code=status.HTTP_201_CREATED)
def sign_file(
    file_id: str,
    payload: SignRequest,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    record = owned_file(db, file_id, user["id"])
    key = owned_key(db, payload.key_id, user["id"])
    if key["purpose"] != "signature":
        raise HTTPException(status_code=422, detail="An ML-DSA key is required.")
    data_path = storage_directory() / record["storage_name"]
    if not data_path.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    digest = sha256(data_path.read_bytes())
    if digest != record["sha256"]:
        raise HTTPException(status_code=409, detail="File changed since upload; signing was refused.")
    try:
        private_key = decrypt_private_key(
            bytes(key["encrypted_private_key"]), user["id"], key["id"]
        )
        signature = sign(private_key, bytes.fromhex(digest))
    except CryptoProviderError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    operation_id = str(uuid.uuid4())
    created_at = timestamp()
    db.execute(
        """
        INSERT INTO crypto_operations(
            id, user_id, file_id, key_id, operation_type, algorithm, file_sha256,
            key_version, encapsulation, salt, signature, encrypted_name, result, created_at
        ) VALUES (?, ?, ?, ?, 'sign', 'ML-DSA-65 over SHA-256 digest', ?, ?, NULL, NULL, ?, NULL, 'completed', ?)
        """,
        (
            operation_id,
            user["id"],
            file_id,
            key["id"],
            digest,
            key["key_version"],
            signature,
            created_at,
        ),
    )
    audit(db, user["id"], "file_signed", file_id, {"operation_id": operation_id})
    return {
        "id": operation_id,
        "file_id": file_id,
        "algorithm": "ML-DSA-65 over SHA-256 digest",
        "file_sha256": digest,
        "signature_b64": b64(signature),
        "result": "completed",
        "created_at": created_at,
    }


@app.post("/api/crypto/verify/{operation_id}")
def verify_signature(
    operation_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
    _: None = Depends(require_csrf),
) -> dict[str, Any]:
    operation = db.execute(
        """
        SELECT crypto_operations.*, crypto_keys.public_key, files.storage_name,
               files.sha256 AS stored_sha256
        FROM crypto_operations
        JOIN crypto_keys ON crypto_keys.id = crypto_operations.key_id
        JOIN files ON files.id = crypto_operations.file_id
        WHERE crypto_operations.id = ? AND crypto_operations.user_id = ?
          AND crypto_operations.operation_type = 'sign' AND crypto_keys.user_id = ?
          AND files.user_id = ?
        """,
        (operation_id, user["id"], user["id"], user["id"]),
    ).fetchone()
    if operation is None:
        raise HTTPException(status_code=404, detail="Signature operation not found.")
    path = storage_directory() / operation["storage_name"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    current_digest = sha256(path.read_bytes())
    if current_digest != operation["file_sha256"]:
        result = "Modified"
        signature_status = "not_checked_modified_content"
    else:
        try:
            signature_valid = verify(
                bytes(operation["public_key"]),
                bytes.fromhex(current_digest),
                bytes(operation["signature"]),
            )
        except CryptoProviderError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        result = "Verified" if signature_valid else "Invalid signature"
        signature_status = result

    evidence_id = str(uuid.uuid4())
    created_at = timestamp()
    analysis = db.execute(
        "SELECT id FROM analyses WHERE file_id = ? AND user_id = ?",
        (operation["file_id"], user["id"]),
    ).fetchone()
    db.execute(
        """
        INSERT INTO evidence(
            id, user_id, file_id, analysis_id, operation_id, original_sha256, current_sha256,
            algorithm, signature_status, verification_timestamp, result
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            evidence_id,
            user["id"],
            operation["file_id"],
            analysis["id"] if analysis else None,
            operation_id,
            operation["file_sha256"],
            current_digest,
            operation["algorithm"],
            signature_status,
            created_at,
            result,
        ),
    )
    audit(db, user["id"], "signature_verified", operation["file_id"], {"result": result})
    return {
        "evidence_id": evidence_id,
        "file_id": operation["file_id"],
        "original_sha256": operation["file_sha256"],
        "current_sha256": current_digest,
        "algorithm": operation["algorithm"],
        "signature_status": signature_status,
        "result": result,
        "verification_timestamp": created_at,
    }


@app.get("/api/evidence")
def list_evidence(
    search: str | None = Query(default=None, max_length=100),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    clauses = ["evidence.user_id = ?"]
    values: list[Any] = [user["id"]]
    start = parse_date(date_from, "date_from")
    end = parse_date(date_to, "date_to")
    validate_date_range(start, end)
    if search:
        clauses.append("(files.original_name LIKE ? OR evidence.result LIKE ?)")
        values.extend((f"%{search[:100]}%", f"%{search[:100]}%"))
    if start:
        clauses.append("evidence.verification_timestamp >= ?")
        values.append(f"{start}T00:00:00")
    if end:
        clauses.append("evidence.verification_timestamp < ?")
        values.append(exclusive_date_end(end))
    where = " AND ".join(clauses)
    total = db.execute(
        f"SELECT COUNT(*) AS count FROM evidence JOIN files ON files.id = evidence.file_id WHERE {where}",
        values,
    ).fetchone()["count"]
    rows = db.execute(
        f"""
        SELECT evidence.id, evidence.file_id, files.original_name, evidence.original_sha256,
               evidence.current_sha256, evidence.algorithm, evidence.signature_status,
               evidence.verification_timestamp, evidence.result
        FROM evidence JOIN files ON files.id = evidence.file_id
        WHERE {where}
        ORDER BY evidence.verification_timestamp DESC LIMIT ? OFFSET ?
        """,
        (*values, page_size, (page - 1) * page_size),
    ).fetchall()
    return {"items": [dict(row) for row in rows], "total": total, "page": page, "page_size": page_size}


@app.get("/api/evidence/{evidence_id}")
def evidence_detail(
    evidence_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    record = db.execute(
        """
        SELECT evidence.*, files.original_name FROM evidence
        JOIN files ON files.id = evidence.file_id
        WHERE evidence.id = ? AND evidence.user_id = ? AND files.user_id = ?
        """,
        (evidence_id, user["id"], user["id"]),
    ).fetchone()
    if record is None:
        raise HTTPException(status_code=404, detail="Evidence record not found.")
    return dict(record)


@app.get("/api/evidence/{evidence_id}/report.pdf")
def evidence_report(
    evidence_id: str,
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> Response:
    record = evidence_detail(evidence_id, db, user)
    lines = [
        f"Evidence ID: {record['id']}",
        f"File: {record['original_name']}",
        f"Original SHA-256: {record['original_sha256']}",
        f"Current SHA-256: {record['current_sha256']}",
        f"Algorithm: {record['algorithm'] or 'SHA-256'}",
        f"Signature status: {record['signature_status']}",
        f"Result: {record['result']}",
        f"Verified at: {record['verification_timestamp']}",
        "This application database is not independent or tamper-proof audit storage.",
    ]
    return Response(
        pdf_report("QuantumVault Evidence Report", lines),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="evidence-{evidence_id}.pdf"'},
    )


@app.get("/api/analytics")
def analytics(
    search: str | None = Query(default=None, max_length=100),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    start = parse_date(date_from, "date_from")
    end = parse_date(date_to, "date_to")
    validate_date_range(start, end)

    def scoped_where(table: str, timestamp_column: str) -> tuple[str, list[Any]]:
        clauses = [f"{table}.user_id = ?"]
        values: list[Any] = [user["id"]]
        if start:
            clauses.append(f"{table}.{timestamp_column} >= ?")
            values.append(f"{start}T00:00:00")
        if end:
            clauses.append(f"{table}.{timestamp_column} < ?")
            values.append(exclusive_date_end(end))
        return " AND ".join(clauses), values

    file_where, file_values = scoped_where("files", "created_at")
    analysis_where, analysis_values = scoped_where("analyses", "created_at")
    evidence_where, evidence_values = scoped_where("evidence", "verification_timestamp")
    operation_where, operation_values = scoped_where("crypto_operations", "created_at")
    audit_where, audit_values = scoped_where("audit_events", "created_at")
    analysis_counts = {
        row["status"]: row["count"]
        for row in db.execute(
            f"SELECT status, COUNT(*) AS count FROM analyses WHERE {analysis_where} GROUP BY status",
            analysis_values,
        ).fetchall()
    }
    files_total = db.execute(
        f"SELECT COUNT(*) AS count FROM files WHERE {file_where}", file_values
    ).fetchone()["count"]
    verified = db.execute(
        f"SELECT COUNT(DISTINCT file_id) AS count FROM evidence WHERE {evidence_where} AND result = 'Verified'",
        evidence_values,
    ).fetchone()["count"]
    failed_verifications = db.execute(
        f"SELECT COUNT(*) AS count FROM evidence WHERE {evidence_where} AND result != 'Verified'",
        evidence_values,
    ).fetchone()["count"]
    evidence_total = db.execute(
        f"SELECT COUNT(*) AS count FROM evidence WHERE {evidence_where}", evidence_values
    ).fetchone()["count"]
    verification_distribution = {
        row["result"]: row["count"]
        for row in db.execute(
            f"SELECT result, COUNT(*) AS count FROM evidence WHERE {evidence_where} GROUP BY result",
            evidence_values,
        ).fetchall()
    }
    operation_counts = {
        row["operation_type"]: row["count"]
        for row in db.execute(
            f"SELECT operation_type, COUNT(*) AS count FROM crypto_operations WHERE {operation_where} GROUP BY operation_type",
            operation_values,
        ).fetchall()
    }
    if search:
        audit_where += " AND (event_type LIKE ? OR details_json LIKE ?)"
        audit_values.extend((f"%{search[:100]}%", f"%{search[:100]}%"))
    events_total = db.execute(
        f"SELECT COUNT(*) AS count FROM audit_events WHERE {audit_where}", audit_values
    ).fetchone()["count"]
    events = db.execute(
        f"""
        SELECT id, event_type, entity_id, details_json, created_at
        FROM audit_events WHERE {audit_where}
        ORDER BY created_at DESC LIMIT ? OFFSET ?
        """,
        (*audit_values, page_size, (page - 1) * page_size),
    ).fetchall()
    upload_activity = db.execute(
        f"""
        SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS count
        FROM files WHERE {file_where} GROUP BY day ORDER BY day
        """,
        file_values,
    ).fetchall()
    algorithm_usage = {
        row["algorithm"]: row["count"]
        for row in db.execute(
            f"SELECT algorithm, COUNT(*) AS count FROM crypto_operations WHERE {operation_where} GROUP BY algorithm",
            operation_values,
        ).fetchall()
    }
    risk_indicator_distribution: dict[str, int] = {}
    analysis_rows = db.execute(
        f"SELECT result_json FROM analyses WHERE {analysis_where}", analysis_values
    ).fetchall()
    for row in analysis_rows:
        result = json.loads(row["result_json"])
        for indicator in result.get("risk_indicators", []):
            code = indicator.get("code")
            if isinstance(code, str):
                risk_indicator_distribution[code] = risk_indicator_distribution.get(code, 0) + 1
    return {
        "summary": {
            "total_files": files_total,
            "successfully_analyzed": analysis_counts.get("completed", 0),
            "pending_analyses": analysis_counts.get("pending", 0),
            "failed_analyses": analysis_counts.get("failed", 0),
            "verified_files": verified,
            "failed_verification_attempts": failed_verifications,
            "evidence_records": evidence_total,
            "cryptographic_operations": operation_counts,
        },
        "upload_activity": [dict(row) for row in upload_activity],
        "analysis_status_distribution": analysis_counts,
        "verification_result_distribution": verification_distribution,
        "algorithm_usage": algorithm_usage,
        "risk_indicator_distribution": risk_indicator_distribution,
        "recent_events": [
            {
                **dict(row),
                "details": json.loads(row["details_json"]),
            }
            for row in events
        ],
        "events_total": events_total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/analytics/export.csv")
def analytics_csv(
    search: str | None = Query(default=None, max_length=100),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> Response:
    start = parse_date(date_from, "date_from")
    end = parse_date(date_to, "date_to")
    validate_date_range(start, end)
    where, values = filtered_files_query(user["id"], search, None, start, end)
    files = db.execute(
        f"""
        SELECT id, original_name, sha256, file_type, status, size_bytes, created_at
        FROM files WHERE {where} ORDER BY created_at DESC
        """,
        values,
    ).fetchall()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "name", "sha256", "type", "status", "size_bytes", "created_at"])
    for row in files:
        writer.writerow([row[key] for key in ("id", "original_name", "sha256", "file_type", "status", "size_bytes", "created_at")])
    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quantumvault-files.csv"'},
    )


@app.get("/api/analytics/export.pdf")
def analytics_pdf(
    search: str | None = Query(default=None, max_length=100),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> Response:
    report = analytics(
        search=search,
        date_from=date_from,
        date_to=date_to,
        page=1,
        page_size=20,
        db=db,
        user=user,
    )
    lines = [f"{name.replace('_', ' ').title()}: {value}" for name, value in report["summary"].items()]
    lines.extend(
        f"Upload activity {row['day']}: {row['count']}"
        for row in report["upload_activity"]
    )
    return Response(
        pdf_report("QuantumVault Analytics Report", lines),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="quantumvault-analytics.pdf"'},
    )


@app.get("/api/audit")
def audit_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: sqlite3.Connection = Depends(get_db),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    rows = db.execute(
        """
        SELECT id, event_type, entity_id, details_json, created_at
        FROM audit_events WHERE user_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?
        """,
        (user["id"], page_size, (page - 1) * page_size),
    ).fetchall()
    return {
        "items": [
            {**dict(row), "details": json.loads(row["details_json"])}
            for row in rows
        ],
        "page": page,
        "page_size": page_size,
    }
