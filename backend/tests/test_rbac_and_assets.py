"""Server-side permission enforcement and asset inventory tests."""


def _asset_payload(**overrides):
    payload = {
        "name": "Payments API",
        "asset_type": "rest_api",
        "environment": "production",
        "criticality": "high",
        "application": "Payments",
        "scan_authorized": True,
        "base_url": "https://payments.internal.test",
    }
    payload.update(overrides)
    return payload


def test_asset_creation_requires_permission(client, developer_headers, analyst_headers):
    denied = client.post("/api/v1/assets", headers=developer_headers, json=_asset_payload())
    assert denied.status_code == 403
    created = client.post("/api/v1/assets", headers=analyst_headers, json=_asset_payload())
    assert created.status_code == 201
    data = created.get_json()["data"]
    assert data["asset_code"].startswith("AST-")
    assert data["scan_authorized"] is True


def test_asset_validation_rejects_bad_type(client, analyst_headers):
    response = client.post("/api/v1/assets", headers=analyst_headers, json=_asset_payload(asset_type="unknown"))
    assert response.status_code == 422
    assert "asset_type" in response.get_json()["errors"]


def test_asset_retirement_soft_deletes(client, analyst_headers, admin_headers):
    created = client.post("/api/v1/assets", headers=analyst_headers, json=_asset_payload()).get_json()["data"]
    assert client.delete(f"/api/v1/assets/{created['id']}", headers=analyst_headers).status_code == 403
    assert client.delete(f"/api/v1/assets/{created['id']}", headers=admin_headers).status_code == 200
    listing = client.get("/api/v1/assets", headers=analyst_headers).get_json()
    assert all(item["id"] != created["id"] for item in listing["data"])


def test_user_management_permissions(client, developer_headers, admin_headers):
    assert client.get("/api/v1/users", headers=developer_headers).status_code == 403
    assert client.get("/api/v1/users", headers=admin_headers).status_code == 200


def test_auditor_read_only(client, auditor_headers):
    assert client.get("/api/v1/audit-logs", headers=auditor_headers).status_code == 200
    assert client.post("/api/v1/assets", headers=auditor_headers,
                       json=_asset_payload(name="Auditor Asset")).status_code == 403


def test_management_dashboard_only(client, management_headers):
    assert client.get("/api/v1/dashboard/overview", headers=management_headers).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=management_headers).status_code == 403


def test_dashboard_counts_come_from_records(client, analyst_headers):
    client.post("/api/v1/assets", headers=analyst_headers, json=_asset_payload())
    overview = client.get("/api/v1/dashboard/overview", headers=analyst_headers).get_json()["data"]["statistics"]
    assert overview["active_assets"] == 1
    assert overview["total_findings"] == 0
