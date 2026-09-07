"""In-app notification records plus delivery attempts."""
from app.common.models import BaseModel
from app.extensions import db

NOTIFICATION_TYPES = [
    "critical_vulnerability", "new_incident", "incident_assigned", "incident_escalated",
    "remediation_overdue", "assessment_completed", "assessment_failed",
    "vulnerability_resolved", "account_security", "system",
]


class Notification(BaseModel):
    __tablename__ = "notifications"

    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = db.Column(db.String(60), nullable=False, default="system", index=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False, default="")
    severity = db.Column(db.String(20), nullable=False, default="informational")
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    read_at = db.Column(db.DateTime(timezone=True), nullable=True)
    channel = db.Column(db.String(20), nullable=False, default="in_app")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "message": self.message,
            "severity": self.severity,
            "link": self.link,
            "is_read": self.is_read,
            "read_at": to_iso(self.read_at),
            "created_at": to_iso(self.created_at),
        }


class NotificationPreference(BaseModel):
    __tablename__ = "notification_preferences"

    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    in_app = db.Column(db.Boolean, nullable=False, default=True)
    email = db.Column(db.Boolean, nullable=False, default=False)
    min_severity = db.Column(db.String(20), nullable=False, default="medium")

    def to_dict(self) -> dict:
        return {"in_app": self.in_app, "email": self.email, "min_severity": self.min_severity}
