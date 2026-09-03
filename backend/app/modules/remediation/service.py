"""Remediation workflow services."""
from app.common.exceptions.errors import NotFoundError, PermissionDenied, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.domain import next_reference
from app.common.utilities.notifications import notify
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.remediation.models import RemediationComment, RemediationTask
from app.modules.users.models import User
from app.modules.vulnerabilities.models import Vulnerability


def get_task(task_id: str) -> RemediationTask:
    task = db.session.get(RemediationTask, task_id)
    if not task:
        raise NotFoundError("Remediation task not found")
    return task


def create_task(vuln: Vulnerability, data: dict, actor) -> RemediationTask:
    assignee_id = data.get("assigned_to") or vuln.assigned_to
    task = RemediationTask(
        reference=next_reference("TASK", RemediationTask),
        vulnerability_id=vuln.id,
        title=data["title"],
        description=data.get("description", ""),
        assigned_to=assignee_id,
        status="assigned" if assignee_id else "open",
        priority=data.get("priority") or vuln.severity,
        due_date=data.get("due_date") or vuln.due_date,
        created_by=actor.id,
    )
    db.session.add(task)
    if assignee_id:
        assignee = db.session.get(User, assignee_id)
        if assignee:
            notify(assignee, "system", f"Remediation task assigned: {task.title}",
                   f"{task.reference} is due {task.due_date}.", severity=task.priority,
                   link=f"/remediation/{task.id}")
    write_audit("remediation_task.created", "remediation_task", task.id, actor=actor,
                new_state={"vulnerability_id": vuln.id, "assigned_to": assignee_id})
    db.session.commit()
    return task


def _can_edit(task: RemediationTask, actor, permission: str) -> bool:
    return actor.has_permission(permission) and (
        task.assigned_to == actor.id or actor.has_permission("remediation.verify") or actor.has_permission("remediation.create")
    )


def update_task(task: RemediationTask, data: dict, actor):
    if not _can_edit(task, actor, "remediation.update"):
        raise PermissionDenied("You can only update tasks assigned to you")
    previous = {"status": task.status, "assigned_to": task.assigned_to, "due_date": str(task.due_date)}
    if "assigned_to" in data and data["assigned_to"]:
        assignee = User.query.filter_by(id=data["assigned_to"], is_active=True).first()
        if not assignee:
            raise ValidationError("Assignee is not active", {"assigned_to": ["Invalid user."]})
        task.assigned_to = assignee.id
        if task.status == "open":
            task.status = "assigned"
        notify(assignee, "system", f"Remediation task assigned: {task.title}",
               f"{task.reference} is now assigned to you.", severity=task.priority,
               link=f"/remediation/{task.id}")
    for field in ("title", "description", "priority", "due_date"):
        if field in data and data[field] is not None:
            setattr(task, field, data[field])
    if data.get("status") in ("open", "assigned", "in_progress") and task.status not in ("completed", "rejected"):
        task.status = data["status"]
        if task.status == "in_progress" and not task.started_at:
            task.started_at = utcnow()
    write_audit("remediation_task.updated", "remediation_task", task.id, actor=actor,
                previous_state=previous,
                new_state={"status": task.status, "assigned_to": task.assigned_to, "due_date": str(task.due_date)})
    db.session.commit()


def add_comment(task: RemediationTask, body: str, actor):
    comment = RemediationComment(task_id=task.id, author_id=actor.id, body=body)
    db.session.add(comment)
    write_audit("remediation_task.commented", "remediation_task", task.id, actor=actor)
    db.session.commit()
    return comment


def submit(task: RemediationTask, evidence: str, actor):
    if task.assigned_to != actor.id and not actor.has_permission("remediation.verify"):
        raise PermissionDenied("Only the assignee can submit remediation")
    if task.status in ("completed", "rejected"):
        raise ValidationError("This task is no longer open for submission")
    if not evidence or len(evidence) < 10:
        raise ValidationError("Describe the remediation work", {"implementation_evidence": ["Give at least 10 characters."]})
    task.implementation_evidence = evidence
    task.submitted_at = utcnow()
    task.status = "pending_verification"
    vuln = task.vulnerability
    if vuln and vuln.status not in ("resolved", "false_positive", "accepted_risk"):
        vuln.status = "pending_verification"
    from app.common.utilities.notifications import notify_permission
    notify_permission("remediation.verify", "system", f"Remediation ready for verification: {task.title}",
                      f"{task.reference} was submitted for verification.", severity="medium",
                      link=f"/remediation/{task.id}")
    write_audit("remediation_task.submitted", "remediation_task", task.id, actor=actor,
                new_state={"status": task.status})
    db.session.commit()


def review(task: RemediationTask, action: str, notes: str, actor):
    if action not in ("approve", "reject"):
        raise ValidationError("Action must be approve or reject")
    if task.status != "pending_verification":
        raise ValidationError("This task is not awaiting verification")
    if action == "approve":
        task.status = "completed"
        task.completed_at = utcnow()
        task.verified_by = actor.id
        task.verification_notes = notes
        notify(db.session.get(User, task.assigned_to) if task.assigned_to else None, "vulnerability_resolved",
               f"Remediation approved: {task.title}", notes or "Great work. The fix was approved.",
               severity="informational", link=f"/remediation/{task.id}")
        write_audit("remediation_task.approved", "remediation_task", task.id, actor=actor,
                    new_state={"status": "completed", "notes": notes})
    else:
        task.status = "rejected"
        task.verification_notes = notes
        if task.vulnerability and task.vulnerability.status == "pending_verification":
            task.vulnerability.status = "in_progress"
        notify(db.session.get(User, task.assigned_to) if task.assigned_to else None, "assignment" if False else "system",
               f"Remediation rejected: {task.title}", notes or "The fix needs more work.",
               severity="high", link=f"/remediation/{task.id}")
        write_audit("remediation_task.rejected", "remediation_task", task.id, actor=actor,
                    new_state={"status": "rejected", "notes": notes})
    db.session.commit()


def escalate_overdue(actor=None) -> int:
    from app.common.utilities.notifications import notify_permission
    overdue = [t for t in RemediationTask.query.all() if t.is_overdue]
    count = 0
    for task in overdue:
        if task.status == "overdue":
            continue
        task.status = "overdue"
        notify_permission("remediation.verify", "remediation_overdue", "Remediation task is overdue",
                          f"{task.reference}: {task.title}", severity="high",
                          link=f"/remediation/{task.id}")
        if task.assigned_to and task.assignee:
            notify(task.assignee, "remediation_overdue", "Remediation task is overdue",
                   f"{task.reference} passed its due date.", severity="high", link=f"/remediation/{task.id}")
        write_audit("remediation_task.overdue", "remediation_task", task.id, actor=actor,
                    new_state={"status": "overdue"})
        count += 1
    db.session.commit()
    return count
