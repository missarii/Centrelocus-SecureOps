"""Assessment scheduling, authorization and job dispatch."""
import logging
import threading

from croniter import croniter
from flask import current_app

from app.common.exceptions.errors import ConflictError, NotFoundError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.assessments.models import Assessment, AssessmentJob, AssessmentProfile
from app.modules.assets.models import Asset

logger = logging.getLogger("secureops.assessments")


def get_assessment(assessment_id: str) -> Assessment:
    assessment = db.session.get(Assessment, assessment_id)
    if not assessment:
        raise NotFoundError("Assessment not found")
    return assessment


def compute_next_run(schedule_type: str, cron_expression: str | None, from_time=None):
    from datetime import timedelta
    base = from_time or utcnow()
    if schedule_type == "none":
        return None
    if schedule_type == "once":
        return base
    if schedule_type == "daily":
        return base + timedelta(days=1)
    if schedule_type == "weekly":
        return base + timedelta(weeks=1)
    if schedule_type == "monthly":
        return base + timedelta(days=30)
    if schedule_type == "cron":
        if not cron_expression:
            raise ValidationError("A cron expression is required", {"cron_expression": ["Required."]})
        try:
            return croniter(cron_expression, base).get_next(__import__("datetime").datetime)
        except Exception as exc:
            raise ValidationError("Invalid cron expression", {"cron_expression": [str(exc)]})
    raise ValidationError("Unknown schedule type")


def create_job(assessment: Assessment, actor, trigger: str = "manual") -> AssessmentJob:
    asset = db.session.get(Asset, assessment.asset_id)
    if not asset or not asset.is_active:
        raise ValidationError("The assessment target asset is not active")
    if not asset.scan_authorized:
        raise ValidationError(
            "This asset is not authorized for security scanning",
            {"asset": ["Mark the asset as scan authorized before running checks."]},
        )
    if not assessment.categories:
        raise ValidationError("The assessment has no check categories")

    needs_approval = assessment.requires_approval or (not assessment.safe_mode and assessment.approved_at is None)
    job = AssessmentJob(
        assessment_id=assessment.id, asset_id=asset.id, status="awaiting_approval" if needs_approval else "queued",
        trigger=trigger, requested_by=actor.id if actor else None,
    )
    db.session.add(job)
    write_audit("assessment.job.created", "assessment_job", job.id, actor=actor,
                new_state={"assessment_id": assessment.id, "status": job.status, "trigger": trigger})
    db.session.commit()
    if needs_approval:
        return job
    dispatch(job.id)
    db.session.refresh(job)
    return job


def approve_job(job: AssessmentJob, actor):
    if job.status != "awaiting_approval":
        raise ValidationError("This job is not awaiting approval")
    job.status = "queued"
    job.assessment.approved_by = actor.id
    job.assessment.approved_at = utcnow()
    write_audit("assessment.job.approved", "assessment_job", job.id, actor=actor)
    db.session.commit()
    dispatch(job.id)
    db.session.refresh(job)
    return job


def cancel_job(job: AssessmentJob, actor):
    if job.status not in ("queued", "awaiting_approval"):
        raise ConflictError("Only queued jobs can be cancelled")
    job.status = "cancelled"
    job.finished_at = utcnow()
    write_audit("assessment.job.cancelled", "assessment_job", job.id, actor=actor)
    db.session.commit()


def dispatch(job_id: str):
    """Send the job to a worker. Never run scans in the API request thread."""
    app = current_app._get_current_object()
    if app.config.get("USE_CELERY"):
        try:
            from app.tasks.celery_app import celery
            celery.send_task("secureops.run_assessment", args=[job_id], queue="assessments")
            return "queued"
        except Exception:
            logger.exception("Could not enqueue assessment to Celery; falling back to a local thread")
    if app.config.get("TESTING"):
        return "deferred-for-tests"
    thread = threading.Thread(target=_run_in_thread, args=(app, job_id), daemon=True, name=f"assessment-{job_id[:8]}")
    thread.start()
    return "thread"


def _run_in_thread(app, job_id):
    from app.modules.assessments.engine import execute_job
    with app.app_context():
        try:
            execute_job(job_id)
        except Exception:
            logger.exception("Assessment worker thread failed")
