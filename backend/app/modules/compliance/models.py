"""Compliance frameworks, controls and evidence records."""
from app.common.models import BaseModel
from app.extensions import db

CONTROL_STATUSES = ["not_started", "implemented", "partially_implemented", "needs_review", "not_applicable"]
REVIEW_STATUSES = ["pending", "approved", "rejected"]


class ComplianceFramework(BaseModel):
    __tablename__ = "compliance_frameworks"

    key = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    version = db.Column(db.String(40), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")

    controls = db.relationship("ComplianceControl", back_populates="framework", lazy="selectin")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "key": self.key,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "control_count": len(self.controls),
        }


class ComplianceControl(BaseModel):
    __tablename__ = "compliance_controls"

    framework_id = db.Column(db.String(36), db.ForeignKey("compliance_frameworks.id", ondelete="CASCADE"), nullable=False, index=True)
    control_ref = db.Column(db.String(60), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    category = db.Column(db.String(80), nullable=False, default="")
    owner_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    implementation_status = db.Column(db.String(30), nullable=False, default="not_started", index=True)
    implementation_notes = db.Column(db.Text, nullable=False, default="")
    last_reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    framework = db.relationship("ComplianceFramework", back_populates="controls")
    owner = db.relationship("User", lazy="joined")
    evidence = db.relationship("ComplianceEvidence", back_populates="control", cascade="all, delete-orphan", lazy="selectin")

    __table_args__ = (db.UniqueConstraint("framework_id", "control_ref", name="uq_control_per_framework"),)

    def to_dict(self, include_evidence=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "framework_id": self.framework_id,
            "framework_name": self.framework.name if self.framework else None,
            "control_ref": self.control_ref,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "owner_id": self.owner_id,
            "owner_name": self.owner.full_name if self.owner else None,
            "implementation_status": self.implementation_status,
            "implementation_notes": self.implementation_notes,
            "last_reviewed_at": to_iso(self.last_reviewed_at),
            "evidence_count": len(self.evidence),
            "created_at": to_iso(self.created_at),
        }
        if include_evidence:
            data["evidence"] = [e.to_dict() for e in self.evidence]
        return data


class ComplianceEvidence(BaseModel):
    __tablename__ = "compliance_evidence"

    control_id = db.Column(db.String(36), db.ForeignKey("compliance_controls.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    original_name = db.Column(db.String(255), nullable=True)
    file_path = db.Column(db.String(500), nullable=True)
    content_type = db.Column(db.String(120), nullable=True)
    size_bytes = db.Column(db.Integer, nullable=True)
    sha256 = db.Column(db.String(64), nullable=True)
    review_status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    review_notes = db.Column(db.Text, nullable=False, default="")
    reviewed_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    uploaded_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    control = db.relationship("ComplianceControl", back_populates="evidence")
    uploader = db.relationship("User", foreign_keys=[uploaded_by], lazy="joined")
    reviewer = db.relationship("User", foreign_keys=[reviewed_by], lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "control_id": self.control_id,
            "title": self.title,
            "description": self.description,
            "original_name": self.original_name,
            "content_type": self.content_type,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "review_status": self.review_status,
            "review_notes": self.review_notes,
            "reviewed_at": to_iso(self.reviewed_at),
            "uploaded_by_name": self.uploader.full_name if self.uploader else None,
            "reviewed_by_name": self.reviewer.full_name if self.reviewer else None,
            "created_at": to_iso(self.created_at),
        }


class ComplianceAssessment(BaseModel):
    """History of control reviews (distinct from a certification claim)."""
    __tablename__ = "compliance_assessments"

    control_id = db.Column(db.String(36), db.ForeignKey("compliance_controls.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False)
    notes = db.Column(db.Text, nullable=False, default="")
    assessed_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assessed_at = db.Column(db.DateTime(timezone=True), nullable=False)
    assessor = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "control_id": self.control_id,
            "status": self.status,
            "notes": self.notes,
            "assessor_name": self.assessor.full_name if self.assessor else None,
            "assessed_at": to_iso(self.assessed_at),
        }
