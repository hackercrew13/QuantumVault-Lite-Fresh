import os
import shutil

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("QV_SESSION_SECRET", "test-session-secret-at-least-32-bytes")
os.environ.setdefault("QV_MASTER_KEY", "eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHh4eHg=")
os.environ.setdefault("QV_COOKIE_SECURE", "false")
os.environ.setdefault("QV_OPENSSL_BINARY", shutil.which("openssl") or "openssl")
os.environ.setdefault("QV_ALLOWED_ORIGINS", "http://testserver")

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("QV_DATA_DIR", str(tmp_path / "data"))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def signed_in_client(client):
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Researcher",
            "email": "researcher@example.test",
            "password": "a-long-test-password-2026",
        },
    )
    assert response.status_code == 201
    return client


def csrf_headers(client):
    return {"X-CSRF-Token": client.cookies.get("qv_csrf", "")}
