"""Security assessment and job API."""
from flask import Blueprint, g, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.integrations.registry import adapter_catalog
from app.modules.assessments import service
from app.modules.assessments.models import (
    CHECK_CATEGORIES, SCHEDULE_TYPES, Assessment, AssessmentJob, AssessmentProfile,
)
from app.modules.assets.models import Asset

bp = Blueprint("assessments", __name__, url_prefix="/assessments")
jobs_bp = Blueprint("assessment_jobs", __name__, url_prefix="/assessment-jobs")
profiles_bp = Blueprint("assessment_profiles", __name__, url_prefix="/assessment-profiles")

CATEGORY_KEYS = list(CHECK_CATEGORIES.keys())


@bp.get("")
@require_permissions("security_checks.read")
def list_assessments():
    page, per_page = page_params()
    query = Assessment.query
    if request.args.get("asset_id"):
        query = query.filter(Assessment.asset_id == request.args["asset_id"])
    if request.args.get("is_active") in ("true", "false"):
        query = query.filter(Assessment.is_active == (request.args["is_active"] == "true"))
    search = (request.args.get("search") or "").strip()
    if search:
        query = query.filter(Assessment.name.ilike(f"%{search}%"))
    items, meta = paginate(query.order_by(Assessment.created_at.desc()), page, per_page)
    return ok([a.to_dict() for a in items], "Assessments retrieved", meta)


@bp.post("")
@require_permissions("security_checks.create")
def create_assessment():
    data = validate_payload(request.get_json(silent=True), {
        "name": {"type": str, "required": True, "min_length": 3, "max_length": 160},
        "asset_id": {"type": str, "required": True, "max_length": 36},
        "profile_id": {"type": str, "max_length": 36, "nullable": True},
        "categories": {"type": list},
        "schedule_type": {"type": str, "enum": SCHEDULE_TYPES, "default": "none"},
        "cron_expression": {"type": str, "max_length": 120, "nullable": True},
        "safe_mode": {"type": bool, "default": True},
        "requires_approval": {"type": bool, "default": False},
    })
    asset = Asset.query.filter_by(id=data["asset_id"], is_active=True).first()
    if not asset:
        raise ValidationError("Asset does not exist", {"asset_id": ["Not found."]})
    categories = data.get("categories") or []
    if data.get("profile_id"):
        profile = db.session.get(AssessmentProfile, data["profile_id"])
        if not profile:
            raise ValidationError("Assessment profile not found")
        categories = categories or (profile.categories or [])
        data["safe_mode"] = data.get("safe_mode", profile.safe_mode)
    if not categories:
        raise ValidationError("Select at least one check category", {"categories": ["Required."]})
    unknown = [c for c in categories if c not in CATEGORY_KEYS]
    if unknown:
        raise ValidationError("Unknown check categories", {"categories": [f"Invalid: {', '.join(unknown)}"]})
    schedule = data.get("schedule_type", "none")
    next_run = service.compute_next_run(schedule, data.get("cron_expression"))
    assessment = Assessment(
        name=data["name"], asset_id=asset.id, profile_id=data.get("profile_id"),
        categories=categories, safe_mode=data.get("safe_mode", True),
        schedule_type=schedule, cron_expression=data.get("cron_expression"),
        next_run_at=next_run, requires_approval=data.get("requires_approval", False),
        created_by=g.current_user.id,
    )
    db.session.add(assessment)
    from app.common.utilities.audit import write_audit
    write_audit("assessment.created", "assessment", assessment.id, actor=g.current_user,
                new_state={"name": assessment.name, "asset_id": asset.id, "categories": categories,
                           "schedule_type": schedule})
    db.session.commit()
    return ok(assessment.to_dict(), "Assessment created", status=201)


@bp.get("/<assessment_id>")
@require_permissions("security_checks.read")
def get_assessment(assessment_id):
    return ok(service.get_assessment(assessment_id).to_dict(), "Assessment retrieved")


@bp.patch("/<assessment_id>")
@require_permissions("security_checks.create")
def update_assessment(assessment_id):
    assessment = service.get_assessment(assessment_id)
    data = validate_payload(request.get_json(silent=True), {
        "name": {"type": str, "min_length": 3, "max_length": 160},
        "categories": {"type": list},
        "schedule_type": {"type": str, "enum": SCHEDULE_TYPES},
        "cron_expression": {"type": str, "max_length": 120, "nullable": True},
        "is_active": {"type": bool},
        "safe_mode": {"type": bool},
        "requires_approval": {"type": bool},
    }, partial=True)
    if "categories" in data:
        unknown = [c for c in data["categories"] if c not in CATEGORY_KEYS]
        if unknown or not data["categories"]:
            raise ValidationError("Select valid check categories", {"categories": ["Invalid selection."]})
        assessment.categories = data["categories"]
    for field in ("name", "schedule_type", "cron_expression", "is_active", "safe_mode", "requires_approval"):
        if field in data:
            setattr(assessment, field, data[field])
    if "schedule_type" in data or "cron_expression" in data:
        assessment.next_run_at = service.compute_next_run(assessment.schedule_type, assessment.cron_expression)
    from app.common.utilities.audit import write_audit
    write_audit("assessment.updated", "assessment", assessment.id, actor=g.current_user,
                new_state={k: str(v) for k, v in data.items()})
    db.session.commit()
    return ok(assessment.to_dict(), "Assessment updated")


@bp.post("/<assessment_id>/execute")
@require_permissions("security_checks.execute")
def execute_assessment(assessment_id):
    assessment = service.get_assessment(assessment_id)
    job = service.create_job(assessment, g.current_user, trigger="manual")
    return ok(job.to_dict(), "Assessment job created", status=202)


@bp.post("/<assessment_id>/schedule")
@require_permissions("security_checks.schedule")
def schedule_assessment(assessment_id):
    assessment = service.get_assessment(assessment_id)
    data = validate_payload(request.get_json(silent=True), {
        "schedule_type": {"type": str, "required": True, "enum": SCHEDULE_TYPES},
        "cron_expression": {"type": str, "max_length": 120, "nullable": True},
    })
    assessment.schedule_type = data["schedule_type"]
    assessment.cron_expression = data.get("cron_expression")
    assessment.next_run_at = service.compute_next_run(data["schedule_type"], data.get("cron_expression"))
    from app.common.utilities.audit import write_audit
    write_audit("assessment.scheduled", "assessment", assessment.id, actor=g.current_user,
                new_state={"schedule_type": assessment.schedule_type,
                           "next_run_at": str(assessment.next_run_at)})
    db.session.commit()
    return ok(assessment.to_dict(), "Assessment schedule updated")


@bp.get("/<assessment_id>/results")
@require_permissions("security_checks.read")
def assessment_results(assessment_id):
    assessment = service.get_assessment(assessment_id)
    job_id = request.args.get("job_id")
    job = db.session.get(AssessmentJob, job_id) if job_id else (
        sorted(assessment.jobs, key=lambda j: j.created_at, reverse=True)[0] if assessment.jobs else None
    )
    if not job:
        return ok(None, "No assessment results yet")
    return ok(job.to_dict(include_results=True), "Assessment results retrieved")


@jobs_bp.get("")
@require_permissions("security_checks.read")
def list_jobs():
    page, per_page = page_params()
    query = AssessmentJob.query
    if request.args.get("status"):
        query = query.filter(AssessmentJob.status == request.args["status"])
    if request.args.get("asset_id"):
        query = query.filter(AssessmentJob.asset_id == request.args["asset_id"])
    if request.args.get("assessment_id"):
        query = query.filter(AssessmentJob.assessment_id == request.args["assessment_id"])
    items, meta = paginate(query.order_by(AssessmentJob.created_at.desc()), page, per_page)
    return ok([j.to_dict() for j in items], "Assessment jobs retrieved", meta)


@jobs_bp.get("/<job_id>")
@require_permissions("security_checks.read")
def get_job(job_id):
    job = db.session.get(AssessmentJob, job_id)
    if not job:
        raise NotFoundError("Assessment job not found")
    return ok(job.to_dict(include_results=True), "Assessment job retrieved")


@jobs_bp.post("/<job_id>/cancel")
@require_permissions("security_checks.execute")
def cancel_job(job_id):
    job = db.session.get(AssessmentJob, job_id)
    if not job:
        raise NotFoundError("Assessment job not found")
    service.cancel_job(job, g.current_user)
    return ok(job.to_dict(), "Assessment job cancelled")


@jobs_bp.post("/<job_id>/approve")
@require_permissions("security_checks.approve")
def approve_job(job_id):
    job = db.session.get(AssessmentJob, job_id)
    if not job:
        raise NotFoundError("Assessment job not found")
    job = service.approve_job(job, g.current_user)
    return ok(job.to_dict(), "Assessment job approved and queued")


@bp.get("/adapters/catalog")
@require_permissions("security_checks.read")
def adapters_catalog():
    return ok({"categories": CHECK_CATEGORIES, "adapters": adapter_catalog()}, "Scanner adapters retrieved")


@profiles_bp.get("")
@require_permissions("security_checks.read")
def list_profiles():
    return ok([p.to_dict() for p in AssessmentProfile.query.order_by(AssessmentProfile.name).all()],
              "Assessment profiles retrieved")


@profiles_bp.post("")
@require_permissions("security_checks.create")
def create_profile():
    data = validate_payload(request.get_json(silent=True), {
        "name": {"type": str, "required": True, "min_length": 3, "max_length": 120},
        "description": {"type": str, "max_length": 1000, "default": ""},
        "categories": {"type": list, "required": True},
        "safe_mode": {"type": bool, "default": True},
    })
    unknown = [c for c in data["categories"] if c not in CATEGORY_KEYS]
    if unknown or not data["categories"]:
        raise ValidationError("Select valid check categories", {"categories": ["Invalid selection."]})
    if AssessmentProfile.query.filter(db.func.lower(AssessmentProfile.name) == data["name"].lower()).first():
        raise ValidationError("A profile with this name exists", {"name": ["Duplicate name."]})
    profile = AssessmentProfile(name=data["name"], description=data["description"],
                                categories=data["categories"], safe_mode=data["safe_mode"])
    db.session.add(profile)
    from app.common.utilities.audit import write_audit
    write_audit("assessment_profile.created", "assessment_profile", profile.id, actor=g.current_user,
                new_state={"name": profile.name, "categories": profile.categories})
    db.session.commit()
    return ok(profile.to_dict(), "Assessment profile created", status=201)
