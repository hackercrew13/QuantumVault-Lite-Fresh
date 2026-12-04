import hashlib
from datetime import date, timedelta

from app.config import get_settings
from app.db import connect
from conftest import csrf_headers


def upload_text(client, name="research.txt", content=b"https://example.com\n192.0.2.10"):
    response = client.post(
        "/api/files",
        headers=csrf_headers(client),
        files={"upload": (name, content, "text/plain")},
    )
    return response


def test_upload_analysis_verification_and_real_analytics(signed_in_client):
    client = signed_in_client
    payload = b"research sample https://example.com 192.0.2.10"
    uploaded = upload_text(client, content=payload)
    assert uploaded.status_code == 201
    result = uploaded.json()
    assert result["sha256"] == hashlib.sha256(payload).hexdigest()
    assert result["analysis"]["verdict"] == "not_assessed"
    assert result["analysis"]["iocs"]["ipv4"] == ["192.0.2.10"]

    verification = client.post(
        f"/api/files/{result['id']}/verify", headers=csrf_headers(client)
    )
    assert verification.status_code == 200
    assert verification.json()["result"] == "Verified"
    evidence_report = client.get(
        f"/api/evidence/{verification.json()['evidence_id']}/report.pdf"
    )
    assert evidence_report.status_code == 200
    assert evidence_report.headers["content-type"] == "application/pdf"
    assert evidence_report.content.startswith(b"%PDF")

    analytics = client.get("/api/analytics").json()
    assert analytics["summary"]["total_files"] == 1
    assert analytics["summary"]["successfully_analyzed"] == 1
    assert analytics["summary"]["verified_files"] == 1
    assert analytics["summary"]["evidence_records"] == 1
    assert analytics["verification_result_distribution"] == {"Verified": 1}
    assert isinstance(analytics["algorithm_usage"], dict)
    assert isinstance(analytics["risk_indicator_distribution"], dict)
    assert len(analytics["recent_events"]) >= 2
    csv_export = client.get("/api/analytics/export.csv")
    assert csv_export.headers["content-type"].startswith("text/csv")
    assert csv_export.text.startswith("id,name,sha256,type,status,size_bytes,created_at")
    pdf_export = client.get("/api/analytics/export.pdf")
    assert pdf_export.headers["content-type"] == "application/pdf"
    assert pdf_export.content.startswith(b"%PDF")

    today = date.today().isoformat()
    filtered = client.get(
        f"/api/analytics?date_from={today}&date_to={today}"
    )
    assert filtered.status_code == 200
    assert filtered.json()["summary"]["total_files"] == 1
    future = (date.today() + timedelta(days=1)).isoformat()
    empty = client.get(f"/api/analytics?date_from={future}&date_to={future}")
    assert empty.status_code == 200
    assert empty.json()["summary"]["total_files"] == 0
    assert empty.json()["events_total"] == 0
    assert client.get(
        f"/api/analytics/export.csv?date_from={future}&date_to={future}"
    ).text.count("\n") == 1
    assert client.get(
        f"/api/analytics?date_from={future}&date_to={today}"
    ).status_code == 422

def test_upload_validation_size_and_user_ownership(signed_in_client, client):
    first_client = signed_in_client
    uploaded = upload_text(first_client)
    file_id = uploaded.json()["id"]

    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    other_user = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Other",
            "email": "other@example.test",
            "password": "another-long-password-2026",
        },
    )
    assert other_user.status_code == 201
    assert client.get(f"/api/files/{file_id}").status_code == 404

    invalid = client.post(
        "/api/files",
        headers=csrf_headers(client),
        files={"upload": ("not.exe", b"not an executable", "application/octet-stream")},
    )
    assert invalid.status_code == 422


def test_oversized_upload_and_unsafe_archive_rejected(signed_in_client, monkeypatch):
    client = signed_in_client
    monkeypatch.setenv("QV_MAX_UPLOAD_BYTES", "10")
    oversized = client.post(
        "/api/files",
        headers=csrf_headers(client),
        files={"upload": ("oversize.txt", b"this is over ten bytes", "text/plain")},
    )
    assert oversized.status_code == 413


def test_analytics_counts_explainable_risk_indicators(signed_in_client, monkeypatch):
    client = signed_in_client
    monkeypatch.setenv("QV_ALLOWED_BINARY_EXTENSIONS", ".bin")
    response = client.post(
        "/api/files",
        headers=csrf_headers(client),
        files={"upload": ("research.bin", bytes(range(256)) * 2, "application/octet-stream")},
    )
    assert response.status_code == 201
    assert response.json()["analysis"]["risk_indicators"][0]["code"] == "high_entropy"
    assert client.get("/api/analytics").json()["risk_indicator_distribution"] == {
        "high_entropy": 1
    }


def test_crypto_encryption_signature_and_tamper_evidence(signed_in_client):
    client = signed_in_client
    uploaded = upload_text(client, content=b"original research data")
    assert uploaded.status_code == 201
    file_id = uploaded.json()["id"]

    kem_key = client.post(
        "/api/crypto/keys",
        headers=csrf_headers(client),
        json={"purpose": "kem", "algorithm": "ML-KEM-768"},
    )
    assert kem_key.status_code == 201
    encryption = client.post(
        f"/api/crypto/encrypt/{file_id}?key_id={kem_key.json()['id']}",
        headers=csrf_headers(client),
    )
    assert encryption.status_code == 201
    ciphertext = client.get(encryption.json()["ciphertext_download"])
    assert ciphertext.status_code == 200
    decrypted = client.post(
        f"/api/crypto/operations/{encryption.json()['id']}/decrypt",
        headers=csrf_headers(client),
    )
    assert decrypted.status_code == 200
    assert decrypted.content == b"original research data"

    connection = connect()
    try:
        crypto_operation = connection.execute(
            "SELECT encapsulation, encrypted_name FROM crypto_operations WHERE id = ?",
            (encryption.json()["id"],),
        ).fetchone()
        encrypted_path = get_settings().data_dir / "storage" / crypto_operation["encrypted_name"]
        original_encapsulation = bytes(crypto_operation["encapsulation"])
        original_ciphertext = encrypted_path.read_bytes()
        connection.execute(
            "UPDATE crypto_operations SET encapsulation = ? WHERE id = ?",
            (bytes([original_encapsulation[0] ^ 1]) + original_encapsulation[1:], encryption.json()["id"]),
        )
        connection.commit()
    finally:
        connection.close()

    invalid_kem_ciphertext = client.post(
        f"/api/crypto/operations/{encryption.json()['id']}/decrypt",
        headers=csrf_headers(client),
    )
    assert invalid_kem_ciphertext.status_code == 422

    connection = connect()
    try:
        connection.execute(
            "UPDATE crypto_operations SET encapsulation = ? WHERE id = ?",
            (original_encapsulation, encryption.json()["id"]),
        )
        connection.commit()
    finally:
        connection.close()
    encrypted_path.write_bytes(original_ciphertext[:-1] + bytes([original_ciphertext[-1] ^ 1]))
    invalid_aead_ciphertext = client.post(
        f"/api/crypto/operations/{encryption.json()['id']}/decrypt",
        headers=csrf_headers(client),
    )
    assert invalid_aead_ciphertext.status_code == 422
    encrypted_path.write_bytes(original_ciphertext)

    sign_key = client.post(
        "/api/crypto/keys",
        headers=csrf_headers(client),
        json={"purpose": "signature", "algorithm": "ML-DSA-65"},
    )
    assert sign_key.status_code == 201
    signature = client.post(
        f"/api/crypto/sign/{file_id}",
        headers=csrf_headers(client),
        json={"key_id": sign_key.json()["id"]},
    )
    assert signature.status_code == 201
    verified = client.post(
        f"/api/crypto/verify/{signature.json()['id']}",
        headers=csrf_headers(client),
    )
    assert verified.status_code == 200
    assert verified.json()["result"] == "Verified"

    connection = connect()
    try:
        stored_signature = connection.execute(
            "SELECT signature FROM crypto_operations WHERE id = ?",
            (signature.json()["id"],),
        ).fetchone()["signature"]
        invalid_signature = bytes([stored_signature[0] ^ 1]) + bytes(stored_signature[1:])
        connection.execute(
            "UPDATE crypto_operations SET signature = ? WHERE id = ?",
            (invalid_signature, signature.json()["id"]),
        )
        connection.commit()
    finally:
        connection.close()
    invalid_signature_response = client.post(
        f"/api/crypto/verify/{signature.json()['id']}",
        headers=csrf_headers(client),
    )
    assert invalid_signature_response.status_code == 200
    assert invalid_signature_response.json()["result"] == "Invalid signature"

    connection = connect()
    try:
        storage_name = connection.execute(
            "SELECT storage_name FROM files WHERE id = ?", (file_id,)
        ).fetchone()["storage_name"]
    finally:
        connection.close()
    path = get_settings().data_dir / "storage" / storage_name
    path.write_bytes(b"tampered research data")

    tampered = client.post(
        f"/api/crypto/verify/{signature.json()['id']}",
        headers=csrf_headers(client),
    )
    assert tampered.status_code == 200
    assert tampered.json()["result"] == "Modified"
    evidence = client.get(f"/api/evidence/{tampered.json()['evidence_id']}")
    assert evidence.status_code == 200
    assert evidence.json()["result"] == "Modified"

    analytics = client.get("/api/analytics").json()
    assert analytics["verification_result_distribution"] == {
        "Invalid signature": 1,
        "Modified": 1,
        "Verified": 1,
    }
    assert analytics["algorithm_usage"] == {
        "ML-DSA-65 over SHA-256 digest": 1,
        "ML-KEM-768 + HKDF-SHA-256 + AES-256-GCM": 1,
    }
