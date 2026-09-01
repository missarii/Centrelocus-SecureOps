"""Incident lifecycle and timeline tests."""


def _create(client, headers, **overrides):
    payload = {
        "title": "Suspicious login activity",
        "category": "suspicious_login",
        "severity": "high",
        "description": "Several failed logins followed by a success.",
    }
    payload.update(overrides)
    return client.post("/api/v1/incidents", headers=headers, json=payload)


def test_create_incident_records_timeline_and_audit(client, analyst_headers, app):
    response = _create(client, analyst_headers)
    assert response.status_code == 201
    incident = response.get_json()["data"]
    assert incident["status"] == "registered"
    assert len(incident["timeline"]) == 1
    with app.app_context():
        from app.modules.audit.models import AuditLog
        assert AuditLog.query.filter_by(action="incident.created", resource_id=incident["id"]).count() == 1


def test_invalid_transition_rejected(client, analyst_headers):
    incident = _create(client, analyst_headers).get_json()["data"]
    response = client.post(f"/api/v1/incidents/{incident['id']}/status", headers=analyst_headers,
                           json={"status": "closed", "resolution": "Closed early"})
    assert response.status_code == 422


def test_valid_lifecycle_to_close(client, analyst_headers):
    incident = _create(client, analyst_headers).get_json()["data"]
    for status in ("triaged", "investigating", "contained", "eradicating", "recovering", "verification"):
        response = client.post(f"/api/v1/incidents/{incident['id']}/status", headers=analyst_headers,
                               json={"status": status, "note": f"Moved to {status}"})
        assert response.status_code == 200, (status, response.get_json())
    closed = client.post(f"/api/v1/incidents/{incident['id']}/status", headers=analyst_headers,
                         json={"status": "closed", "resolution": "Root cause removed and verified."})
    assert closed.status_code == 200
    assert closed.get_json()["data"]["status"] == "closed"


def test_escalation_updates_severity(client, analyst_headers):
    incident = _create(client, analyst_headers, severity="medium").get_json()["data"]
    response = client.post(f"/api/v1/incidents/{incident['id']}/escalate", headers=analyst_headers,
                           json={"reason": "Confirmed data exposure", "severity": "critical"})
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["severity"] == "critical"
    assert data["priority"] == "p1"


def test_comments_are_permissioned(client, analyst_headers, management_headers):
    incident = _create(client, analyst_headers).get_json()["data"]
    denied = client.post(f"/api/v1/incidents/{incident['id']}/comments", headers=management_headers,
                         json={"body": "Any update?"})
    assert denied.status_code == 403
    allowed = client.post(f"/api/v1/incidents/{incident['id']}/comments", headers=analyst_headers,
                          json={"body": "Investigating the source IP.", "internal": True})
    assert allowed.status_code == 201
    assert allowed.get_json()["data"]["internal"] is True
