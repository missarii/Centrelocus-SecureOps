"""Audit event writer and chain verification."""
import logging

from flask import g, request

from app.common.models import uuid_str
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.audit.models import AuditLog

logger = logging.getLogger("secureops.audit")


def write_audit(
    action: str,
    resource_type: str,
    resource_id=None,
    actor=None,
    previous_state=None,
    new_state=None,
    outcome="success",
    metadata=None,
    commit=False,
):
    """Append one audit event. Caller controls the transaction unless commit=True."""
    try:
        last = db.session.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).first()
        prev_hash = last.entry_hash if last else ""
        entry = AuditLog(
            id=uuid_str(),
            actor_id=getattr(actor, "id", None),
            actor_email=getattr(actor, "email", "system") if actor else "system",
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            timestamp=utcnow(),
            source_ip=getattr(g, "client_ip", "") or (request.remote_addr if request else ""),
            request_id=getattr(g, "request_id", ""),
            previous_state=previous_state,
            new_state=new_state,
            outcome=outcome,
            extra=metadata,
            prev_hash=prev_hash,
        )
        entry.entry_hash = entry.compute_hash()
        db.session.add(entry)
        if commit:
            db.session.commit()
        return entry
    except Exception:  # auditing must never crash the request silently unnoticed
        logger.exception("Failed to write audit event action=%s", action)
        db.session.rollback()
        return None


def verify_audit_chain(limit: int | None = None) -> dict:
    query = AuditLog.query.order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
    if limit:
        query = query.limit(limit)
    prev = ""
    checked = 0
    for entry in query:
        expected = entry.compute_hash()
        if entry.prev_hash != prev or entry.entry_hash != expected:
            return {"valid": False, "checked": checked, "broken_at": entry.id}
        prev = entry.entry_hash
        checked += 1
    return {"valid": True, "checked": checked, "broken_at": None}


def audit_checkpoint() -> dict:
    """Signed checkpoint metadata for external anchoring (e.g. S3 object lock)."""
    from flask import current_app
    from app.common.utilities.security import sha256_bytes
    chain = verify_audit_chain()
    last = AuditLog.query.order_by(AuditLog.created_at.desc()).first()
    checkpoint = {
        "created_at": utcnow().isoformat(),
        "entries": chain["checked"],
        "head_hash": last.entry_hash if last else "",
        "valid": chain["valid"],
    }
    checkpoint["signature"] = sha256_bytes(
        (str(current_app.config["SECRET_KEY"]) + checkpoint["head_hash"]).encode()
    )
    return checkpoint
