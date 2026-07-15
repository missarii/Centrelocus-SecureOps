"""Domain helpers shared across modules: references, SLA, risk scoring."""
import secrets

from flask import current_app

from app.common.utilities.time import utcnow


def next_reference(prefix: str, model) -> str:
    year = utcnow().year
    for _ in range(5):
        candidate = f"{prefix}-{year}-{secrets.randbelow(9000) + 1000}"
        if not model.query.filter_by(reference=candidate).first():
            return candidate
    return f"{prefix}-{year}-{secrets.token_hex(4).upper()}"


def severity_from_cvss(score: float | None) -> str:
    if score is None:
        return "informational"
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    if score > 0:
        return "low"
    return "informational"


def representative_cvss(severity: str) -> float:
    return {"critical": 9.5, "high": 8.0, "medium": 5.5, "low": 3.0, "informational": 0.0}.get(severity, 0.0)


def sla_due_date(severity: str):
    from datetime import timedelta
    days = current_app.config["SLA_DAYS"].get(severity, 90)
    return utcnow() + timedelta(days=days)


def severity_rank(severity: str) -> int:
    return {"informational": 1, "low": 2, "medium": 3, "high": 4, "critical": 5}.get(severity, 0)
