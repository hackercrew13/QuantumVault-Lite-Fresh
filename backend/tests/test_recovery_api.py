import base64

from fastapi.testclient import TestClient

from app.main import app
from app.recovery import create_backup, restore_backup


MASTER_KEY = b"r" * 32
BACKUP_PASSPHRASE = "synthetic-api-recovery-passphrase"
PASSWORD = "a-long-staging-password-2026"


def csrf_headers(client):
    return {"X-CSRF-Token": client.cookies.get("qv_csrf", "")}


def test_restored_database_passes_api_and_key_operation_smoke_test(
    tmp_path, monkeypatch
):
    source_dir = tmp_path / "source-data"
    monkeypatch.setenv("QV_DATA_DIR", str(source_dir))
    monkeypatch.setenv("QV_MASTER_KEY", base64.b64encode(MASTER_KEY).decode())
    monkeypatch.setenv(
        "QV_SESSION_SECRET", "synthetic-recovery-api-session-secret-2026"
    )
    monkeypatch.setenv("QV_COOKIE_SECURE", "false")

    with TestClient(app) as source_client:
        csrf = source_client.get("/api/auth/csrf")
        registration = source_client.post(
            "/api/auth/register",
            headers={"X-CSRF-Token": csrf.json()["csrf_token"]},
            json={
                "name": "Recovery Smoke Test",
                "email": "recovery-smoke@example.test",
                "password": PASSWORD,
            },
        )
        assert registration.status_code == 201

        headers = csrf_headers(source_client)
        uploaded = source_client.post(
            "/api/files",
            headers=headers,
            files={
                "upload": (
                    "recovered.txt",
                    b"synthetic recovered content",
                    "text/plain",
                )
            },
        )
        assert uploaded.status_code == 201
        file_id = uploaded.json()["id"]

        key_response = source_client.post(
            "/api/crypto/keys",
            headers=headers,
            json={"purpose": "signature", "algorithm": "ML-DSA-65"},
        )
        assert key_response.status_code == 201
        key_id = key_response.json()["id"]

    backup_path = create_backup(
        source_dir, tmp_path / "staging-backup.qvb", BACKUP_PASSPHRASE
    )
    restored_dir = restore_backup(
        backup_path, tmp_path / "restored-data", BACKUP_PASSPHRASE
    )
    monkeypatch.setenv("QV_DATA_DIR", str(restored_dir))

    with TestClient(app) as restored_client:
        assert restored_client.get("/api/health").status_code == 200
        csrf = restored_client.get("/api/auth/csrf")
        login = restored_client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": csrf.json()["csrf_token"]},
            json={"email": "recovery-smoke@example.test", "password": PASSWORD},
        )
        assert login.status_code == 200

        headers = csrf_headers(restored_client)
        file_detail = restored_client.get(f"/api/files/{file_id}")
        assert file_detail.status_code == 200
        assert file_detail.json()["sha256"] == uploaded.json()["sha256"]
        keys = restored_client.get("/api/crypto/keys")
        assert any(item["id"] == key_id for item in keys.json()["items"])

        signature = restored_client.post(
            f"/api/crypto/sign/{file_id}",
            headers=headers,
            json={"key_id": key_id},
        )
        assert signature.status_code == 201
        verification = restored_client.post(
            f"/api/crypto/verify/{signature.json()['id']}",
            headers=headers,
        )
        assert verification.status_code == 200
        assert verification.json()["result"] == "Verified"
