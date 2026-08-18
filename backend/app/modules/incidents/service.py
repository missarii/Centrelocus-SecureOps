"""Incident lifecycle business logic."""
from datetime import timedelta

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.domain import next_reference
from app.common.utilities.notifications import notify, notify_permission
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.assets.models import Asset
from app.modules.incidents.models import (
    INCIDENT_CATEGORIES, INCIDENT_STATUSES, TRANSITIONS, Incident, IncidentAttachment,
    IncidentComment, IncidentTimeline,
)
from app.modules.users.models import User

SLA_HOURS = {"critical": 4, "high": 24, "medium": 72, "low": 168, "informational": 168}
CHECKLIST_TEMPLATE = [
    {"item": "Confirm the alert and scope", "done": False},
    {"item": "Preserve evidence", "done": False},
    {"item": "Contain affected systems", "done": False},
    {"item": "Eradicate the root cause", "done": False},
    {"item": "Restore and verify service", "done": False},
    {"item": "Complete post-incident review", "done": False},
]


def get_incident(incident_id: str) -> Incident:
    incident = db.session.get(Incident, incident_id)
    if not incident:
        raise NotFoundError("Incident not found")
    return incident


def _timeline(incident: Incident, event_type: str, description: str, actor, previous=None, new=None):
    db.session.add(IncidentTimeline(
        incident_id=incident.id, event_type=event_type, description=description,
        actor_id=actor.id if actor else None, previous_state=previous, new_state=new,
    ))


def create_incident(data: dict, actor) -> Incident:
    asset = None
    if data.get("affected_asset_id"):
        asset = Asset.query.filter_by(id=data["affected_asset_id"], is_active=True).first()
        if not asset:
            raise ValidationError("Affected asset does not exist", {"affected_asset_id": ["Not found."]})
    now = utcnow()
    incident = Incident(
        reference=next_reference("INC", Incident),
        title=data["title"],
        description=data.get("description", ""),
        category=data["category"],
        severity=data["severity"],
        priority=data.get("priority", "p3"),
        affected_asset_id=data.get("affected_asset_id"),
        detection_source=data.get("detection_source", "manual"),
        reported_by=actor.id if actor else None,
        status="registered",
        detected_at=data.get("detected_at") or now,
        sla_due_at=now + timedelta(hours=SLA_HOURS.get(data["severity"], 72)),
        response_checklist=[dict(item) for item in CHECKLIST_TEMPLATE],
        created_by=actor.id if actor else None,
    )
    db.session.add(incident)
    db.session.flush()
    _timeline(incident, "created", f"Incident registered from {incident.detection_source}", actor,
              new={"status": "registered", "severity": incident.severity})
    write_audit("incident.created", "incident", incident.id, actor=actor,
                new_state={"reference": incident.reference, "severity": incident.severity})
    notify_permission("incidents.read", "new_incident", f"New {incident.severity} incident: {incident.title}",
                      f"{incident.reference} was registered.", severity=incident.severity,
                      link=f"/incidents/{incident.id}")
    db.session.commit()
    return incident


def assign(incident: Incident, analyst_id: str, actor):
    analyst = User.query.filter_by(id=analyst_id, is_active=True).first()
    if not analyst:
        raise ValidationError("Analyst is not an active employee", {"assigned_analyst": ["Invalid user."]})
    previous = {"assigned_analyst": incident.assigned_analyst, "status": incident.status}
    incident.assigned_analyst = analyst.id
    if incident.status in ("detected", "registered", "triaged"):
        incident.status = "assigned"
    _timeline(incident, "assigned", f"Assigned to {analyst.full_name}", actor,
              previous=previous, new={"assigned_analyst": analyst.id, "status": incident.status})
    notify(analyst, "incident_assigned", f"Incident assigned: {incident.title}",
           f"{incident.reference} ({incident.severity}) is now assigned to you.",
           severity=incident.severity, link=f"/incidents/{incident.id}")
    write_audit("incident.assigned", "incident", incident.id, actor=actor, previous_state=previous,
                new_state={"assigned_analyst": analyst.id, "status": incident.status})
    db.session.commit()


def transition(incident: Incident, new_status: str, note: str, actor, resolution: str = "", root_cause: str = ""):
    if new_status not in INCIDENT_STATUSES:
        raise ValidationError("Unknown incident status")
    allowed = TRANSITIONS.get(incident.status, [])
    if new_status not in allowed:
        raise ValidationError(
            f"Cannot move from {incident.status} to {new_status}",
            {"status": [f"Allowed next states: {', '.join(allowed) or 'none'}"]},
        )
    if new_status == "closed" and not (resolution or incident.resolution):
        raise ValidationError("A resolution summary is required to close an incident", {"resolution": ["Required."]})
    previous = {"status": incident.status}
    incident.status = new_status
    now = utcnow()
    if new_status == "contained":
        incident.contained_at = now
    if new_status == "verification":
        incident.resolved_at = now
    if new_status == "closed":
        incident.closed_at = now
        incident.resolution = resolution or incident.resolution
    if root_cause:
        incident.root_cause = root_cause
    _timeline(incident, "status_changed", note or f"Status changed to {new_status}", actor,
              previous=previous, new={"status": new_status})
    write_audit("incident.status_changed", "incident", incident.id, actor=actor,
                previous_state=previous, new_state={"status": new_status}, metadata={"note": note})
    if new_status == "closed" and incident.reported_by:
        notify(db.session.get(User, incident.reported_by), "system", f"Incident closed: {incident.title}",
               incident.resolution or "The incident has been closed.", link=f"/incidents/{incident.id}")
    db.session.commit()


def escalate(incident: Incident, reason: str, severity: str, actor):
    previous = {"severity": incident.severity, "priority": incident.priority}
    rank = {"informational": 1, "low": 2, "medium": 3, "high": 4, "critical": 5}
    if rank.get(severity, 0) > rank.get(incident.severity, 0):
        incident.severity = severity
        incident.priority = {"critical": "p1", "high": "p2", "medium": "p3", "low": "p4"}.get(severity, incident.priority)
        incident.sla_due_at = utcnow() + timedelta(hours=SLA_HOURS.get(severity, 72))
    _timeline(incident, "escalated", f"Escalated: {reason}", actor, previous=previous,
              new={"severity": incident.severity, "priority": incident.priority})
    write_audit("incident.escalated", "incident", incident.id, actor=actor, previous_state=previous,
                new_state={"severity": incident.severity, "priority": incident.priority, "reason": reason})
    notify_permission("incidents.escalate", "incident_escalated", f"Incident escalated: {incident.title}",
                      reason, severity=incident.severity, link=f"/incidents/{incident.id}")
    db.session.commit()


def add_comment(incident: Incident, body: str, internal: bool, actor):
    comment = IncidentComment(incident_id=incident.id, author_id=actor.id, body=body, internal=internal)
    db.session.add(comment)
    _timeline(incident, "comment_added", "Internal note added" if internal else "Comment added", actor)
    write_audit("incident.commented", "incident", incident.id, actor=actor,
                metadata={"internal": internal})
    db.session.commit()
    return comment


def add_attachment(incident: Incident, upload: dict, actor):
    attachment = IncidentAttachment(
        incident_id=incident.id, original_name=upload["original_name"], file_path=upload["file_path"],
        content_type=upload["content_type"], size_bytes=upload["size_bytes"], sha256=upload["sha256"],
        uploaded_by=actor.id,
    )
    db.session.add(attachment)
    _timeline(incident, "evidence_attached", f"Evidence attached: {upload['original_name']}", actor)
    write_audit("incident.evidence_added", "incident", incident.id, actor=actor,
                metadata={"file": upload["original_name"], "sha256": upload["sha256"]})
    db.session.commit()
    return attachment


def update_checklist(incident: Incident, items: list, actor):
    if not isinstance(items, list) or any(not isinstance(i, dict) or "item" not in i for i in items):
        raise ValidationError("Checklist must be a list of items")
    incident.response_checklist = [{"item": str(i["item"])[:200], "done": bool(i.get("done"))} for i in items]
    write_audit("incident.checklist_updated", "incident", incident.id, actor=actor)
    db.session.commit()
