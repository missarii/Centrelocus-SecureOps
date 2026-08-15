"""Vulnerability lifecycle business logic."""
import hashlib

from app.common.exceptions.errors import ConflictError, NotFoundError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.domain import next_reference, severity_from_cvss, sla_due_date
from app.common.utilities.notifications import notify
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.assessments.engine import refresh_asset_status
from app.modules.assets.models import Asset
from app.modules.remediation.models import RemediationTask
from app.modules.users.models import User
from app.modules.vulnerabilities.models import SEVERITIES, Vulnerability, VulnerabilityEvidence

CLOSED = ("resolved", "false_positive", "accepted_risk")


def get_vuln(vuln_id: str) -> Vulnerability:
    vuln = db.session.get(Vulnerability, vuln_id)
    if not vuln:
        raise NotFoundError("Vulnerability not found")
    return vuln


def fingerprint_for(asset_id, title, component) -> str:
    raw = f"{asset_id or ''}|manual|{title}|{component}".lower()
    return hashlib.sha256(raw.encode()).hexdigest()


def create_vulnerability(data: dict, actor) -> Vulnerability:
    asset = db.session.get(Asset, data["affected_asset_id"]) if data.get("affected_asset_id") else None
    if data.get("affected_asset_id") and not asset:
        raise ValidationError("Affected asset does not exist", {"affected_asset_id": ["Not found."]})
    score = data.get("cvss_score")
    if score is not None and not (0 <= score <= 10):
        raise ValidationError("CVSS score must be between 0 and 10", {"cvss_score": ["Out of range."]})
    severity = data.get("severity") or severity_from_cvss(score)
    if severity not in SEVERITIES:
        raise ValidationError("Invalid severity", {"severity": ["Invalid value."]})
    fingerprint = fingerprint_for(data.get("affected_asset_id"), data["title"], data.get("affected_component", ""))
    duplicate = Vulnerability.query.filter_by(fingerprint=fingerprint).first()
    if duplicate and duplicate.status not in CLOSED:
        raise ConflictError(f"An open finding with the same title and asset already exists ({duplicate.reference})",
                            errors={"duplicate_id": [duplicate.id]})
    now = utcnow()
    vuln = Vulnerability(
        reference=next_reference("VULN", Vulnerability),
        title=data["title"],
        description=data.get("description", ""),
        category=data["category"],
        cve_id=data.get("cve_id"),
        cvss_score=score,
        cvss_version=data.get("cvss_version", "3.1"),
        severity=severity,
        affected_asset_id=data.get("affected_asset_id"),
        affected_component=data.get("affected_component", ""),
        detection_source=data.get("detection_source", "manual"),
        remediation_recommendation=data.get("remediation_recommendation", ""),
        status="open",
        first_detected_at=now,
        last_detected_at=now,
        due_date=sla_due_date(severity),
        fingerprint=fingerprint,
        created_by=actor.id if actor else None,
    )
    db.session.add(vuln)
    db.session.flush()
    write_audit("vulnerability.created", "vulnerability", vuln.id, actor=actor,
                new_state={"reference": vuln.reference, "severity": severity, "status": "open"})
    db.session.commit()
    if severity in ("critical", "high"):
        from app.common.utilities.notifications import notify_permission
        notify_permission("vulnerabilities.read", "critical_vulnerability",
                          f"{severity.title()} vulnerability: {vuln.title}",
                          f"{vuln.reference} affects {asset.name if asset else 'an unlinked asset'}.",
                          severity=severity, link=f"/vulnerabilities/{vuln.id}")
        db.session.commit()
    return vuln


def validate_finding(vuln: Vulnerability, notes: str, actor):
    if vuln.status != "open":
        raise ValidationError("Only open findings can be validated")
    vuln.status = "validated"
    vuln.validation_notes = notes
    write_audit("vulnerability.validated", "vulnerability", vuln.id, actor=actor,
                previous_state={"status": "open"}, new_state={"status": "validated", "notes": notes})
    db.session.commit()


def assign(vuln: Vulnerability, assignee_id: str, due_date, create_task: bool, actor):
    assignee = User.query.filter_by(id=assignee_id, is_active=True).first()
    if not assignee:
        raise ValidationError("Assignee is not an active employee", {"assigned_to": ["Invalid user."]})
    if vuln.status in CLOSED:
        raise ValidationError("Closed findings cannot be assigned")
    previous = {"status": vuln.status, "assigned_to": vuln.assigned_to}
    vuln.assigned_to = assignee.id
    vuln.status = "assigned"
    if due_date:
        vuln.due_date = due_date
    task = None
    if create_task:
        task = RemediationTask(
            reference=next_reference("TASK", RemediationTask),
            vulnerability_id=vuln.id,
            title=f"Remediate: {vuln.title}",
            description=vuln.remediation_recommendation or vuln.description,
            assigned_to=assignee.id,
            status="assigned",
            priority=vuln.severity,
            due_date=vuln.due_date,
            created_by=actor.id,
        )
        db.session.add(task)
    notify(assignee, "new_incident" if False else "remediation_overdue" if False else "system",
           f"Security finding assigned: {vuln.title}",
           f"{vuln.reference} ({vuln.severity}) is now assigned to you.",
           severity=vuln.severity, link=f"/vulnerabilities/{vuln.id}")
    write_audit("vulnerability.assigned", "vulnerability", vuln.id, actor=actor, previous_state=previous,
                new_state={"status": "assigned", "assigned_to": assignee.id, "due_date": str(vuln.due_date)})
    db.session.commit()
    return task


def verify(vuln: Vulnerability, passed: bool, notes: str, actor):
    if vuln.status not in ("pending_verification", "in_progress", "assigned", "validated", "open"):
        raise ValidationError("This finding is not awaiting verification")
    previous = {"status": vuln.status}
    if passed:
        vuln.status = "resolved"
        vuln.resolved_at = utcnow()
        vuln.verified_by = actor.id
        vuln.verified_at = utcnow()
        vuln.validation_notes = notes
        for task in vuln.remediation_tasks:
            if task.status != "completed":
                task.status = "completed"
                task.completed_at = utcnow()
                task.verified_by = actor.id
                task.verification_notes = notes
    else:
        vuln.status = "in_progress"
        vuln.validation_notes = notes
    if vuln.assigned_to:
        notify(db.session.get(User, vuln.assigned_to), "vulnerability_resolved" if passed else "assessment_failed",
               f"Verification {'passed' if passed else 'failed'}: {vuln.title}",
               notes or "No notes supplied.", severity="informational" if passed else "high",
               link=f"/vulnerabilities/{vuln.id}")
    write_audit("vulnerability.verified" if passed else "vulnerability.verification_failed",
                "vulnerability", vuln.id, actor=actor, previous_state=previous,
                new_state={"status": vuln.status, "notes": notes})
    asset = db.session.get(Asset, vuln.affected_asset_id) if vuln.affected_asset_id else None
    if asset:
        db.session.flush()
        refresh_asset_status(asset)
    db.session.commit()


def close_as_false_positive(vuln: Vulnerability, reason: str, actor):
    if vuln.status in ("resolved",):
        raise ValidationError("Resolved findings cannot be marked as false positives")
    previous = {"status": vuln.status}
    vuln.status = "false_positive"
    vuln.false_positive_reason = reason
    write_audit("vulnerability.false_positive", "vulnerability", vuln.id, actor=actor,
                previous_state=previous, new_state={"status": "false_positive", "reason": reason})
    asset = db.session.get(Asset, vuln.affected_asset_id) if vuln.affected_asset_id else None
    if asset:
        db.session.flush()
        refresh_asset_status(asset)
    db.session.commit()


def accept_risk(vuln: Vulnerability, reason: str, actor):
    previous = {"status": vuln.status}
    vuln.status = "accepted_risk"
    vuln.validation_notes = reason
    write_audit("vulnerability.risk_accepted", "vulnerability", vuln.id, actor=actor,
                previous_state=previous, new_state={"status": "accepted_risk", "reason": reason})
    asset = db.session.get(Asset, vuln.affected_asset_id) if vuln.affected_asset_id else None
    if asset:
        db.session.flush()
        refresh_asset_status(asset)
    db.session.commit()


def add_evidence(vuln: Vulnerability, kind: str, content: str, upload: dict | None, actor):
    evidence = VulnerabilityEvidence(
        vulnerability_id=vuln.id, kind=kind, content=content,
        created_by=actor.id if actor else None,
        **(upload or {}),
    )
    db.session.add(evidence)
    write_audit("vulnerability.evidence_added", "vulnerability", vuln.id, actor=actor,
                new_state={"kind": kind, "file": (upload or {}).get("original_name")})
    db.session.commit()
    return evidence


def statistics() -> dict:
    from sqlalchemy import func
    from app.modules.vulnerabilities.models import OPEN_STATUSES
    by_severity = dict(db.session.query(Vulnerability.severity, func.count(Vulnerability.id)).group_by(Vulnerability.severity).all())
    by_status = dict(db.session.query(Vulnerability.status, func.count(Vulnerability.id)).group_by(Vulnerability.status).all())
    total = sum(by_severity.values())
    open_total = Vulnerability.query.filter(Vulnerability.status.in_(OPEN_STATUSES)).count()
    overdue = sum(1 for v in Vulnerability.query.filter(Vulnerability.status.in_(OPEN_STATUSES)).all() if v.is_overdue)
    return {
        "total": total,
        "open": open_total,
        "overdue": overdue,
        "by_severity": {s: int(by_severity.get(s, 0)) for s in SEVERITIES},
        "by_status": {k: int(v) for k, v in by_status.items()},
    }
