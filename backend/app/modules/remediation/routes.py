"""Remediation task API."""
from flask import Blueprint, g, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.utilities.time import parse_iso, utcnow
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.remediation import service
from app.modules.remediation.models import TASK_STATUSES, RemediationTask
from app.modules.users.models import User
from app.modules.vulnerabilities.models import Vulnerability

bp = Blueprint("remediation", __name__, url_prefix="/remediation-tasks")


@bp.get("")
@require_permissions("remediation.read")
def list_tasks():
    page, per_page = page_params()
    query = RemediationTask.query
    for arg, column in (("status", RemediationTask.status), ("priority", RemediationTask.priority),
                        ("assigned_to", RemediationTask.assigned_to),
                        ("vulnerability_id", RemediationTask.vulnerability_id)):
        value = request.args.get(arg)
        if value:
            query = query.filter(column == value)
    if request.args.get("mine") == "true":
        query = query.filter(RemediationTask.assigned_to == g.current_user.id)
    if request.args.get("overdue") == "true":
        query = query.filter(RemediationTask.due_date < utcnow(),
                             RemediationTask.status.notin_(["completed", "rejected"]))
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(db.or_(RemediationTask.title.ilike(f"%{search}%"),
                                    RemediationTask.reference.ilike(f"%{search}%")))
    items, meta = paginate(query.order_by(RemediationTask.due_date.asc().nullslast(), RemediationTask.created_at.desc()),
                           page, per_page)
    meta["statistics"] = {
        "open": RemediationTask.query.filter(RemediationTask.status.in_(["open", "assigned", "in_progress"])).count(),
        "pending_verification": RemediationTask.query.filter_by(status="pending_verification").count(),
        "overdue": sum(1 for t in RemediationTask.query.all() if t.is_overdue),
    }
    return ok([t.to_dict() for t in items], "Remediation tasks retrieved", meta)


@bp.get("/filter-options")
@require_permissions("remediation.read")
def filter_options():
    users = [{"id": u.id, "name": u.full_name} for u in User.query.filter_by(is_active=True).order_by(User.full_name).all()]
    return ok({"statuses": TASK_STATUSES, "assignees": users}, "Filter options retrieved")


@bp.post("")
@require_permissions("remediation.create")
def create_task():
    data = validate_payload(request.get_json(silent=True), {
        "vulnerability_id": {"type": str, "required": True, "max_length": 36},
        "title": {"type": str, "required": True, "min_length": 3, "max_length": 255},
        "description": {"type": str, "max_length": 5000, "default": ""},
        "assigned_to": {"type": str, "max_length": 36, "nullable": True},
        "priority": {"type": str, "max_length": 20},
        "due_date": {"type": str, "max_length": 40},
    })
    vuln = db.session.get(Vulnerability, data["vulnerability_id"])
    if not vuln:
        raise ValidationError("Vulnerability not found", {"vulnerability_id": ["Not found."]})
    if data.get("due_date"):
        data["due_date"] = parse_iso(data["due_date"])
    task = service.create_task(vuln, data, g.current_user)
    return ok(task.to_dict(), "Remediation task created", status=201)


@bp.get("/<task_id>")
@require_permissions("remediation.read")
def get_task(task_id):
    return ok(service.get_task(task_id).to_dict(include_detail=True), "Remediation task retrieved")


@bp.patch("/<task_id>")
@require_permissions("remediation.update")
def update_task(task_id):
    data = validate_payload(request.get_json(silent=True), {
        "title": {"type": str, "min_length": 3, "max_length": 255},
        "description": {"type": str, "max_length": 5000},
        "assigned_to": {"type": str, "max_length": 36},
        "priority": {"type": str, "max_length": 20},
        "due_date": {"type": str, "max_length": 40, "nullable": True},
        "status": {"type": str, "enum": ["open", "assigned", "in_progress"]},
    }, partial=True)
    if data.get("due_date"):
        data["due_date"] = parse_iso(data["due_date"])
    service.update_task(service.get_task(task_id), data, g.current_user)
    return ok(service.get_task(task_id).to_dict(include_detail=True), "Remediation task updated")


@bp.post("/<task_id>/comments")
@require_permissions("remediation.update", "remediation.read", any_of=True)
def add_comment(task_id):
    data = validate_payload(request.get_json(silent=True), {
        "body": {"type": str, "required": True, "min_length": 1, "max_length": 5000},
    })
    comment = service.add_comment(service.get_task(task_id), data["body"], g.current_user)
    return ok(comment.to_dict(), "Comment added", status=201)


@bp.post("/<task_id>/submit")
@require_permissions("remediation.update")
def submit(task_id):
    data = validate_payload(request.get_json(silent=True), {
        "implementation_evidence": {"type": str, "required": True, "max_length": 10000},
    })
    service.submit(service.get_task(task_id), data["implementation_evidence"], g.current_user)
    return ok(service.get_task(task_id).to_dict(include_detail=True), "Remediation submitted for verification")


@bp.post("/<task_id>/review")
@require_permissions("remediation.verify")
def review(task_id):
    data = validate_payload(request.get_json(silent=True), {
        "action": {"type": str, "required": True, "enum": ["approve", "reject"]},
        "notes": {"type": str, "max_length": 5000, "default": ""},
    })
    service.review(service.get_task(task_id), data["action"], data["notes"], g.current_user)
    return ok(service.get_task(task_id).to_dict(include_detail=True), "Remediation reviewed")


@bp.post("/escalate-overdue")
@require_permissions("remediation.verify")
def escalate_overdue():
    count = service.escalate_overdue(g.current_user)
    return ok({"escalated": count}, "Overdue tasks escalated")
