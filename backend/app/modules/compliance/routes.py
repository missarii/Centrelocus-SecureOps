"""Compliance control registry and evidence API.

The platform tracks evidence and control status. It never claims a
certification: summaries state that clearly.
"""
from flask import Blueprint, g, request, send_file

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.audit import write_audit
from app.common.utilities.files import save_upload, upload_root_path
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.utilities.time import utcnow
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.compliance.models import (
    CONTROL_STATUSES, REVIEW_STATUSES, ComplianceAssessment, ComplianceControl,
    ComplianceEvidence, ComplianceFramework,
)
from app.modules.users.models import User

bp = Blueprint("compliance", __name__, url_prefix="/compliance")


@bp.get("/frameworks")
@require_permissions("compliance.read")
def list_frameworks():
    return ok([f.to_dict() for f in ComplianceFramework.query.order_by(ComplianceFramework.name).all()],
              "Compliance frameworks retrieved")


@bp.get("/summary")
@require_permissions("compliance.read")
def summary():
    frameworks = []
    for framework in ComplianceFramework.query.order_by(ComplianceFramework.name).all():
        controls = framework.controls
        status_counts = {s: 0 for s in CONTROL_STATUSES}
        for control in controls:
            status_counts[control.implementation_status] = status_counts.get(control.implementation_status, 0) + 1
        applicable = len(controls) - status_counts["not_applicable"]
        implemented = status_counts["implemented"]
        frameworks.append({
            "id": framework.id, "key": framework.key, "name": framework.name, "version": framework.version,
            "controls": len(controls), "status_counts": status_counts,
            "coverage_percent": round((implemented / applicable) * 100, 1) if applicable else 0.0,
            "evidence_count": sum(len(c.evidence) for c in controls),
        })
    gaps = (
        ComplianceControl.query.filter(
            ComplianceControl.implementation_status.in_(["not_started", "partially_implemented", "needs_review"])
        ).order_by(ComplianceControl.control_ref.asc()).limit(50).all()
    )
    return ok({
        "frameworks": frameworks,
        "gaps": [c.to_dict() for c in gaps],
        "disclaimer": "Control status and evidence tracking do not constitute a certification or an audit opinion.",
    }, "Compliance summary retrieved")


@bp.get("/controls")
@require_permissions("compliance.read")
def list_controls():
    page, per_page = page_params()
    query = ComplianceControl.query
    if request.args.get("framework_id"):
        query = query.filter(ComplianceControl.framework_id == request.args["framework_id"])
    if request.args.get("status"):
        query = query.filter(ComplianceControl.implementation_status == request.args["status"])
    if request.args.get("owner_id"):
        query = query.filter(ComplianceControl.owner_id == request.args["owner_id"])
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(db.or_(ComplianceControl.title.ilike(f"%{search}%"),
                                    ComplianceControl.control_ref.ilike(f"%{search}%")))
    items, meta = paginate(query.order_by(ComplianceControl.control_ref.asc()), page, per_page)
    meta["statuses"] = CONTROL_STATUSES
    return ok([c.to_dict() for c in items], "Controls retrieved", meta)


@bp.get("/controls/<control_id>")
@require_permissions("compliance.read")
def get_control(control_id):
    control = db.session.get(ComplianceControl, control_id)
    if not control:
        raise NotFoundError("Control not found")
    data = control.to_dict(include_evidence=True)
    history = ComplianceAssessment.query.filter_by(control_id=control.id).order_by(
        ComplianceAssessment.assessed_at.desc()).limit(20).all()
    data["history"] = [h.to_dict() for h in history]
    return ok(data, "Control retrieved")


@bp.patch("/controls/<control_id>")
@require_permissions("compliance.manage")
def update_control(control_id):
    control = db.session.get(ComplianceControl, control_id)
    if not control:
        raise NotFoundError("Control not found")
    data = validate_payload(request.get_json(silent=True), {
        "implementation_status": {"type": str, "enum": CONTROL_STATUSES},
        "implementation_notes": {"type": str, "max_length": 10000},
        "owner_id": {"type": str, "max_length": 36, "nullable": True},
        "notes": {"type": str, "max_length": 5000},
    }, partial=True)
    previous = {"status": control.implementation_status, "owner_id": control.owner_id}
    if "owner_id" in data and data["owner_id"]:
        if not db.session.get(User, data["owner_id"]):
            raise ValidationError("Owner not found")
        control.owner_id = data["owner_id"]
    if "implementation_notes" in data:
        control.implementation_notes = data["implementation_notes"]
    if "implementation_status" in data:
        control.implementation_status = data["implementation_status"]
        control.last_reviewed_at = utcnow()
        db.session.add(ComplianceAssessment(
            control_id=control.id, status=control.implementation_status,
            notes=data.get("notes", ""), assessed_by=g.current_user.id, assessed_at=utcnow(),
        ))
    write_audit("compliance.control_updated", "compliance_control", control.id, actor=g.current_user,
                previous_state=previous,
                new_state={"status": control.implementation_status, "owner_id": control.owner_id})
    db.session.commit()
    return ok(control.to_dict(include_evidence=True), "Control updated")


@bp.post("/controls/<control_id>/evidence")
@require_permissions("compliance.manage")
def add_evidence(control_id):
    control = db.session.get(ComplianceControl, control_id)
    if not control:
        raise NotFoundError("Control not found")
    title = (request.form.get("title") or "").strip()
    if not title:
        raise ValidationError("Evidence title is required", {"title": ["Required."]})
    file = request.files.get("file")
    upload = save_upload(file, "compliance-evidence") if file else {}
    upload.pop("stored_name", None)
    evidence = ComplianceEvidence(
        control_id=control.id, title=title,
        description=(request.form.get("description") or "")[:5000],
        uploaded_by=g.current_user.id, **upload,
    )
    db.session.add(evidence)
    write_audit("compliance.evidence_added", "compliance_control", control.id, actor=g.current_user,
                new_state={"evidence": title, "review_status": "pending"})
    db.session.commit()
    return ok(evidence.to_dict(), "Evidence added", status=201)


@bp.post("/evidence/<evidence_id>/review")
@require_permissions("compliance.manage")
def review_evidence(evidence_id):
    evidence = db.session.get(ComplianceEvidence, evidence_id)
    if not evidence:
        raise NotFoundError("Evidence not found")
    data = validate_payload(request.get_json(silent=True), {
        "review_status": {"type": str, "required": True, "enum": REVIEW_STATUSES},
        "review_notes": {"type": str, "max_length": 5000, "default": ""},
    })
    evidence.review_status = data["review_status"]
    evidence.review_notes = data["review_notes"]
    evidence.reviewed_by = g.current_user.id
    evidence.reviewed_at = utcnow()
    write_audit("compliance.evidence_reviewed", "compliance_evidence", evidence.id, actor=g.current_user,
                new_state={"review_status": evidence.review_status})
    db.session.commit()
    return ok(evidence.to_dict(), "Evidence reviewed")


@bp.get("/evidence/<evidence_id>/download")
@require_permissions("compliance.read")
def download_evidence(evidence_id):
    evidence = db.session.get(ComplianceEvidence, evidence_id)
    if not evidence or not evidence.file_path:
        raise NotFoundError("Evidence file not found")
    path = upload_root_path(evidence.file_path)
    if not path.exists():
        raise NotFoundError("Stored file is missing")
    write_audit("compliance.evidence_downloaded", "compliance_evidence", evidence.id, actor=g.current_user,
                metadata={"file": evidence.original_name})
    db.session.commit()
    return send_file(path, as_attachment=True, download_name=evidence.original_name,
                     mimetype=evidence.content_type or "application/octet-stream")
