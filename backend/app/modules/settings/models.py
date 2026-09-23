"""Generated report metadata and system integration settings."""
from app.common.models import BaseModel
from app.extensions import db


class Report(BaseModel):
    __tablename__ = "reports"

    report_type = db.Column(db.String(60), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    format = db.Column(db.String(10), nullable=False, default="pdf")
    parameters = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    file_path = db.Column(db.String(500), nullable=True)
    error = db.Column(db.Text, nullable=True)
    generated_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    requester = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "report_type": self.report_type,
            "title": self.title,
            "format": self.format,
            "parameters": self.parameters,
            "status": self.status,
            "error": self.error,
            "generated_by_name": self.requester.full_name if self.requester else None,
            "generated_at": to_iso(self.generated_at),
            "created_at": to_iso(self.created_at),
        }


class Integration(BaseModel):
    """External tool configuration. Secrets stay in environment variables."""
    __tablename__ = "integrations"

    name = db.Column(db.String(120), nullable=False, unique=True)
    kind = db.Column(db.String(40), nullable=False, index=True)
    base_url = db.Column(db.String(500), nullable=False, default="")
    config = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="not_configured", index=True)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    last_checked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_message = db.Column(db.String(500), nullable=False, default="")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "base_url": self.base_url,
            "config": self.config,
            "status": self.status,
            "is_enabled": self.is_enabled,
            "last_checked_at": to_iso(self.last_checked_at),
            "last_message": self.last_message,
        }


class SecurityPolicy(BaseModel):
    __tablename__ = "security_policies"

    key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    value = db.Column(db.JSON, nullable=True)
    description = db.Column(db.String(255), nullable=False, default="")
    category = db.Column(db.String(60), nullable=False, default="general")
    updated_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "key": self.key,
            "value": self.value,
            "description": self.description,
            "category": self.category,
            "updated_at": to_iso(self.updated_at),
        }
