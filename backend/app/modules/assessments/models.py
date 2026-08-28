"""Security assessment definitions, jobs and scanner results."""
from app.common.models import BaseModel
from app.extensions import db

CHECK_CATEGORIES = {
    "web_security": "Web security",
    "api_security": "API security",
    "dependency_security": "Dependency security",
    "container_security": "Container security",
    "infrastructure": "Cloud and infrastructure configuration",
    "ssl_tls": "SSL/TLS configuration",
    "configuration": "Exposed configuration and secrets",
    "code_security": "Static code analysis",
    "database_security": "Database configuration",
}
SCHEDULE_TYPES = ["none", "once", "daily", "weekly", "monthly", "cron"]
JOB_STATUSES = ["queued", "awaiting_approval", "running", "completed", "failed", "cancelled"]


class AssessmentProfile(BaseModel):
    """Reusable, safe-by-default collection of checks."""
    __tablename__ = "assessment_profiles"

    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    categories = db.Column(db.JSON, nullable=False, default=list)
    safe_mode = db.Column(db.Boolean, nullable=False, default=True)
    is_system = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "categories": self.categories or [],
            "safe_mode": self.safe_mode,
            "is_system": self.is_system,
        }


class Assessment(BaseModel):
    __tablename__ = "assessments"

    name = db.Column(db.String(160), nullable=False)
    asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id = db.Column(db.String(36), db.ForeignKey("assessment_profiles.id", ondelete="SET NULL"), nullable=True)
    categories = db.Column(db.JSON, nullable=False, default=list)
    safe_mode = db.Column(db.Boolean, nullable=False, default=True)
    schedule_type = db.Column(db.String(20), nullable=False, default="none")
    cron_expression = db.Column(db.String(120), nullable=True)
    next_run_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    last_run_at = db.Column(db.DateTime(timezone=True), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    requires_approval = db.Column(db.Boolean, nullable=False, default=False)
    approved_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    asset = db.relationship("Asset", lazy="joined")
    profile = db.relationship("AssessmentProfile", lazy="joined")
    jobs = db.relationship("AssessmentJob", back_populates="assessment", lazy="selectin")
    approver = db.relationship("User", foreign_keys=[approved_by], lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        latest = sorted(self.jobs, key=lambda j: j.created_at, reverse=True)[0] if self.jobs else None
        return {
            "id": self.id,
            "name": self.name,
            "asset_id": self.asset_id,
            "asset_name": self.asset.name if self.asset else None,
            "profile_id": self.profile_id,
            "profile_name": self.profile.name if self.profile else None,
            "categories": self.categories or [],
            "safe_mode": self.safe_mode,
            "schedule_type": self.schedule_type,
            "cron_expression": self.cron_expression,
            "next_run_at": to_iso(self.next_run_at),
            "last_run_at": to_iso(self.last_run_at),
            "is_active": self.is_active,
            "requires_approval": self.requires_approval,
            "approved_at": to_iso(self.approved_at),
            "approved_by_name": self.approver.full_name if self.approver else None,
            "latest_job": latest.to_dict() if latest else None,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }


class AssessmentJob(BaseModel):
    __tablename__ = "assessment_jobs"

    assessment_id = db.Column(db.String(36), db.ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default="queued", index=True)
    trigger = db.Column(db.String(20), nullable=False, default="manual")
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)
    requested_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    summary = db.Column(db.JSON, nullable=True)
    error = db.Column(db.Text, nullable=True)
    celery_task_id = db.Column(db.String(120), nullable=True)
    findings_created = db.Column(db.Integer, nullable=False, default=0)

    assessment = db.relationship("Assessment", back_populates="jobs")
    asset = db.relationship("Asset", lazy="joined")
    results = db.relationship("AssessmentResult", back_populates="job", cascade="all, delete-orphan", lazy="selectin")

    def to_dict(self, include_results=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "assessment_id": self.assessment_id,
            "assessment_name": self.assessment.name if self.assessment else None,
            "asset_id": self.asset_id,
            "asset_name": self.asset.name if self.asset else None,
            "status": self.status,
            "trigger": self.trigger,
            "started_at": to_iso(self.started_at),
            "finished_at": to_iso(self.finished_at),
            "summary": self.summary,
            "error": self.error,
            "findings_created": self.findings_created,
            "created_at": to_iso(self.created_at),
        }
        if include_results:
            data["results"] = [r.to_dict() for r in self.results]
        return data


class AssessmentResult(BaseModel):
    __tablename__ = "assessment_results"

    job_id = db.Column(db.String(36), db.ForeignKey("assessment_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    check_key = db.Column(db.String(120), nullable=False, index=True)
    check_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="passed")  # passed|failed|error|skipped
    severity = db.Column(db.String(20), nullable=True)
    title = db.Column(db.String(255), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    evidence = db.Column(db.JSON, nullable=True)
    raw = db.Column(db.JSON, nullable=True)
    duration_ms = db.Column(db.Integer, nullable=True)
    vulnerability_id = db.Column(db.String(36), db.ForeignKey("vulnerabilities.id", ondelete="SET NULL"), nullable=True)
    job = db.relationship("AssessmentJob", back_populates="results")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "job_id": self.job_id,
            "check_key": self.check_key,
            "check_name": self.check_name,
            "category": self.category,
            "status": self.status,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "evidence": self.evidence,
            "duration_ms": self.duration_ms,
            "vulnerability_id": self.vulnerability_id,
            "created_at": to_iso(self.created_at),
        }
