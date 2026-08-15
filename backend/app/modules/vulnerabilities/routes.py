"""Vulnerability API."""
from datetime import datetime

from flask import Blueprint, g, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.files import save_upload
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.utilities.time import parse_iso
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.assets.models import Asset
from app.modules.users.models import User
from app.modules.vulnerabilities import service
from app.modules.vulnerabilities.models import SEVERITIES, VULN_STATUSES, Vulnerability

bp = Blueprint("vulnerabilities", __name__, url_prefix="/vulnerabilities")

CREATE_SCHEMA = {
    "title": {"type": str, "required": True, "min_length": 3, "max_length": 255},
    "description": {"type": str, "max_length": 10000, "default": ""},
    "category": {"type": str, "required": True, "max_length": 80},
    "cve_id": {"type": str, "max_length": 30, "nullable": True},
    "cvss_score": {"type": float, "nullable": True},
    "cvss_version": {"type": str, "max_length": 10, "default": "3.1"},
    "severity": {"type": str, "enum": SEVERITIES},
    "affected_asset_id": {"type": str, "max_length": 36, "nullable": True},
    "affected_component": {"type": str, "max_length": 255, "default": ""},
    "detection_source": {"type": str, "max_length": 80, "default": "manual"},
    "remediation_recommendation": {"type": str, "max_length": 5000, "default": ""},
}


@bp.get("")
@require_permissions("vulnerabilities.read")
def list_vulnerabilities():
    page, per_page = page_params()
    query = Vulnerability.query
    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(Vulnerability.title.ilike(like), Vulnerability.reference.ilike(like),
                                    Vulnerability.cve_id.ilike(like)))
    severities = request.args.getlist("severity")
    if severities:
        query = query.filter(Vulnerability.severity.in_(severities))
    statuses = request.args.getlist("status")
    if statuses:
        query = query.filter(Vulnerability.status.in_(statuses))
    for arg, column in (("asset_id", Vulnerability.affected_asset_id),
                        ("assigned_to", Vulnerability.assigned_to),
                        ("category", Vulnerability.category),
                        ("detection_source", Vulnerability.detection_source)):
        value = request.args.get(arg)
        if value:
            query = query.filter(column == value)
    if request.args.get("overdue") == "true":
        from app.common.utilities.time import utcnow
        query = query.filter(Vulnerability.due_date < utcnow(),
                             Vulnerability.status.notin_(["resolved", "false_positive", "accepted_risk"]))
    sort = request.args.get("sort", "-first_detected_at")
    column_name = sort.lstrip("-")
    column = getattr(Vulnerability, column_name, Vulnerability.first_detected_at)
    query = query.order_by(column.desc() if sort.startswith("-") else column.asc())
    items, meta = paginate(query, page, per_page)
    counts = service.statistics()
    meta["statistics"] = counts
    return ok([v.to_dict() for v in items], "Vulnerabilities retrieved", meta)


@bp.get("/statistics")
@require_permissions("vulnerabilities.read")
def statistics():
    return ok(service.statistics(), "Vulnerability statistics retrieved")


@bp.get("/filter-options")
@require_permissions("vulnerabilities.read", any_of=True)
def filter_options():
    assets = [{"id": a.id, "name": a.name} for a in Asset.query.filter_by(is_active=True).order_by(Asset.name).all()]
    engineers = [{"id": u.id, "name": u.full_name} for u in User.query.filter_by(is_active=True).order_by(User.full_name).all()]
    categories = [row[0] for row in db.session.query(Vulnerability.category).distinct().all()]
    return ok({"severities": SEVERITIES, "statuses": VULN_STATUSES, "assets": assets,
               "assignees": engineers, "categories": sorted(categories)}, "Filter options retrieved")


@bp.post("")
@require_permissions("vulnerabilities.create")
def create_vulnerability():
    data = validate_payload(request.get_json(silent=True), CREATE_SCHEMA)
    vuln = service.create_vulnerability(data, g.current_user)
    return ok(vuln.to_dict(), "Vulnerability created", status=201)


@bp.get("/<vuln_id>")
@require_permissions("vulnerabilities.read")
def get_vulnerability(vuln_id):
    return ok(service.get_vuln(vuln_id).to_dict(include_detail=True), "Vulnerability retrieved")


@bp.patch("/<vuln_id>")
@require_permissions("vulnerabilities.update")
def update_vulnerability(vuln_id):
    vuln = service.get_vuln(vuln_id)
    data = validate_payload(request.get_json(silent=True), {
        "title": {"type": str, "min_length": 3, "max_length": 255},
        "description": {"type": str, "max_length": 10000},
        "category": {"type": str, "max_length": 80},
        "cve_id": {"type": str, "max_length": 30, "nullable": True},
        "cvss_score": {"type": float, "nullable": True},
        "cvss_version": {"type": str, "max_length": 10},
        "severity": {"type": str, "enum": SEVERITIES},
        "affected_component": {"type": str, "max_length": 255},
        "remediation_recommendation": {"type": str, "max_length": 5000},
        "status": {"type": str, "enum": VULN_STATUSES},
    }, partial=True)
    previous = {k: str(getattr(vuln, k)) for k in data.keys() if hasattr(vuln, k)}
    if "cvss_score" in data and data["cvss_score"] is not None and not (0 <= data["cvss_score"] <= 10):
        raise ValidationError("CVSS score must be between 0 and 10", {"cvss_score": ["Out of range."]})
    for field, value in data.items():
        setattr(vuln, field, value)
    from app.common.utilities.audit import write_audit
    write_audit("vulnerability.updated", "vulnerability", vuln.id, actor=g.current_user,
                previous_state=previous, new_state={k: str(v) for k, v in data.items()})
    db.session.commit()
    return ok(vuln.to_dict(), "Vulnerability updated")


@bp.post("/<vuln_id>/validate")
@require_permissions("vulnerabilities.verify")
def validate_finding(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "notes": {"type": str, "max_length": 5000, "default": ""},
    })
    service.validate_finding(service.get_vuln(vuln_id), data["notes"], g.current_user)
    return ok(service.get_vuln(vuln_id).to_dict(), "Finding validated")


@bp.post("/<vuln_id>/assign")
@require_permissions("vulnerabilities.assign")
def assign_vulnerability(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "assigned_to": {"type": str, "required": True, "max_length": 36},
        "due_date": {"type": str, "max_length": 40},
        "create_task": {"type": bool, "default": True},
    })
    due = parse_iso(data.get("due_date")) if data.get("due_date") else None
    task = service.assign(service.get_vuln(vuln_id), data["assigned_to"], due, data["create_task"], g.current_user)
    return ok({"vulnerability": service.get_vuln(vuln_id).to_dict(),
               "task_id": task.id if task else None}, "Vulnerability assigned")


@bp.post("/<vuln_id>/verify")
@require_permissions("vulnerabilities.verify")
def verify_vulnerability(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "passed": {"type": bool, "required": True},
        "notes": {"type": str, "max_length": 5000, "default": ""},
    })
    service.verify(service.get_vuln(vuln_id), data["passed"], data["notes"], g.current_user)
    return ok(service.get_vuln(vuln_id).to_dict(), "Verification recorded")


@bp.post("/<vuln_id>/resolve")
@require_permissions("vulnerabilities.verify")
def resolve_vulnerability(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "notes": {"type": str, "max_length": 5000, "default": ""},
    })
    service.verify(service.get_vuln(vuln_id), True, data["notes"], g.current_user)
    return ok(service.get_vuln(vuln_id).to_dict(), "Vulnerability resolved")


@bp.post("/<vuln_id>/false-positive")
@require_permissions("vulnerabilities.verify")
def false_positive(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "reason": {"type": str, "required": True, "min_length": 5, "max_length": 5000},
    })
    service.close_as_false_positive(service.get_vuln(vuln_id), data["reason"], g.current_user)
    return ok(service.get_vuln(vuln_id).to_dict(), "Marked as false positive")


@bp.post("/<vuln_id>/accept-risk")
@require_permissions("vulnerabilities.verify")
def accept_risk(vuln_id):
    data = validate_payload(request.get_json(silent=True), {
        "reason": {"type": str, "required": True, "min_length": 10, "max_length": 5000},
    })
    service.accept_risk(service.get_vuln(vuln_id), data["reason"], g.current_user)
    return ok(service.get_vuln(vuln_id).to_dict(), "Risk accepted")


@bp.post("/<vuln_id>/evidence")
@require_permissions("vulnerabilities.update", "vulnerabilities.remediate", any_of=True)
def add_evidence(vuln_id):
    vuln = service.get_vuln(vuln_id)
    upload = None
    file = request.files.get("file")
    if file:
        upload = save_upload(file, "vulnerability-evidence")
    content = (request.form.get("content") or "").strip()
    if not file and not content:
        raise ValidationError("Supply a note or a file")
    if upload:
        upload.pop("stored_name", None)
    evidence = service.add_evidence(vuln, request.form.get("kind", "note"), content, upload, g.current_user)
    return ok(evidence.to_dict(), "Evidence added", status=201)
