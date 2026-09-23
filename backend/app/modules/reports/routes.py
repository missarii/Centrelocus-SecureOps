"""Reporting and analytics API."""
from pathlib import Path

from flask import Blueprint, g, send_file, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.reports import service
from app.modules.settings.models import Report

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.get("")
@require_permissions("reports.read")
def list_reports():
    page, per_page = page_params()
    query = Report.query
    if request.args.get("report_type"):
        query = query.filter(Report.report_type == request.args["report_type"])
    items, meta = paginate(query.order_by(Report.created_at.desc()), page, per_page)
    meta["report_types"] = service.REPORT_TYPES
    meta["formats"] = service.FORMATS
    return ok([r.to_dict() for r in items], "Reports retrieved", meta)


@bp.post("/generate")
@require_permissions("reports.export")
def generate():
    data = validate_payload(request.get_json(silent=True), {
        "report_type": {"type": str, "required": True, "max_length": 60},
        "format": {"type": str, "required": True, "enum": service.FORMATS},
        "parameters": {"type": dict},
    })
    report = service.generate_report(data["report_type"], data["format"], data.get("parameters"), g.current_user)
    status = 201 if report.status == "ready" else 500
    return ok(report.to_dict(), "Report generated" if report.status == "ready" else "Report generation failed",
              status=status)


@bp.get("/analytics")
@require_permissions("reports.read")
def analytics():
    try:
        days = int(request.args.get("days", 30))
    except ValueError:
        days = 30
    return ok(service.analytics(days), "Analytics retrieved")


@bp.get("/<report_id>/download")
@require_permissions("reports.export")
def download(report_id):
    report = db.session.get(Report, report_id)
    if not report:
        raise NotFoundError("Report not found")
    if report.status != "ready" or not report.file_path:
        raise ValidationError("This report has no downloadable file")
    report_dir = Path(report.file_path).resolve()
    if not report_dir.exists():
        raise NotFoundError("Report file is missing")
    from app.common.utilities.audit import write_audit
    write_audit("report.downloaded", "report", report.id, actor=g.current_user,
                metadata={"format": report.format})
    db.session.commit()
    return send_file(report_dir, as_attachment=True,
                     download_name=f"{report.report_type}-{report.created_at.date()}.{report.format}",
                     mimetype={"pdf": "application/pdf", "csv": "text/csv",
                               "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[report.format])
