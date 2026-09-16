"""Audit integrity, report generation and compliance evidence tests."""
import os


def test_audit_chain_detects_tampering(client, app, admin_headers, analyst_headers):
    client.post("/api/v1/assets", headers=analyst_headers, json={
        "name": "Audit Target", "asset_type": "rest_api",
    })
    valid = client.get("/api/v1/audit-logs/verify", headers=admin_headers).get_json()["data"]
    assert valid["valid"] is True
    assert valid["checked"] >= 1

    with app.app_context():
        from app.extensions import db
        from app.modules.audit.models import AuditLog
        entry = AuditLog.query.order_by(AuditLog.timestamp.asc()).first()
        entry.action = "tampered.action"
        db.session.commit()
    broken = client.get("/api/v1/audit-logs/verify", headers=admin_headers).get_json()["data"]
    assert broken["valid"] is False
    assert broken["broken_at"] is not None


def test_report_generation_csv_and_download(client, app, admin_headers):
    response = client.post("/api/v1/reports/generate", headers=admin_headers,
                           json={"report_type": "vulnerabilities", "format": "csv"})
    assert response.status_code == 201, response.get_json()
    report = response.get_json()["data"]
    assert report["status"] == "ready"
    download = client.get(f"/api/v1/reports/{report['id']}/download", headers=admin_headers)
    assert download.status_code == 200
    assert "text/csv" in download.headers["Content-Type"]


def test_report_rejects_unknown_type(client, admin_headers):
    response = client.post("/api/v1/reports/generate", headers=admin_headers,
                           json={"report_type": "not-a-report", "format": "csv"})
    assert response.status_code == 422


def test_notification_read_flow(client, analyst_headers, app):
    with app.app_context():
        from app.common.utilities.notifications import notify
        from app.extensions import db
        from app.modules.notifications.models import Notification
        from app.modules.users.models import User
        user = User.query.filter_by(email="analyst@test.local").first()
        notify(user, "system", "Test alert", "Body", "medium")
        db.session.commit()
        notification = Notification.query.filter_by(user_id=user.id).first()
        notif_id = notification.id
    listing = client.get("/api/v1/notifications", headers=analyst_headers).get_json()
    assert listing["meta"]["unread_count"] >= 1
    assert client.post(f"/api/v1/notifications/{notif_id}/read", headers=analyst_headers).status_code == 200
    assert client.post("/api/v1/notifications/read-all", headers=analyst_headers).status_code == 200


def test_compliance_control_update_and_summary(client, app, admin_headers, analyst_headers):
    with app.app_context():
        from app.extensions import db
        from app.modules.compliance.models import ComplianceControl, ComplianceFramework
        framework = ComplianceFramework(key="iso", name="ISO", version="2022")
        db.session.add(framework)
        db.session.flush()
        control = ComplianceControl(framework_id=framework.id, control_ref="A.1", title="Policy",
                                    implementation_status="not_started")
        db.session.add(control)
        db.session.commit()
        control_id = control.id
    update = client.patch(f"/api/v1/compliance/controls/{control_id}", headers=admin_headers,
                          json={"implementation_status": "implemented", "notes": "Policy approved"})
    assert update.status_code == 200
    summary = client.get("/api/v1/compliance/summary", headers=analyst_headers).get_json()["data"]
    assert "disclaimer" in summary
    assert summary["frameworks"][0]["status_counts"]["implemented"] == 1


def test_upload_rejects_disallowed_extension(client, analyst_headers, app):
    import io
    asset = client.post("/api/v1/assets", headers=analyst_headers, json={
        "name": "Upload Target", "asset_type": "web_application",
    }).get_json()["data"]
    vuln = client.post("/api/v1/vulnerabilities", headers=analyst_headers, json={
        "title": "Test finding", "category": "web_security", "severity": "low",
        "affected_asset_id": asset["id"],
    }).get_json()["data"]
    bad = client.post(f"/api/v1/vulnerabilities/{vuln['id']}/evidence", headers=analyst_headers,
                      data={"content": "note", "file": (io.BytesIO(b"#!/bin/sh"), "payload.sh")},
                      content_type="multipart/form-data")
    assert bad.status_code == 422
