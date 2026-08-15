"""Vulnerability management models."""
from app.common.models import BaseModel
from app.extensions import db

SEVERITIES = ["critical", "high", "medium", "low", "informational"]
SEVERITY_RANK = {"critical": 5, "high": 4, "medium": 3, "low": 2, "informational": 1}
VULN_STATUSES = [
    "open", "validated", "assigned", "in_progress", "pending_verification",
    "resolved", "false_positive", "accepted_risk",
]
OPEN_STATUSES = ["open", "validated", "assigned", "in_progress", "pending_verification", "reopened"]


class Vulnerability(BaseModel):
    __tablename__ = "vulnerabilities"

    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    category = db.Column(db.String(80), nullable=False, index=True)
    cve_id = db.Column(db.String(30), nullable=True, index=True)
    cvss_score = db.Column(db.Float, nullable=True)
    cvss_version = db.Column(db.String(10), nullable=False, default="3.1")
    severity = db.Column(db.String(20), nullable=False, index=True)
    affected_asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True)
    affected_component = db.Column(db.String(255), nullable=False, default="")
    detection_source = db.Column(db.String(80), nullable=False, default="manual", index=True)
    remediation_recommendation = db.Column(db.Text, nullable=False, default="")
    assigned_to = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default="open", index=True)
    first_detected_at = db.Column(db.DateTime(timezone=True), nullable=False)
    last_detected_at = db.Column(db.DateTime(timezone=True), nullable=False)
    due_date = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    verified_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    validation_notes = db.Column(db.Text, nullable=False, default="")
    false_positive_reason = db.Column(db.Text, nullable=False, default="")
    duplicate_of_id = db.Column(db.String(36), db.ForeignKey("vulnerabilities.id", ondelete="SET NULL"), nullable=True)
    fingerprint = db.Column(db.String(128), nullable=False, index=True)
    assessment_job_id = db.Column(db.String(36), db.ForeignKey("assessment_jobs.id", ondelete="SET NULL"), nullable=True)
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    asset = db.relationship("Asset", lazy="joined")
    assignee = db.relationship("User", foreign_keys=[assigned_to], lazy="joined")
    evidence = db.relationship("VulnerabilityEvidence", back_populates="vulnerability", cascade="all, delete-orphan", lazy="selectin")
    remediation_tasks = db.relationship("RemediationTask", back_populates="vulnerability", lazy="selectin")

    @property
    def is_overdue(self) -> bool:
        from app.common.utilities.time import is_past
        return self.due_date is not None and self.status not in ("resolved", "false_positive", "accepted_risk") and is_past(self.due_date)

    def to_dict(self, include_detail=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "reference": self.reference,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "cve_id": self.cve_id,
            "cvss_score": self.cvss_score,
            "cvss_version": self.cvss_version,
            "severity": self.severity,
            "affected_asset_id": self.affected_asset_id,
            "affected_asset_name": self.asset.name if self.asset else None,
            "affected_component": self.affected_component,
            "detection_source": self.detection_source,
            "remediation_recommendation": self.remediation_recommendation,
            "assigned_to": self.assigned_to,
            "assignee_name": self.assignee.full_name if self.assignee else None,
            "status": self.status,
            "first_detected_at": to_iso(self.first_detected_at),
            "last_detected_at": to_iso(self.last_detected_at),
            "due_date": to_iso(self.due_date),
            "resolved_at": to_iso(self.resolved_at),
            "verified_at": to_iso(self.verified_at),
            "validation_notes": self.validation_notes,
            "false_positive_reason": self.false_positive_reason,
            "duplicate_of_id": self.duplicate_of_id,
            "is_overdue": self.is_overdue,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_detail:
            data["evidence"] = [e.to_dict() for e in self.evidence]
            data["remediation_tasks"] = [t.to_dict() for t in self.remediation_tasks]
        return data


class VulnerabilityEvidence(BaseModel):
    __tablename__ = "vulnerability_evidence"

    vulnerability_id = db.Column(db.String(36), db.ForeignKey("vulnerabilities.id", ondelete="CASCADE"), nullable=False, index=True)
    kind = db.Column(db.String(40), nullable=False, default="note")
    content = db.Column(db.Text, nullable=False, default="")
    file_path = db.Column(db.String(500), nullable=True)
    original_name = db.Column(db.String(255), nullable=True)
    content_type = db.Column(db.String(120), nullable=True)
    size_bytes = db.Column(db.Integer, nullable=True)
    sha256 = db.Column(db.String(64), nullable=True)
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploader = db.relationship("User", lazy="joined")
    vulnerability = db.relationship("Vulnerability", back_populates="evidence")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "kind": self.kind,
            "content": self.content,
            "original_name": self.original_name,
            "content_type": self.content_type,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "created_by_name": self.uploader.full_name if self.uploader else None,
            "created_at": to_iso(self.created_at),
        }
