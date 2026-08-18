"""Pytest fixtures: isolated in-memory app with RBAC and sample identities."""
import pytest

from app import create_app
from app.common.permissions.catalog import sync_catalog
from app.common.utilities.security import hash_password
from app.extensions import db
from app.modules.notifications.models import NotificationPreference
from app.modules.users.models import Role, User

PASSWORD = "TestPassword!2026"


@pytest.fixture()
def app():
    application = create_app("testing")
    application.config.update(TESTING=True, SERVER_NAME="localhost")
    with application.app_context():
        db.create_all()
        sync_catalog()
        role_map = {r.name: r for r in Role.query.all()}
        for key, name, role in [
            ("admin", "Admin User", "Super Admin"),
            ("analyst", "Analyst User", "Security Analyst"),
            ("developer", "Developer User", "Developer"),
            ("auditor", "Auditor User", "Auditor"),
            ("management", "Manager User", "Management"),
        ]:
            user = User(email=f"{key}@test.local", full_name=name,
                        password_hash=hash_password(PASSWORD), is_active=True)
            user.roles = [role_map[role]]
            db.session.add(user)
            db.session.flush()
            db.session.add(NotificationPreference(user_id=user.id))
        db.session.commit()
        db.session.remove()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, email="admin@test.local", password=PASSWORD):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.get_json()
    token = response.get_json()["data"]["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return login(client, "admin@test.local")


@pytest.fixture()
def analyst_headers(client):
    return login(client, "analyst@test.local")


@pytest.fixture()
def developer_headers(client):
    return login(client, "developer@test.local")


@pytest.fixture()
def auditor_headers(client):
    return login(client, "auditor@test.local")


@pytest.fixture()
def management_headers(client):
    return login(client, "management@test.local")
