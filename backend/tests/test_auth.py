"""Authentication, token lifecycle and lockout tests."""


def test_login_returns_tokens_and_permissions(client):
    response = client.post("/api/v1/auth/login", json={"email": "analyst@test.local", "password": "TestPassword!2026"})
    body = response.get_json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["data"]["tokens"]["access_token"]
    assert "vulnerabilities.read" in body["data"]["user"]["permissions"]


def test_login_rejects_bad_password_and_records_audit(client, app):
    response = client.post("/api/v1/auth/login", json={"email": "analyst@test.local", "password": "wrong-password"})
    assert response.status_code == 401
    from app.modules.audit.models import AuditLog
    with app.app_context():
        assert AuditLog.query.filter_by(action="auth.login_failed").count() >= 1


def test_account_locks_after_repeated_failures(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": "developer@test.local", "password": "bad-password"})
    response = client.post("/api/v1/auth/login", json={"email": "developer@test.local", "password": "TestPassword!2026"})
    assert response.status_code == 423


def test_refresh_token_rotation_revokes_old_token(client):
    login = client.post("/api/v1/auth/login", json={"email": "analyst@test.local", "password": "TestPassword!2026"})
    refresh = login.get_json()["data"]["tokens"]["refresh_token"]
    first = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert first.status_code == 200
    new_refresh = first.get_json()["data"]["tokens"]["refresh_token"]
    assert new_refresh != refresh
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401


def test_me_requires_token_and_returns_profile(client, analyst_headers):
    assert client.get("/api/v1/auth/me").status_code == 401
    response = client.get("/api/v1/auth/me", headers=analyst_headers)
    assert response.status_code == 200
    assert response.get_json()["data"]["email"] == "analyst@test.local"


def test_change_password_enforces_policy(client, analyst_headers):
    response = client.post("/api/v1/auth/change-password", headers=analyst_headers,
                           json={"current_password": "TestPassword!2026", "new_password": "short"})
    assert response.status_code == 422
    response = client.post("/api/v1/auth/change-password", headers=analyst_headers,
                           json={"current_password": "TestPassword!2026", "new_password": "A-New-Password!2026"})
    assert response.status_code == 200
