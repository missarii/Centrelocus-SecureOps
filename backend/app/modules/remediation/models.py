"""Remediation tasks that connect findings to engineering work."""
from app.common.models import BaseModel
from app.extensions import db

TASK_STATUSES = ["open", "assigned", "in_progress", "pending_review", "pending_verification", "completed", "rejected", "overdue"]


class RemediationTask(BaseModel):
    __tablename__ = "remediation_tasks"

    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    vulnerability_id = db.Column(db.String(36), db.ForeignKey("vulnerabilities.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    assigned_to = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default="open", index=True)
    priority = db.Column(db.String(20), nullable=False, default="medium")
    due_date = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    verified_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verification_notes = db.Column(db.Text, nullable=False, default="")
    implementation_evidence = db.Column(db.Text, nullable=False, default="")
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    vulnerability = db.relationship("Vulnerability", back_populates="remediation_tasks", lazy="joined")
    assignee = db.relationship("User", foreign_keys=[assigned_to], lazy="joined")
    verifier = db.relationship("User", foreign_keys=[verified_by], lazy="joined")
    comments = db.relationship("RemediationComment", back_populates="task", cascade="all, delete-orphan", lazy="selectin")

    @property
    def is_overdue(self) -> bool:
        from app.common.utilities.time import is_past
        return self.due_date is not None and self.status not in ("completed", "rejected") and is_past(self.due_date)

    def to_dict(self, include_detail=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "reference": self.reference,
            "vulnerability_id": self.vulnerability_id,
            "vulnerability_reference": self.vulnerability.reference if self.vulnerability else None,
            "vulnerability_title": self.vulnerability.title if self.vulnerability else None,
            "title": self.title,
            "description": self.description,
            "assigned_to": self.assigned_to,
            "assignee_name": self.assignee.full_name if self.assignee else None,
            "status": self.status,
            "priority": self.priority,
            "due_date": to_iso(self.due_date),
            "submitted_at": to_iso(self.submitted_at),
            "completed_at": to_iso(self.completed_at),
            "is_overdue": self.is_overdue,
            "implementation_evidence": self.implementation_evidence,
            "verification_notes": self.verification_notes,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_detail:
            data["comments"] = [c.to_dict() for c in sorted(self.comments, key=lambda c: c.created_at)]
        return data


class RemediationComment(BaseModel):
    __tablename__ = "remediation_comments"

    task_id = db.Column(db.String(36), db.ForeignKey("remediation_tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    body = db.Column(db.Text, nullable=False)
    task = db.relationship("RemediationTask", back_populates="comments")
    author = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "body": self.body,
            "author_name": self.author.full_name if self.author else "system",
            "created_at": to_iso(self.created_at),
        }
