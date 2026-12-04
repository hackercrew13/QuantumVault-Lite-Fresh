

def test_registration_login_logout_and_csrf(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.post(
        "/api/auth/register",
        json={
            "name": "Researcher",
            "email": "researcher@example.test",
            "password": "a-long-test-password-2026",
        },
    ).status_code == 403

    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    registered = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Researcher",
            "email": "researcher@example.test",
            "password": "a-long-test-password-2026",
        },
    )
    assert registered.status_code == 201
    assert "password_hash" not in registered.json()
    assert client.get("/api/auth/me").json()["email"] == "researcher@example.test"

    token = client.get("/api/auth/csrf").json()["csrf_token"]
    logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": token})
    assert logout.status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    token = client.get("/api/auth/csrf").json()["csrf_token"]
    logged_in = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": "researcher@example.test", "password": "a-long-test-password-2026"},
    )
    assert logged_in.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_registration_validates_password_and_email(client):
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={"name": "X", "email": "bad", "password": "short"},
    )
    assert response.status_code == 422
