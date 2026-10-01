"""Celery application: background assessments and the scheduler."""
import os

from celery import Celery

from app import create_app

flask_app = create_app(os.getenv("FLASK_ENV", "production"))
celery = Celery(
    "secureops",
    broker=flask_app.config["CELERY_BROKER_URL"],
    backend=flask_app.config["REDIS_URL"],
)
celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_time_limit=flask_app.config["CELERY_TASK_TIME_LIMIT"],
    task_soft_time_limit=flask_app.config["CELERY_TASK_TIME_LIMIT"] - 60,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={"secureops.run_assessment": {"queue": "assessments"}},
    beat_schedule={
        "scan-due-assessments": {"task": "secureops.scan_due_assessments", "schedule": 300.0},
        "flag-overdue-remediation": {"task": "secureops.flag_overdue", "schedule": 3600.0},
    },
)


class ContextTask(celery.Task):
    abstract = True

    def __call__(self, *args, **kwargs):
        with flask_app.app_context():
            return self.run(*args, **kwargs)


celery.Task = ContextTask


@celery.task(name="secureops.run_assessment", bind=True, max_retries=2, default_retry_delay=60)
def run_assessment_task(self, job_id: str):
    from app.modules.assessments.engine import execute_job
    try:
        return execute_job(job_id)
    except Exception as exc:
        raise self.retry(exc=exc)


@celery.task(name="secureops.scan_due_assessments")
def scan_due_assessments():
    from app.common.utilities.time import utcnow
    from app.extensions import db
    from app.modules.assessments.models import Assessment, AssessmentJob
    from app.modules.assessments.service import compute_next_run, create_job
    from app.integrations.registry import adapters_for
    due = Assessment.query.filter(
        Assessment.is_active.is_(True),
        Assessment.schedule_type != "none",
        Assessment.next_run_at.isnot(None),
        Assessment.next_run_at <= utcnow(),
    ).all()
    created = 0
    for assessment in due:
        active_job = AssessmentJob.query.filter(
            AssessmentJob.assessment_id == assessment.id,
            AssessmentJob.status.in_(["queued", "running", "awaiting_approval"]),
        ).first()
        if not active_job:
            try:
                create_job(assessment, actor=None, trigger="schedule")
                created += 1
            except Exception:
                continue
        if assessment.schedule_type == "once":
            assessment.is_active = False
            assessment.next_run_at = None
        else:
            assessment.next_run_at = compute_next_run(assessment.schedule_type, assessment.cron_expression)
    db.session.commit()
    return {"due": len(due), "created": created}


@celery.task(name="secureops.flag_overdue")
def flag_overdue():
    from app.modules.remediation.service import escalate_overdue
    return {"escalated": escalate_overdue()}
