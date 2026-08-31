"""Assessment execution engine: authorization, checks, normalization, dedupe."""
import hashlib
import logging
import time

from flask import current_app

from app.common.utilities.audit import write_audit
from app.common.utilities.domain import next_reference, representative_cvss, severity_rank, sla_due_date
from app.common.utilities.notifications import notify_permission
from app.common.utilities.time import utcnow
from app.extensions import db
from app.integrations.registry import adapters_for
from app.modules.assessments.models import AssessmentJob, AssessmentResult
from app.modules.assets.models import Asset
from app.modules.vulnerabilities.models import Vulnerability, VulnerabilityEvidence

logger = logging.getLogger("secureops.assessments")

SEVERITY_BY_CVSS_FALLBACK = "medium"


def _fingerprint(asset_id: str, check_key: str, affected_component: str) -> str:
    raw = f"{asset_id}|{check_key}|{affected_component}".lower()
    return hashlib.sha256(raw.encode()).hexdigest()


def refresh_asset_status(asset: Asset):
    open_vulns = Vulnerability.query.filter(
        Vulnerability.affected_asset_id == asset.id,
        Vulnerability.status.notin_(["resolved", "false_positive", "accepted_risk"]),
    ).all()
    if any(v.severity == "critical" for v in open_vulns):
        asset.security_status = "at_risk"
    elif any(v.severity in ("high", "medium") for v in open_vulns):
        asset.security_status = "attention"
    else:
        asset.security_status = "healthy"


def _upsert_finding(job: AssessmentJob, asset: Asset, result: AssessmentResult) -> tuple[Vulnerability, bool]:
    severity = result.severity or SEVERITY_BY_CVSS_FALLBACK
    component = (result.evidence or {}).get("header") or (result.evidence or {}).get("url") or result.check_name
    fingerprint = _fingerprint(asset.id, result.check_key, str(component))
    existing = Vulnerability.query.filter_by(fingerprint=fingerprint).first()
    now = utcnow()
    if existing and existing.status not in ("resolved", "false_positive", "accepted_risk"):
        previous = {"status": existing.status, "severity": existing.severity, "last_detected_at": str(existing.last_detected_at)}
        existing.last_detected_at = now
        existing.severity = severity
        existing.status = "open" if existing.status == "pending_verification" else existing.status
        existing.assessment_job_id = job.id
        write_audit(
            "vulnerability.redetected", "vulnerability", existing.id, actor=None,
            previous_state=previous, new_state={"status": existing.status, "severity": severity},
            metadata={"job_id": job.id},
        )
        return existing, False

    cvss = representative_cvss(severity)
    vuln = Vulnerability(
        reference=next_reference("VULN", Vulnerability),
        title=result.title or result.check_name,
        description=result.description or "Detected by an automated security assessment.",
        category=result.category,
        cve_id=(result.raw or {}).get("cve"),
        cvss_score=cvss,
        cvss_version="3.1",
        severity=severity,
        affected_asset_id=asset.id,
        affected_component=str(component)[:255],
        detection_source=f"assessment:{job.assessment.name if job.assessment else 'job'}",
        remediation_recommendation=result.description or "",
        status="open",
        first_detected_at=now,
        last_detected_at=now,
        due_date=sla_due_date(severity),
        fingerprint=fingerprint,
        assessment_job_id=job.id,
    )
    db.session.add(vuln)
    db.session.flush()
    db.session.add(VulnerabilityEvidence(
        vulnerability_id=vuln.id, kind="scanner_output",
        content=str(result.evidence)[:4000], created_by=job.requested_by,
    ))
    write_audit(
        "vulnerability.created", "vulnerability", vuln.id, actor=None,
        new_state={"severity": severity, "status": "open", "asset_id": asset.id},
        metadata={"source": "assessment", "job_id": job.id, "score_source": "severity_derived"},
    )
    return vuln, True


def execute_job(job_id: str) -> dict:
    """Run one assessment job. Safe to call from Celery or a worker thread."""
    job = db.session.get(AssessmentJob, job_id)
    if not job:
        return {"ok": False, "error": "job not found"}
    if job.status in ("completed", "cancelled"):
        return {"ok": False, "error": f"job already {job.status}"}
    assessment = job.assessment
    asset = db.session.get(Asset, job.asset_id)
    if not assessment or not asset:
        job.status = "failed"
        job.error = "Assessment or asset no longer exists"
        job.finished_at = utcnow()
        db.session.commit()
        return {"ok": False, "error": job.error}

    job.status = "running"
    job.started_at = utcnow()
    job.error = None
    db.session.commit()

    target = {
        "id": asset.id,
        "name": asset.name,
        "base_url": asset.base_url,
        "repository_url": asset.repository_url,
        "asset_type": asset.asset_type,
        "metadata": asset.extra or {},
    }
    adapters = adapters_for(assessment.categories or [])
    summary = {"checks": 0, "passed": 0, "failed": 0, "error": 0, "skipped": 0, "findings_created": 0, "findings_updated": 0}
    started = time.perf_counter()
    try:
        for adapter in adapters:
            available, message = adapter.available()
            if not available:
                job.results.append(AssessmentResult(
                    check_key=f"{adapter.key}.unavailable", check_name=adapter.name, category=adapter.category,
                    status="skipped", title=f"{adapter.name} unavailable", description=message,
                    evidence={"available": False}, raw={"message": message},
                ))
                summary["skipped"] += 1
                continue
            try:
                results = adapter.run(target)
            except Exception as err:
                logger.exception("Adapter %s crashed", adapter.key)
                job.results.append(AssessmentResult(
                    check_key=f"{adapter.key}.error", check_name=adapter.name, category=adapter.category,
                    status="error", title="Scanner adapter failed", description=f"{err.__class__.__name__}: {err}",
                ))
                summary["error"] += 1
                continue
            for result in results:
                record = AssessmentResult(
                    check_key=result.check_key[:120], check_name=result.check_name[:200],
                    category=result.category, status=result.status, severity=result.severity,
                    title=result.title[:255], description=result.description,
                    evidence=result.evidence, raw=result.raw, duration_ms=result.duration_ms,
                )
                job.results.append(record)
                summary["checks"] += 1
                summary[result.status if result.status in summary else "error"] += 1
                if result.status == "failed":
                    vuln, created = _upsert_finding(job, asset, record)
                    record.vulnerability_id = vuln.id
                    summary["findings_created" if created else "findings_updated"] += 1
        job.status = "completed"
    except Exception as err:
        logger.exception("Assessment job %s failed", job_id)
        job.status = "failed"
        job.error = f"{err.__class__.__name__}: {err}"
    finally:
        job.finished_at = utcnow()
        job.findings_created = summary["findings_created"]
        summary["duration_ms"] = int((time.perf_counter() - started) * 1000)
        job.summary = summary
        assessment.last_run_at = job.finished_at
        asset.last_assessed_at = job.finished_at
        db.session.flush()
        refresh_asset_status(asset)
        write_audit(
            "assessment.job.completed" if job.status == "completed" else "assessment.job.failed",
            "assessment_job", job.id,
            new_state={"status": job.status, "summary": summary},
            metadata={"asset_id": asset.id, "assessment_id": assessment.id},
        )
        if job.status == "completed":
            notify_permission(
                "security_checks.read", "assessment_completed",
                f"Assessment completed: {assessment.name}",
                f"{summary['checks']} checks, {summary['failed']} failed, {summary['findings_created']} new findings on {asset.name}.",
                severity="medium" if summary["failed"] else "informational",
                link=f"/assessments/jobs/{job.id}",
            )
            if summary["findings_created"]:
                critical = Vulnerability.query.filter(
                    Vulnerability.assessment_job_id == job.id, Vulnerability.severity == "critical"
                ).count()
                notify_permission(
                    "vulnerabilities.read", "critical_vulnerability",
                    f"{summary['findings_created']} new findings on {asset.name}",
                    "Review the new findings and assign owners.",
                    severity="critical" if critical else "high",
                    link=f"/vulnerabilities?asset={asset.id}",
                )
        else:
            notify_permission(
                "security_checks.read", "assessment_failed",
                f"Assessment failed: {assessment.name}", job.error or "Unknown error",
                severity="high", link=f"/assessments/jobs/{job.id}",
            )
        db.session.commit()
    return {"ok": job.status == "completed", "status": job.status, "summary": summary}


def security_status_for_ranks(severities: list[str]) -> str:
    if not severities:
        return "healthy"
    top = max(severities, key=severity_rank)
    if top == "critical":
        return "at_risk"
    if top in ("high", "medium"):
        return "attention"
    return "healthy"
