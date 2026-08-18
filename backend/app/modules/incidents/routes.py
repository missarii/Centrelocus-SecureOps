"""Security incident API."""
from flask import Blueprint, g, send_file, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.files import save_upload, upload_root_path
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.utilities.time import parse_iso
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.assets.models import Asset
from app.modules.incidents import service
from app.modules.incidents.models import (
    ACTIVE_STATUSES, INCIDENT_CATEGORIES, INCIDENT_STATUSES, PRIORITIES, Incident,
)
from app.modules.users.models import User

bp = Blueprint("incidents", __name__, url_prefix="/incidents")

SEVERITIES = ["critical", "high", "medium", "low", "informational"]


@bp.get("")
@require_permissions("incidents.read")
def list_incidents():
    page, per_page = page_params()
    query = Incident.query
    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(Incident.title.ilike(like), Incident.reference.ilike(like)))
    for arg, column in (("severity", Incident.severity), ("status", Incident.status),
                        ("category", Incident.category), ("priority", Incident.priority),
                        ("assigned_analyst", Incident.assigned_analyst),
                        ("affected_asset_id", Incident.affected_asset_id)):
        value = request.args.get(arg)
        if value:
            query = query.filter(column == value)
    if request.args.get("active") == "true":
        query = query.filter(Incident.status.in_(ACTIVE_STATUSES))
    if request.args.get("overdue") == "true":
        query = query.filter(Incident.status != "closed")
        items = [i for i in query.all() if i.is_overdue]
        meta = {"page": 1, "per_page": len(items), "total": len(items), "pages": 1, "has_next": False, "has_prev": False}
        return ok([i.to_dict() for i in items], "Overdue incidents retrieved", meta)
    query = query.order_by(Incident.created_at.desc())
    items, meta = paginate(query, page, per_page)
    counts = {
        "open": Incident.query.filter(Incident.status.in_(ACTIVE_STATUSES)).count(),
        "closed": Incident.query.filter_by(status="closed").count(),
        "critical": Incident.query.filter(Incident.severity == "critical", Incident.status != "closed").count(),
    }
    meta["statistics"] = counts
    return ok([i.to_dict() for i in items], "Incidents retrieved", meta)


@bp.get("/filter-options")
@require_permissions("incidents.read", any_of=True)
def filter_options():
    assets = [{"id": a.id, "name": a.name} for a in Asset.query.filter_by(is_active=True).order_by(Asset.name).all()]
    analysts = [{"id": u.id, "name": u.full_name} for u in User.query.filter_by(is_active=True).order_by(User.full_name).all()]
    return ok({"categories": INCIDENT_CATEGORIES, "statuses": INCIDENT_STATUSES, "priorities": PRIORITIES,
               "severities": SEVERITIES, "assets": assets, "analysts": analysts}, "Filter options retrieved")


@bp.post("")
@require_permissions("incidents.create")
def create_incident():
    data = validate_payload(request.get_json(silent=True), {
        "title": {"type": str, "required": True, "min_length": 3, "max_length": 255},
        "description": {"type": str, "max_length": 10000, "default": ""},
        "category": {"type": str, "required": True, "enum": INCIDENT_CATEGORIES},
        "severity": {"type": str, "required": True, "enum": SEVERITIES},
        "priority": {"type": str, "enum": PRIORITIES, "default": "p3"},
        "affected_asset_id": {"type": str, "max_length": 36, "nullable": True},
        "detection_source": {"type": str, "max_length": 80, "default": "manual"},
        "detected_at": {"type": str, "max_length": 40},
    })
    if data.get("detected_at"):
        data["detected_at"] = parse_iso(data["detected_at"])
    incident = service.create_incident(data, g.current_user)
    return ok(incident.to_dict(include_detail=True), "Incident created", status=201)


@bp.get("/<incident_id>")
@require_permissions("incidents.read")
def get_incident(incident_id):
    return ok(service.get_incident(incident_id).to_dict(include_detail=True), "Incident retrieved")


@bp.patch("/<incident_id>")
@require_permissions("incidents.update")
def update_incident(incident_id):
    incident = service.get_incident(incident_id)
    data = validate_payload(request.get_json(silent=True), {
        "title": {"type": str, "min_length": 3, "max_length": 255},
        "description": {"type": str, "max_length": 10000},
        "category": {"type": str, "enum": INCIDENT_CATEGORIES},
        "severity": {"type": str, "enum": SEVERITIES},
        "priority": {"type": str, "enum": PRIORITIES},
        "root_cause": {"type": str, "max_length": 10000},
        "resolution": {"type": str, "max_length": 10000},
        "post_incident_report": {"type": str, "max_length": 20000},
        "response_checklist": {"type": list},
        "affected_asset_id": {"type": str, "max_length": 36, "nullable": True},
    }, partial=True)
    previous = {k: str(getattr(incident, k)) for k in data if hasattr(incident, k)}
    for field, value in data.items():
        setattr(incident, field, value)
    from app.common.utilities.audit import write_audit
    write_audit("incident.updated", "incident", incident.id, actor=g.current_user,
                previous_state=previous, new_state={k: str(v) for k, v in data.items()})
    db.session.commit()
    return ok(incident.to_dict(include_detail=True), "Incident updated")


@bp.post("/<incident_id>/status")
@require_permissions("incidents.update")
def change_status(incident_id):
    data = validate_payload(request.get_json(silent=True), {
        "status": {"type": str, "required": True, "enum": INCIDENT_STATUSES},
        "note": {"type": str, "max_length": 2000, "default": ""},
        "resolution": {"type": str, "max_length": 10000, "default": ""},
        "root_cause": {"type": str, "max_length": 10000, "default": ""},
    })
    incident = service.get_incident(incident_id)
    if data["status"] == "closed" and not g.current_user.has_permission("incidents.resolve"):
        raise ValidationError("You do not have permission to close incidents")
    service.transition(incident, data["status"], data["note"], g.current_user,
                       resolution=data["resolution"], root_cause=data["root_cause"])
    return ok(incident.to_dict(include_detail=True), "Incident status updated")


@bp.post("/<incident_id>/assign")
@require_permissions("incidents.assign")
def assign_incident(incident_id):
    data = validate_payload(request.get_json(silent=True), {
        "assigned_analyst": {"type": str, "required": True, "max_length": 36},
    })
    service.assign(service.get_incident(incident_id), data["assigned_analyst"], g.current_user)
    return ok(service.get_incident(incident_id).to_dict(), "Incident assigned")


@bp.post("/<incident_id>/escalate")
@require_permissions("incidents.escalate")
def escalate_incident(incident_id):
    data = validate_payload(request.get_json(silent=True), {
        "reason": {"type": str, "required": True, "min_length": 5, "max_length": 2000},
        "severity": {"type": str, "required": True, "enum": SEVERITIES},
    })
    service.escalate(service.get_incident(incident_id), data["reason"], data["severity"], g.current_user)
    return ok(service.get_incident(incident_id).to_dict(), "Incident escalated")


@bp.post("/<incident_id>/comments")
@require_permissions("incidents.comment")
def add_comment(incident_id):
    data = validate_payload(request.get_json(silent=True), {
        "body": {"type": str, "required": True, "min_length": 1, "max_length": 5000},
        "internal": {"type": bool, "default": False},
    })
    comment = service.add_comment(service.get_incident(incident_id), data["body"], data["internal"], g.current_user)
    return ok(comment.to_dict(), "Comment added", status=201)


@bp.get("/<incident_id>/timeline")
@require_permissions("incidents.read")
def get_timeline(incident_id):
    incident = service.get_incident(incident_id)
    items = sorted(incident.timeline, key=lambda t: t.created_at)
    return ok([t.to_dict() for t in items], "Incident timeline retrieved")


@bp.post("/<incident_id>/checklist")
@require_permissions("incidents.update")
def update_checklist(incident_id):
    data = validate_payload(request.get_json(silent=True), {"items": {"type": list, "required": True}})
    service.update_checklist(service.get_incident(incident_id), data["items"], g.current_user)
    return ok(service.get_incident(incident_id).to_dict(include_detail=True), "Checklist updated")


@bp.post("/<incident_id>/attachments")
@require_permissions("incidents.update", "incidents.comment", any_of=True)
def upload_attachment(incident_id):
    incident = service.get_incident(incident_id)
    file = request.files.get("file")
    if not file:
        raise ValidationError("No file supplied")
    upload = save_upload(file, "incident-evidence")
    upload.pop("stored_name", None)
    attachment = service.add_attachment(incident, upload, g.current_user)
    return ok(attachment.to_dict(), "Attachment uploaded", status=201)


@bp.get("/attachments/<attachment_id>/download")
@require_permissions("incidents.read")
def download_attachment(attachment_id):
    from app.modules.incidents.models import IncidentAttachment
    attachment = db.session.get(IncidentAttachment, attachment_id)
    if not attachment:
        raise NotFoundError("Attachment not found")
    path = upload_root_path(attachment.file_path)
    if not path.exists():
        raise NotFoundError("Stored file is missing")
    from app.common.utilities.audit import write_audit
    write_audit("incident.evidence_downloaded", "incident", attachment.incident_id, actor=g.current_user,
                metadata={"file": attachment.original_name})
    db.session.commit()
    return send_file(path, as_attachment=True, download_name=attachment.original_name,
                     mimetype=attachment.content_type or "application/octet-stream")
