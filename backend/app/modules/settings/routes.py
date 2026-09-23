"""Integration management and system settings API."""
import json
import urllib.request

from flask import Blueprint, current_app, g, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.audit import write_audit
from app.common.utilities.responses import ok
from app.common.utilities.time import utcnow
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.integrations.registry import adapter_catalog
from app.modules.settings.models import Integration, SecurityPolicy

bp = Blueprint("settings", __name__, url_prefix="/settings")


@bp.get("/integrations")
@require_permissions("integrations.read")
def list_integrations():
    return ok([i.to_dict() for i in Integration.query.order_by(Integration.name).all()],
              "Integrations retrieved")


@bp.patch("/integrations/<integration_id>")
@require_permissions("integrations.manage")
def update_integration(integration_id):
    integration = db.session.get(Integration, integration_id)
    if not integration:
        raise NotFoundError("Integration not found")
    data = validate_payload(request.get_json(silent=True), {
        "base_url": {"type": str, "max_length": 500},
        "config": {"type": dict},
        "is_enabled": {"type": bool},
    }, partial=True)
    previous = {"base_url": integration.base_url, "is_enabled": integration.is_enabled}
    if "base_url" in data:
        integration.base_url = data["base_url"]
    if "config" in data:
        # Never persist credential-looking values; the worker reads them from env.
        safe = {}
        for key, value in (data["config"] or {}).items():
            if any(token in key.lower() for token in ("secret", "token", "password", "api_key", "apikey")):
                safe[key] = "***set via environment***"
            else:
                safe[key] = value
        integration.config = safe
    if "is_enabled" in data:
        integration.is_enabled = data["is_enabled"]
    write_audit("integration.updated", "integration", integration.id, actor=g.current_user,
                previous_state=previous, new_state={"base_url": integration.base_url,
                                                    "is_enabled": integration.is_enabled})
    db.session.commit()
    return ok(integration.to_dict(), "Integration updated")


@bp.post("/integrations/<integration_id>/test")
@require_permissions("integrations.manage")
def test_integration(integration_id):
    integration = db.session.get(Integration, integration_id)
    if not integration:
        raise NotFoundError("Integration not found")
    status, message = "not_configured", "No endpoint configured for this integration"
    if integration.base_url:
        try:
            req = urllib.request.Request(integration.base_url, method="HEAD",
                                         headers={"User-Agent": "Centrelocus-SecureOps-Healthcheck/1.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                status, message = ("connected", f"Endpoint answered HTTP {resp.status}")
        except Exception as err:
            status, message = "unreachable", f"{err.__class__.__name__}: {err}"
    integration.status = status
    integration.last_checked_at = utcnow()
    integration.last_message = message[:500]
    db.session.commit()
    return ok(integration.to_dict(), "Integration check complete")


@bp.get("/adapters")
@require_permissions("integrations.read")
def adapters():
    return ok(adapter_catalog(), "Scanner adapters retrieved")


@bp.get("/policies")
@require_permissions("system.settings.read")
def list_policies():
    return ok([p.to_dict() for p in SecurityPolicy.query.order_by(SecurityPolicy.key).all()],
              "Policies retrieved")


@bp.patch("/policies/<policy_id>")
@require_permissions("system.settings.manage")
def update_policy(policy_id):
    policy = db.session.get(SecurityPolicy, policy_id)
    if not policy:
        raise NotFoundError("Policy not found")
    data = validate_payload(request.get_json(silent=True), {"value": {"required": True}})
    previous = policy.value
    policy.value = data["value"]
    policy.updated_by = g.current_user.id
    write_audit("system.policy_updated", "security_policy", policy.id, actor=g.current_user,
                previous_state={"value": previous}, new_state={"value": policy.value})
    db.session.commit()
    return ok(policy.to_dict(), "Policy updated")


@bp.get("/system")
@require_permissions("system.settings.read")
def system_info():
    return ok({
        "environment": current_app.config.get("ENV_NAME", "development"),
        "database": "PostgreSQL" if "postgres" in current_app.config["SQLALCHEMY_DATABASE_URI"] else "SQLite (development)",
        "celery_enabled": bool(current_app.config.get("USE_CELERY")),
        "access_token_minutes": int(current_app.config["ACCESS_TOKEN_TTL"].total_seconds() // 60),
        "refresh_token_days": int(current_app.config["REFRESH_TOKEN_TTL"].total_seconds() // 86400),
        "sla_days": current_app.config["SLA_DAYS"],
        "max_upload_bytes": current_app.config["MAX_CONTENT_LENGTH"],
        "api_version": "v1",
    }, "System settings retrieved")
