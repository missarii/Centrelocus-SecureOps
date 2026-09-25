"""Dashboard analytics. Every number is computed from database records."""
from datetime import datetime, time, timedelta

from flask import Blueprint, request
from sqlalchemy import func

from app.common.permissions.decorators import require_permissions
from app.common.utilities.responses import ok
from app.common.utilities.time import parse_iso, utcnow
from app.extensions import db
from app.modules.assessments.models import AssessmentJob, AssessmentResult
from app.modules.assets.models import Asset
from app.modules.incidents.models import ACTIVE_STATUSES, Incident
from app.modules.remediation.models import RemediationTask
from app.modules.vulnerabilities.models import OPEN_STATUSES, Vulnerability

bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def _filters():
    args = request.args
    f = {
        "date_from": parse_iso(args.get("date_from")) if args.get("date_from") else utcnow() - timedelta(days=184),
        "date_to": parse_iso(args.get("date_to")) if args.get("date_to") else utcnow(),
        "application": args.get("application"),
        "environment": args.get("environment"),
        "severity": args.getlist("severity"),
        "status": args.getlist("status"),
        "assigned_to": args.get("assigned_to"),
        "category": args.get("category"),
    }
    return f


def _vuln_query(f):
    query = Vulnerability.query
    if f["application"] or f["environment"]:
        query = query.join(Asset, Vulnerability.affected_asset_id == Asset.id)
        if f["application"]:
            query = query.filter(Asset.application == f["application"])
        if f["environment"]:
            query = query.filter(Asset.environment == f["environment"])
    query = query.filter(Vulnerability.first_detected_at >= f["date_from"],
                         Vulnerability.first_detected_at <= f["date_to"])
    if f["severity"]:
        query = query.filter(Vulnerability.severity.in_(f["severity"]))
    if f["status"]:
        query = query.filter(Vulnerability.status.in_(f["status"]))
    if f["assigned_to"]:
        query = query.filter(Vulnerability.assigned_to == f["assigned_to"])
    if f["category"]:
        query = query.filter(Vulnerability.category == f["category"])
    return query


def _incident_query(f):
    query = Incident.query
    if f["application"] or f["environment"]:
        query = query.join(Asset, Incident.affected_asset_id == Asset.id)
        if f["application"]:
            query = query.filter(Asset.application == f["application"])
        if f["environment"]:
            query = query.filter(Asset.environment == f["environment"])
    query = query.filter(Incident.created_at >= f["date_from"], Incident.created_at <= f["date_to"])
    if f["severity"]:
        query = query.filter(Incident.severity.in_(f["severity"]))
    if f["status"]:
        query = query.filter(Incident.status.in_(f["status"]))
    if f["assigned_to"]:
        query = query.filter(Incident.assigned_analyst == f["assigned_to"])
    return query


def _mean_hours(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 1)


def _incident_metrics(incidents):
    mttr = []
    mttd = []
    for incident in incidents:
        if incident.resolved_at:
            mttr.append((incident.resolved_at - incident.created_at).total_seconds() / 3600)
        detected = incident.detected_at or incident.created_at
        later = [e.created_at for e in incident.timeline if e.created_at > (incident.created_at or detected)
                 and e.event_type in ("status_changed", "assigned")]
        if later:
            mttd.append((min(later) - detected).total_seconds() / 3600)
    return mttd, mttr


def _posture_score(open_vulns, open_incidents) -> dict:
    weights = {"critical": 12, "high": 6, "medium": 2, "low": 0.5, "informational": 0}
    penalty = sum(weights.get(v.severity, 0) for v in open_vulns) + len(open_incidents) * 6
    score = max(0, min(100, round(100 - penalty, 1)))
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "E"
    return {"score": score, "grade": grade, "open_penalty": round(penalty, 1)}


@bp.get("/overview")
@require_permissions("dashboard.read")
def overview():
    f = _filters()
    vuln_q = _vuln_query(f)
    incident_q = _incident_query(f)
    vulns = vuln_q.all()
    incidents = incident_q.all()
    open_vulns = [v for v in vulns if v.status in OPEN_STATUSES]
    open_incidents = [i for i in incidents if i.status in ACTIVE_STATUSES]
    jobs = AssessmentJob.query.filter(AssessmentJob.created_at >= f["date_from"],
                                      AssessmentJob.created_at <= f["date_to"]).all()
    failed_checks = AssessmentResult.query.join(AssessmentJob).filter(
        AssessmentResult.status == "failed",
        AssessmentJob.created_at >= f["date_from"],
        AssessmentJob.created_at <= f["date_to"],
    ).count()
    tasks = RemediationTask.query.all()
    overdue_tasks = [t for t in tasks if t.is_overdue]
    mttd, mttr = _incident_metrics(incidents)
    by_severity = {s: sum(1 for v in open_vulns if v.severity == s) for s in
                   ("critical", "high", "medium", "low", "informational")}

    stats = {
        "total_findings": len(vulns),
        "open_findings": len(open_vulns),
        "critical_vulnerabilities": by_severity["critical"],
        "high_vulnerabilities": by_severity["high"],
        "open_incidents": len(open_incidents),
        "investigating_incidents": sum(1 for i in incidents if i.status in ("investigating", "contained", "eradicating", "recovering")),
        "resolved_incidents": sum(1 for i in incidents if i.status == "closed"),
        "overdue_remediation_tasks": len(overdue_tasks),
        "checks_executed": sum(1 for j in jobs if j.status == "completed"),
        "failed_checks": failed_checks,
        "mttd_hours": _mean_hours(mttd),
        "mttr_hours": _mean_hours(mttr),
        "active_assets": Asset.query.filter_by(is_active=True).count(),
        "assets_at_risk": Asset.query.filter_by(is_active=True, security_status="at_risk").count(),
    }
    posture = _posture_score(open_vulns, open_incidents)
    stats["posture"] = posture
    return ok({"statistics": stats, "filters": {k: (str(v) if isinstance(v, datetime) else v)
                                                for k, v in f.items()}}, "Dashboard overview retrieved")


@bp.get("/trends")
@require_permissions("dashboard.read")
def trends():
    days = min(max(int(request.args.get("days", 30) or 30), 1), 540)
    end = utcnow()
    start = end - timedelta(days=days)
    buckets = {}
    cursor = start.date()
    while cursor <= end.date():
        buckets[cursor.isoformat()] = {
            "date": cursor.isoformat(), "findings": 0, "resolved_findings": 0,
            "incidents": 0, "resolved_incidents": 0, "assessments": 0,
        }
        cursor += timedelta(days=1)

    for v in Vulnerability.query.filter(Vulnerability.first_detected_at >= start).all():
        key = v.first_detected_at.date().isoformat()
        if key in buckets:
            buckets[key]["findings"] += 1
    for v in Vulnerability.query.filter(Vulnerability.resolved_at >= start).all():
        key = v.resolved_at.date().isoformat()
        if key in buckets:
            buckets[key]["resolved_findings"] += 1
    for i in Incident.query.filter(Incident.created_at >= start).all():
        key = i.created_at.date().isoformat()
        if key in buckets:
            buckets[key]["incidents"] += 1
    for i in Incident.query.filter(Incident.resolved_at >= start).all():
        key = i.resolved_at.date().isoformat()
        if key in buckets:
            buckets[key]["resolved_incidents"] += 1
    for j in AssessmentJob.query.filter(AssessmentJob.created_at >= start).all():
        key = j.created_at.date().isoformat()
        if key in buckets:
            buckets[key]["assessments"] += 1

    severity_rows = db.session.query(Vulnerability.severity, func.count(Vulnerability.id)).filter(
        Vulnerability.status.in_(OPEN_STATUSES)).group_by(Vulnerability.severity).all()
    status_rows = db.session.query(Incident.status, func.count(Incident.id)).group_by(Incident.status).all()
    by_application = db.session.query(
        Asset.application, func.count(Vulnerability.id)
    ).join(Vulnerability, Vulnerability.affected_asset_id == Asset.id).filter(
        Vulnerability.status.in_(OPEN_STATUSES), Asset.application != ""
    ).group_by(Asset.application).order_by(func.count(Vulnerability.id).desc()).limit(10).all()
    most_affected = db.session.query(
        Asset.name, Asset.id, func.count(Vulnerability.id)
    ).join(Vulnerability, Vulnerability.affected_asset_id == Asset.id).filter(
        Vulnerability.status.in_(OPEN_STATUSES)
    ).group_by(Asset.id, Asset.name).order_by(func.count(Vulnerability.id).desc()).limit(8).all()
    check_history = AssessmentJob.query.order_by(AssessmentJob.created_at.desc()).limit(15).all()
    task_total = RemediationTask.query.count()
    task_completed = RemediationTask.query.filter_by(status="completed").count()
    task_overdue = sum(1 for t in RemediationTask.query.all() if t.is_overdue)

    return ok({
        "series": list(buckets.values()),
        "vulnerability_severity": {sev: count for sev, count in severity_rows},
        "incident_status": {status: count for status, count in status_rows},
        "findings_by_application": [{"application": app or "Unassigned", "count": count} for app, count in by_application],
        "most_affected_assets": [{"id": aid, "name": name, "count": count} for name, aid, count in most_affected],
        "assessment_history": [{"id": j.id, "name": j.assessment.name if j.assessment else "Assessment",
                                "status": j.status, "created_at": j.created_at.isoformat(),
                                "failed": (j.summary or {}).get("failed", 0)} for j in check_history],
        "remediation_performance": {
            "total": task_total, "completed": task_completed, "overdue": task_overdue,
            "completion_rate": round((task_completed / task_total) * 100, 1) if task_total else 0,
        },
    }, "Dashboard trends retrieved")


@bp.get("/security-posture")
@require_permissions("dashboard.read")
def security_posture():
    f = _filters()
    vulns = _vuln_query(f).all()
    incidents = _incident_query(f).all()
    open_vulns = [v for v in vulns if v.status in OPEN_STATUSES]
    score = _posture_score(open_vulns, [i for i in incidents if i.status in ACTIVE_STATUSES])

    per_application: dict[str, dict] = {}
    for vuln in open_vulns:
        asset = vuln.asset
        key = asset.application if asset and asset.application else "Unassigned"
        entry = per_application.setdefault(key, {"application": key, "open": 0, "critical": 0, "high": 0})
        entry["open"] += 1
        if vuln.severity == "critical":
            entry["critical"] += 1
        if vuln.severity == "high":
            entry["high"] += 1

    resolved = [v for v in vulns if v.resolved_at and v.due_date]
    within_sla = sum(1 for v in resolved if v.resolved_at <= v.due_date)
    assets = Asset.query.filter_by(is_active=True).all()
    status_counts = {}
    for asset in assets:
        status_counts[asset.security_status] = status_counts.get(asset.security_status, 0) + 1

    return ok({
        "posture": score,
        "applications": sorted(per_application.values(), key=lambda e: e["open"], reverse=True),
        "asset_status": status_counts,
        "sla_compliance": round((within_sla / len(resolved)) * 100, 1) if resolved else None,
        "severity_breakdown": {s: sum(1 for v in open_vulns if v.severity == s) for s in
                               ("critical", "high", "medium", "low", "informational")},
    }, "Security posture retrieved")


@bp.get("/filter-options")
@require_permissions("dashboard.read")
def filter_options():
    from app.modules.users.models import User
    applications = [r[0] for r in db.session.query(Asset.application).filter(Asset.application != "").distinct().all()]
    categories = [r[0] for r in db.session.query(Vulnerability.category).distinct().all()]
    owners = [{"id": u.id, "name": u.full_name} for u in User.query.filter_by(is_active=True).order_by(User.full_name).all()]
    return ok({
        "applications": sorted(applications),
        "environments": ["development", "staging", "production"],
        "severities": ["critical", "high", "medium", "low", "informational"],
        "incident_statuses": ["detected", "registered", "triaged", "assigned", "investigating",
                              "contained", "eradicating", "recovering", "verification", "closed"],
        "categories": sorted(categories),
        "assignees": owners,
    }, "Dashboard filters retrieved")
