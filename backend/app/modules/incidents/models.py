"""Security incident models and lifecycle definition."""
from app.common.models import BaseModel
from app.extensions import db

INCIDENT_CATEGORIES = [
    "unauthorized_access", "suspicious_login", "data_exposure", "malware",
    "api_abuse", "account_compromise", "infrastructure_misconfiguration",
    "suspicious_network", "policy_violation", "third_party_alert",
]
INCIDENT_STATUSES = [
    "detected", "registered", "triaged", "assigned", "investigating",
    "contained", "eradicating", "recovering", "verification", "closed",
]
ACTIVE_STATUSES = ["detected", "registered", "triaged", "assigned", "investigating", "contained", "eradicating", "recovering", "verification"]
PRIORITIES = ["p1", "p2", "p3", "p4"]

# Allowed forward transitions for the incident lifecycle.
TRANSITIONS = {
    "detected": ["registered"],
    "registered": ["triaged", "investigating"],
    "triaged": ["assigned", "investigating", "closed"],
    "assigned": ["investigating", "closed"],
    "investigating": ["contained", "closed"],
    "contained": ["eradicating", "recovering", "investigating"],
    "eradicating": ["recovering"],
    "recovering": ["verification", "contained"],
    "verification": ["closed", "investigating"],
    "closed": ["investigating"],
}


class Incident(BaseModel):
    __tablename__ = "incidents"

    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    category = db.Column(db.String(60), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, index=True)
    priority = db.Column(db.String(5), nullable=False, default="p3", index=True)
    affected_asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True)
    detection_source = db.Column(db.String(80), nullable=False, default="manual")
    reported_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assigned_analyst = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default="registered", index=True)
    response_checklist = db.Column(db.JSON, nullable=True)
    root_cause = db.Column(db.Text, nullable=False, default="")
    resolution = db.Column(db.Text, nullable=False, default="")
    post_incident_report = db.Column(db.Text, nullable=False, default="")
    detected_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    contained_at = db.Column(db.DateTime(timezone=True), nullable=True)
    resolved_at = db.Column(db.DateTime(timezone=True), nullable=True)
    closed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    sla_due_at = db.Column(db.DateTime(timezone=True), nullable=True, index=True)
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    asset = db.relationship("Asset", lazy="joined")
    analyst = db.relationship("User", foreign_keys=[assigned_analyst], lazy="joined")
    reporter = db.relationship("User", foreign_keys=[reported_by], lazy="joined")
    timeline = db.relationship("IncidentTimeline", back_populates="incident", cascade="all, delete-orphan", lazy="selectin")
    comments = db.relationship("IncidentComment", back_populates="incident", cascade="all, delete-orphan", lazy="selectin")
    attachments = db.relationship("IncidentAttachment", back_populates="incident", cascade="all, delete-orphan", lazy="selectin")

    @property
    def is_overdue(self) -> bool:
        from app.common.utilities.time import is_past
        return self.sla_due_at is not None and self.status != "closed" and is_past(self.sla_due_at)

    def to_dict(self, include_detail=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "reference": self.reference,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "severity": self.severity,
            "priority": self.priority,
            "affected_asset_id": self.affected_asset_id,
            "affected_asset_name": self.asset.name if self.asset else None,
            "detection_source": self.detection_source,
            "reported_by": self.reported_by,
            "reported_by_name": self.reporter.full_name if self.reporter else None,
            "assigned_analyst": self.assigned_analyst,
            "analyst_name": self.analyst.full_name if self.analyst else None,
            "status": self.status,
            "is_overdue": self.is_overdue,
            "root_cause": self.root_cause,
            "resolution": self.resolution,
            "response_checklist": self.response_checklist or [],
            "detected_at": to_iso(self.detected_at),
            "contained_at": to_iso(self.contained_at),
            "resolved_at": to_iso(self.resolved_at),
            "closed_at": to_iso(self.closed_at),
            "sla_due_at": to_iso(self.sla_due_at),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_detail:
            data["timeline"] = [t.to_dict() for t in sorted(self.timeline, key=lambda t: t.created_at)]
            data["comments"] = [c.to_dict() for c in sorted(self.comments, key=lambda c: c.created_at)]
            data["attachments"] = [a.to_dict() for a in self.attachments]
            data["post_incident_report"] = self.post_incident_report
        return data


class IncidentTimeline(BaseModel):
    __tablename__ = "incident_timeline"

    incident_id = db.Column(db.String(36), db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = db.Column(db.String(60), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    actor_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    previous_state = db.Column(db.JSON, nullable=True)
    new_state = db.Column(db.JSON, nullable=True)
    incident = db.relationship("Incident", back_populates="timeline")
    actor = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "event_type": self.event_type,
            "description": self.description,
            "actor_name": self.actor.full_name if self.actor else "system",
            "created_at": to_iso(self.created_at),
        }


class IncidentComment(BaseModel):
    __tablename__ = "incident_comments"

    incident_id = db.Column(db.String(36), db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    body = db.Column(db.Text, nullable=False)
    internal = db.Column(db.Boolean, nullable=False, default=False)
    incident = db.relationship("Incident", back_populates="comments")
    author = db.relationship("User", lazy="joined")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "body": self.body,
            "internal": self.internal,
            "author_name": self.author.full_name if self.author else "system",
            "created_at": to_iso(self.created_at),
        }


class IncidentAttachment(BaseModel):
    __tablename__ = "incident_attachments"

    incident_id = db.Column(db.String(36), db.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    content_type = db.Column(db.String(120), nullable=False, default="")
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    sha256 = db.Column(db.String(64), nullable=False, default="")
    uploaded_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploader = db.relationship("User", lazy="joined")
    incident = db.relationship("Incident", back_populates="attachments")

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "original_name": self.original_name,
            "content_type": self.content_type,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "uploaded_by_name": self.uploader.full_name if self.uploader else None,
            "created_at": to_iso(self.created_at),
        }
