"""Assessment engine: authorization, execution, normalization and dedupe."""
import pytest

from app.integrations.base import CheckResult, ScannerAdapter
from app.modules.assessments import engine


class FakeAdapter(ScannerAdapter):
    key = "fake_scanner"
    name = "Fake scanner"
    category = "web_security"
    requires_tool = False

    def run(self, target):
        return [
            CheckResult(check_key="fake.missing_header", check_name="Missing header",
                        category="web_security", status="failed", severity="high",
                        title="Missing security header", description="Add the header.",
                        evidence={"header": "x-test"}),
            CheckResult(check_key="fake.pass", check_name="Passing check",
                        category="web_security", status="passed", title="Header present"),
        ]


@pytest.fixture()
def asset(client, analyst_headers):
    return client.post("/api/v1/assets", headers=analyst_headers, json={
        "name": "Scan Target", "asset_type": "web_application", "criticality": "high",
        "environment": "production", "base_url": "https://target.internal.test", "scan_authorized": True,
    }).get_json()["data"]


def _assessment(client, headers, asset_id, **overrides):
    payload = {"name": "Weekly baseline", "asset_id": asset_id, "categories": ["web_security"], "schedule_type": "weekly"}
    payload.update(overrides)
    return client.post("/api/v1/assessments", headers=headers, json=payload)


def test_assessment_requires_authorized_asset(client, analyst_headers):
    asset = client.post("/api/v1/assets", headers=analyst_headers, json={
        "name": "No Scan", "asset_type": "web_application", "scan_authorized": False,
    }).get_json()["data"]
    assessment = _assessment(client, analyst_headers, asset["id"]).get_json()["data"]
    response = client.post(f"/api/v1/assessments/{assessment['id']}/execute", headers=analyst_headers)
    assert response.status_code == 422
    assert "authorized" in response.get_json()["message"].lower()


def test_execute_job_creates_findings_and_deduplicates(client, app, analyst_headers, asset, monkeypatch):
    assessment = _assessment(client, analyst_headers, asset["id"]).get_json()["data"]
    response = client.post(f"/api/v1/assessments/{assessment['id']}/execute", headers=analyst_headers)
    assert response.status_code == 202
    job_id = response.get_json()["data"]["id"]

    monkeypatch.setattr(engine, "adapters_for", lambda categories: [FakeAdapter()])
    with app.app_context():
        from app.extensions import db
        from app.modules.assessments.models import AssessmentJob
        job = db.session.get(AssessmentJob, job_id)
        assert job.status == "queued"

    with app.app_context():
        result = engine.execute_job(job_id)
    assert result["ok"] is True
    assert result["summary"]["failed"] == 1
    assert result["summary"]["findings_created"] == 1

    stored = client.get(f"/api/v1/vulnerabilities?asset_id={asset['id']}", headers=analyst_headers).get_json()
    assert stored["meta"]["total"] == 1
    vuln = stored["data"][0]
    assert vuln["severity"] == "high"
    assert vuln["detection_source"].startswith("assessment:")

    second_job_id = client.post(f"/api/v1/assessments/{assessment['id']}/execute",
                                headers=analyst_headers).get_json()["data"]["id"]
    with app.app_context():
        second = engine.execute_job(job_id)
        assert second["ok"] is False  # completed jobs are not re-runnable
        result = engine.execute_job(second_job_id)
    assert result["summary"]["findings_created"] == 0
    assert result["summary"]["findings_updated"] == 1
    with app.app_context():
        from app.modules.vulnerabilities.models import Vulnerability
        assert Vulnerability.query.count() == 1


def test_schedule_sets_next_run(client, analyst_headers, asset):
    assessment = _assessment(client, analyst_headers, asset["id"], schedule_type="none").get_json()["data"]
    response = client.post(f"/api/v1/assessments/{assessment['id']}/schedule", headers=analyst_headers,
                           json={"schedule_type": "daily"})
    assert response.status_code == 200
    assert response.get_json()["data"]["next_run_at"] is not None
    bad = client.post(f"/api/v1/assessments/{assessment['id']}/schedule", headers=analyst_headers,
                      json={"schedule_type": "cron", "cron_expression": "not a cron"})
    assert bad.status_code == 422


def test_developer_cannot_create_assessment(client, developer_headers, asset):
    assert _assessment(client, developer_headers, asset["id"]).status_code == 403
