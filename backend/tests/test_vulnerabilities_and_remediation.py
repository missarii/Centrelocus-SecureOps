"""Vulnerability lifecycle, duplicate detection and remediation tests."""
import pytest


@pytest.fixture()
def asset(client, analyst_headers):
    response = client.post("/api/v1/assets", headers=analyst_headers, json={
        "name": "Atlas API", "asset_type": "rest_api", "criticality": "critical",
        "environment": "production", "scan_authorized": True,
    })
    return response.get_json()["data"]


def _payload(asset_id, **overrides):
    data = {
        "title": "Outdated dependency with known CVE",
        "category": "dependency_security",
        "severity": "high",
        "cvss_score": 7.8,
        "affected_asset_id": asset_id,
        "affected_component": "package.json",
        "detection_source": "manual",
    }
    data.update(overrides)
    return data


def test_create_and_detect_duplicate(client, analyst_headers, asset):
    created = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"]))
    assert created.status_code == 201
    body = created.get_json()["data"]
    assert body["status"] == "open"
    assert body["due_date"] is not None
    duplicate = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"]))
    assert duplicate.status_code == 409


def test_assignment_creates_task_and_notifies(client, analyst_headers, asset, app):
    vuln = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"])).get_json()["data"]
    users = client.get("/api/v1/users", headers=analyst_headers).get_json()["data"]
    developer = next(u for u in users if u["email"] == "developer@test.local")
    response = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/assign", headers=analyst_headers,
                           json={"assigned_to": developer["id"], "create_task": True})
    assert response.status_code == 200
    task_id = response.get_json()["data"]["task_id"]
    assert task_id
    refreshed = client.get(f"/api/v1/vulnerabilities/{vuln['id']}", headers=analyst_headers).get_json()["data"]
    assert refreshed["status"] == "assigned"
    with app.app_context():
        from app.modules.notifications.models import Notification
        assert Notification.query.filter_by(user_id=developer["id"]).count() >= 1


def test_remediation_submit_and_verify(client, analyst_headers, developer_headers, asset):
    vuln = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"])).get_json()["data"]
    users = client.get("/api/v1/users", headers=analyst_headers).get_json()["data"]
    developer = next(u for u in users if u["email"] == "developer@test.local")
    task_id = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/assign", headers=analyst_headers,
                          json={"assigned_to": developer["id"], "create_task": True}).get_json()["data"]["task_id"]
    submitted = client.post(f"/api/v1/remediation-tasks/{task_id}/submit", headers=developer_headers,
                            json={"implementation_evidence": "Upgraded the package and deployed the fix."})
    assert submitted.status_code == 200
    assert submitted.get_json()["data"]["status"] == "pending_verification"
    approved = client.post(f"/api/v1/remediation-tasks/{task_id}/review", headers=analyst_headers,
                           json={"action": "approve", "notes": "Change verified in staging."})
    assert approved.status_code == 200
    verify = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/verify", headers=analyst_headers,
                         json={"passed": True, "notes": "Rescan is clean."})
    assert verify.status_code == 200
    assert verify.get_json()["data"]["status"] == "resolved"


def test_false_positive_requires_reason(client, analyst_headers, asset):
    vuln = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"])).get_json()["data"]
    bad = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/false-positive", headers=analyst_headers, json={})
    assert bad.status_code == 422
    good = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/false-positive", headers=analyst_headers,
                       json={"reason": "The endpoint is not reachable from untrusted networks."})
    assert good.status_code == 200
    assert good.get_json()["data"]["status"] == "false_positive"


def test_developer_cannot_assign(client, developer_headers, analyst_headers, asset):
    vuln = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json=_payload(asset["id"])).get_json()["data"]
    response = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/assign", headers=developer_headers,
                           json={"assigned_to": "00000000-0000-0000-0000-000000000000"})
    assert response.status_code == 403
