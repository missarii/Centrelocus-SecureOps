"""Report data collection and PDF/CSV/XLSX rendering."""
import csv
import io
import os
from datetime import timedelta
from pathlib import Path

from flask import current_app
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.common.exceptions.errors import ValidationError
from app.common.utilities.time import to_iso, utcnow
from app.extensions import db
from app.modules.assessments.models import AssessmentJob, AssessmentResult
from app.modules.assets.models import Asset
from app.modules.audit.models import AuditLog
from app.modules.compliance.models import ComplianceControl
from app.modules.incidents.models import Incident
from app.modules.remediation.models import RemediationTask
from app.modules.settings.models import Report
from app.modules.vulnerabilities.models import Vulnerability

REPORT_TYPES = {
    "posture": "Overall security posture",
    "vulnerabilities": "Vulnerability assessment",
    "incidents": "Incident response",
    "remediation": "Remediation performance",
    "assets": "Asset security",
    "assessments": "Security assessment execution",
    "compliance": "Compliance evidence",
    "audit": "Audit activity",
    "sla": "SLA performance",
}
FORMATS = ["pdf", "csv", "xlsx"]


def _vuln_rows() -> tuple[list[str], list[list]]:
    rows = []
    for v in Vulnerability.query.order_by(Vulnerability.first_detected_at.desc()).limit(5000).all():
        rows.append([v.reference, v.title[:80], v.severity, v.status, v.cve_id or "",
                     v.cvss_score if v.cvss_score is not None else "", v.asset.name if v.asset else "",
                     v.assignee.full_name if v.assignee else "", to_iso(v.first_detected_at),
                     to_iso(v.due_date), "yes" if v.is_overdue else "no"])
    return ["Reference", "Title", "Severity", "Status", "CVE", "CVSS", "Asset", "Assignee",
            "First detected", "Due date", "Overdue"], rows


def _incident_rows() -> tuple[list[str], list[list]]:
    rows = []
    for i in Incident.query.order_by(Incident.created_at.desc()).limit(5000).all():
        rows.append([i.reference, i.title[:80], i.severity, i.priority, i.status,
                     i.asset.name if i.asset else "", i.analyst.full_name if i.analyst else "",
                     to_iso(i.created_at), to_iso(i.resolved_at)])
    return ["Reference", "Title", "Severity", "Priority", "Status", "Asset", "Analyst",
            "Created", "Resolved"], rows


def _task_rows() -> tuple[list[str], list[list]]:
    rows = []
    for t in RemediationTask.query.order_by(RemediationTask.created_at.desc()).limit(5000).all():
        rows.append([t.reference, t.title[:80], t.priority, t.status,
                     t.assignee.full_name if t.assignee else "", to_iso(t.due_date),
                     to_iso(t.completed_at), "yes" if t.is_overdue else "no"])
    return ["Reference", "Title", "Priority", "Status", "Assignee", "Due", "Completed", "Overdue"], rows


def _asset_rows() -> tuple[list[str], list[list]]:
    rows = []
    for a in Asset.query.filter_by(is_active=True).order_by(Asset.name).limit(5000).all():
        open_count = sum(1 for v in Vulnerability.query.filter_by(affected_asset_id=a.id).all()
                         if v.status not in ("resolved", "false_positive", "accepted_risk"))
        rows.append([a.asset_code, a.name, a.asset_type, a.environment, a.criticality,
                     a.security_status, a.owner.full_name if a.owner else "", open_count,
                     to_iso(a.last_assessed_at)])
    return ["Code", "Name", "Type", "Environment", "Criticality", "Security status", "Owner",
            "Open findings", "Last assessed"], rows


def _assessment_rows() -> tuple[list[str], list[list]]:
    rows = []
    for j in AssessmentJob.query.order_by(AssessmentJob.created_at.desc()).limit(5000).all():
        summary = j.summary or {}
        rows.append([j.id[:8], j.assessment.name if j.assessment else "", j.asset.name if j.asset else "",
                     j.status, j.trigger, summary.get("checks", ""), summary.get("failed", ""),
                     j.findings_created, to_iso(j.created_at)])
    return ["Job", "Assessment", "Asset", "Status", "Trigger", "Checks", "Failed", "New findings", "Created"], rows


def _compliance_rows() -> tuple[list[str], list[list]]:
    rows = []
    for c in ComplianceControl.query.order_by(ComplianceControl.control_ref).limit(5000).all():
        rows.append([c.framework.name if c.framework else "", c.control_ref, c.title[:80],
                     c.implementation_status, c.owner.full_name if c.owner else "",
                     len(c.evidence), to_iso(c.last_reviewed_at)])
    return ["Framework", "Control", "Title", "Status", "Owner", "Evidence items", "Last reviewed"], rows


def _audit_rows() -> tuple[list[str], list[list]]:
    rows = []
    for e in AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(5000).all():
        rows.append([to_iso(e.timestamp), e.actor_email, e.action, e.resource_type,
                     e.resource_id or "", e.outcome, e.source_ip])
    return ["Timestamp", "Actor", "Action", "Resource type", "Resource ID", "Outcome", "Source IP"], rows


def _posture_rows() -> tuple[list[str], list[list]]:
    total = Vulnerability.query.count()
    open_ = Vulnerability.query.filter(Vulnerability.status.notin_(["resolved", "false_positive", "accepted_risk"])).count()
    critical = Vulnerability.query.filter_by(severity="critical").count()
    incidents_open = Incident.query.filter(Incident.status != "closed").count()
    tasks_overdue = sum(1 for t in RemediationTask.query.all() if t.is_overdue)
    rows = [
        ["Total findings", total], ["Open findings", open_], ["Critical findings", critical],
        ["Open incidents", incidents_open], ["Overdue remediation tasks", tasks_overdue],
        ["Active assets", Asset.query.filter_by(is_active=True).count()],
        ["Completed assessments", AssessmentJob.query.filter_by(status="completed").count()],
    ]
    return ["Metric", "Value"], rows


def _sla_rows() -> tuple[list[str], list[list]]:
    rows = []
    for v in Vulnerability.query.filter(Vulnerability.resolved_at.isnot(None)).limit(5000).all():
        within = v.resolved_at <= v.due_date if v.due_date else None
        rows.append([v.reference, v.title[:80], v.severity, to_iso(v.first_detected_at),
                     to_iso(v.resolved_at), to_iso(v.due_date), "met" if within else "missed" if within is not None else "unknown"])
    return ["Reference", "Title", "Severity", "Detected", "Resolved", "Due", "SLA"], rows


COLLECTORS = {
    "vulnerabilities": _vuln_rows, "incidents": _incident_rows, "remediation": _task_rows,
    "assets": _asset_rows, "assessments": _assessment_rows, "compliance": _compliance_rows,
    "audit": _audit_rows, "posture": _posture_rows, "sla": _sla_rows,
}


def _write_pdf(path: Path, title: str, headers: list[str], rows: list[list]):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title=title)
    story = [Paragraph(title, styles["Title"]),
             Paragraph(f"Generated {utcnow().strftime('%Y-%m-%d %H:%M UTC')} · Centrelocus SecureOps", styles["Normal"]),
             Spacer(1, 6 * mm)]
    data = [headers] + [[str(cell) for cell in row] for row in rows[:800]]
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f2540")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 6.5),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c9d4e0")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6fa")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(table)
    if len(rows) > 800:
        story.append(Paragraph(f"Showing the first 800 of {len(rows)} rows. Use CSV or XLSX for the full data set.",
                               styles["Italic"]))
    doc.build(story)


def _write_csv(path: Path, headers: list[str], rows: list[list]):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)


def _write_xlsx(path: Path, title: str, headers: list[str], rows: list[list]):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report"
    sheet.append([title])
    sheet.append([f"Generated {utcnow().strftime('%Y-%m-%d %H:%M UTC')} by Centrelocus SecureOps"])
    sheet.append([])
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    for column in sheet.columns:
        letter = column[0].column_letter
        width = min(45, max(12, max(len(str(c.value or "")) for c in column) + 2))
        sheet.column_dimensions[letter].width = width
    sheet.freeze_panes = "A5"
    workbook.save(path)


def generate_report(report_type: str, fmt: str, parameters: dict, actor) -> Report:
    if report_type not in COLLECTORS:
        raise ValidationError("Unknown report type", {"report_type": [f"Allowed: {', '.join(COLLECTORS)}"]})
    if fmt not in FORMATS:
        raise ValidationError("Unknown report format", {"format": [f"Allowed: {', '.join(FORMATS)}"]})
    title = f"{REPORT_TYPES[report_type]} report"
    headers, rows = COLLECTORS[report_type]()
    report_dir = Path(current_app.config["REPORT_DIR"])
    report_dir.mkdir(parents=True, exist_ok=True)
    record = Report(report_type=report_type, title=title, format=fmt, parameters=parameters or {},
                    status="generating", generated_by=actor.id if actor else None)
    db.session.add(record)
    db.session.flush()
    path = report_dir / f"{record.id}.{fmt}"
    try:
        if fmt == "pdf":
            _write_pdf(path, title, headers, rows)
        elif fmt == "csv":
            _write_csv(path, headers, rows)
        else:
            _write_xlsx(path, title, headers, rows)
        record.file_path = str(path)
        record.status = "ready"
        record.generated_at = utcnow()
        record.parameters = {**(parameters or {}), "row_count": len(rows)}
    except Exception as err:
        record.status = "failed"
        record.error = f"{err.__class__.__name__}: {err}"
    from app.common.utilities.audit import write_audit
    write_audit("report.generated" if record.status == "ready" else "report.failed", "report", record.id,
                actor=actor, new_state={"report_type": report_type, "format": fmt, "status": record.status},
                metadata={"row_count": len(rows)})
    db.session.commit()
    return record


def analytics(days: int = 30) -> dict:
    days = min(max(days, 1), 540)
    end = utcnow()
    start = end - timedelta(days=days)
    buckets: dict[str, dict] = {}
    for offset in range(days + 1):
        day = (start + timedelta(days=offset)).date().isoformat()
        buckets[day] = {"date": day, "vulnerabilities": 0, "resolved": 0, "incidents": 0,
                        "incidents_resolved": 0, "assessments": 0}
    for v in Vulnerability.query.filter(Vulnerability.first_detected_at >= start).all():
        key = v.first_detected_at.date().isoformat()
        if key in buckets:
            buckets[key]["vulnerabilities"] += 1
    for v in Vulnerability.query.filter(Vulnerability.resolved_at >= start).all():
        key = v.resolved_at.date().isoformat()
        if key in buckets:
            buckets[key]["resolved"] += 1
    for i in Incident.query.filter(Incident.created_at >= start).all():
        key = i.created_at.date().isoformat()
        if key in buckets:
            buckets[key]["incidents"] += 1
    for i in Incident.query.filter(Incident.resolved_at >= start).all():
        key = i.resolved_at.date().isoformat()
        if key in buckets:
            buckets[key]["incidents_resolved"] += 1
    for j in AssessmentJob.query.filter(AssessmentJob.created_at >= start).all():
        key = j.created_at.date().isoformat()
        if key in buckets:
            buckets[key]["assessments"] += 1

    resolved = [v for v in Vulnerability.query.filter(Vulnerability.resolved_at.isnot(None)).all()]
    durations = [(v.resolved_at - v.first_detected_at).total_seconds() / 86400 for v in resolved]
    total_checks = AssessmentResult.query.count()
    failed_checks = AssessmentResult.query.filter_by(status="failed").count()
    return {
        "range_days": days,
        "series": list(buckets.values()),
        "remediation": {
            "average_days": round(sum(durations) / len(durations), 2) if durations else 0,
            "resolved_count": len(resolved),
        },
        "assessment_success_rate": round(((total_checks - failed_checks) / total_checks) * 100, 1) if total_checks else 0,
        "overdue_tasks": sum(1 for t in RemediationTask.query.all() if t.is_overdue),
        "unresolved_assets": db.session.query(Vulnerability.affected_asset_id).filter(
            Vulnerability.status.notin_(["resolved", "false_positive", "accepted_risk"]),
            Vulnerability.affected_asset_id.isnot(None),
        ).distinct().count(),
    }
