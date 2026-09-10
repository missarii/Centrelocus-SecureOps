"""Audit log API: read-only browsing, integrity verification and export."""
import csv
import io

from flask import Blueprint, Response, g, request

from app.common.exceptions.errors import NotFoundError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.audit import audit_checkpoint, verify_audit_chain
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.utilities.time import parse_iso
from app.extensions import db
from app.modules.audit.models import AuditLog

bp = Blueprint("audit", __name__, url_prefix="/audit-logs")


@bp.get("")
@require_permissions("audit_logs.read")
def list_logs():
    page, per_page = page_params()
    query = AuditLog.query
    if request.args.get("actor_id"):
        query = query.filter(AuditLog.actor_id == request.args["actor_id"])
    if request.args.get("action"):
        query = query.filter(AuditLog.action.ilike(f"%{request.args['action']}%"))
    if request.args.get("resource_type"):
        query = query.filter(AuditLog.resource_type == request.args["resource_type"])
    if request.args.get("resource_id"):
        query = query.filter(AuditLog.resource_id == request.args["resource_id"])
    if request.args.get("outcome"):
        query = query.filter(AuditLog.outcome == request.args["outcome"])
    if request.args.get("date_from"):
        query = query.filter(AuditLog.timestamp >= parse_iso(request.args["date_from"]))
    if request.args.get("date_to"):
        query = query.filter(AuditLog.timestamp <= parse_iso(request.args["date_to"]))
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(db.or_(AuditLog.actor_email.ilike(f"%{search}%"),
                                    AuditLog.action.ilike(f"%{search}%")))
    items, meta = paginate(query.order_by(AuditLog.timestamp.desc()), page, per_page)
    return ok([e.to_dict() for e in items], "Audit logs retrieved", meta)


@bp.get("/verify")
@require_permissions("audit_logs.read")
def verify():
    return ok(verify_audit_chain(), "Audit chain verified")


@bp.post("/checkpoint")
@require_permissions("audit_logs.read")
def checkpoint():
    from app.common.utilities.audit import write_audit
    result = audit_checkpoint()
    write_audit("audit.checkpoint_created", "audit_log", None, actor=g.current_user,
                new_state={"entries": result["entries"], "head_hash": result["head_hash"]}, commit=True)
    return ok(result, "Audit checkpoint created")


@bp.get("/export")
@require_permissions("audit_logs.export")
def export_logs():
    query = AuditLog.query.order_by(AuditLog.timestamp.asc())
    if request.args.get("date_from"):
        query = query.filter(AuditLog.timestamp >= parse_iso(request.args["date_from"]))
    if request.args.get("date_to"):
        query = query.filter(AuditLog.timestamp <= parse_iso(request.args["date_to"]))
    rows = query.limit(50000).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "timestamp", "actor_email", "action", "resource_type", "resource_id",
                     "outcome", "source_ip", "request_id", "prev_hash", "entry_hash"])
    for entry in rows:
        writer.writerow([entry.id, entry.timestamp.isoformat(), entry.actor_email, entry.action,
                         entry.resource_type, entry.resource_id or "", entry.outcome,
                         entry.source_ip, entry.request_id, entry.prev_hash, entry.entry_hash])
    from app.common.utilities.audit import write_audit
    write_audit("audit.exported", "audit_log", None, actor=g.current_user,
                metadata={"rows": len(rows)}, commit=True)
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=audit-logs.csv"})


@bp.get("/<log_id>")
@require_permissions("audit_logs.read")
def get_log(log_id):
    entry = db.session.get(AuditLog, log_id)
    if not entry:
        raise NotFoundError("Audit log not found")
    return ok(entry.to_dict(), "Audit log retrieved")
