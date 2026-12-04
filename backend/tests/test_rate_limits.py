import app.main as main_module
from conftest import csrf_headers


def test_global_api_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(main_module, "API_REQUESTS_PER_MINUTE", 2)

    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").status_code == 200
    limited = client.get("/api/health")
    assert limited.status_code == 429
    assert limited.json()["detail"] == "Too many requests. Try again later."


def test_upload_specific_rate_limit_returns_429(signed_in_client, monkeypatch):
    monkeypatch.setattr(main_module, "UPLOAD_REQUESTS_PER_MINUTE", 1)
    client = signed_in_client
    headers = csrf_headers(client)
    upload = {"upload": ("research.txt", b"synthetic data", "text/plain")}

    assert client.post("/api/files", headers=headers, files=upload).status_code == 201
    limited = client.post("/api/files", headers=headers, files=upload)
    assert limited.status_code == 429
    assert limited.json()["detail"] == "Too many requests. Try again later."


def test_crypto_and_report_rate_limits_return_429(signed_in_client, monkeypatch):
    monkeypatch.setattr(main_module, "CRYPTO_REQUESTS_PER_MINUTE", 0)
    monkeypatch.setattr(main_module, "REPORT_REQUESTS_PER_MINUTE", 0)
    client = signed_in_client

    limited_crypto = client.post(
        "/api/crypto/keys",
        headers=csrf_headers(client),
        json={"purpose": "kem", "algorithm": "ML-KEM-768"},
    )
    assert limited_crypto.status_code == 429
    limited_report = client.get("/api/analytics/export.csv")
    assert limited_report.status_code == 429
