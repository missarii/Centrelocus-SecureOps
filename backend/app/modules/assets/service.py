"""Asset inventory business logic."""
from sqlalchemy import func

import secrets

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.assessments.models import AssessmentJob
from app.modules.assets.models import Asset, AssetRelationship
from app.modules.vulnerabilities.models import Vulnerability, OPEN_STATUSES


def get_asset(asset_id: str) -> Asset:
    asset = Asset.query.filter_by(id=asset_id, is_active=True).first()
    if not asset:
        raise NotFoundError("Asset not found")
    return asset


def vulnerability_counts(asset_ids: list[str]) -> dict[str, dict]:
    """One grouped query instead of N+1 per asset."""
    if not asset_ids:
        return {}
    rows = (
        db.session.query(
            Vulnerability.affected_asset_id,
            func.count(Vulnerability.id),
            func.sum(db.case((Vulnerability.severity == "critical", 1), else_=0)),
            func.sum(db.case((Vulnerability.severity == "high", 1), else_=0)),
        )
        .filter(Vulnerability.affected_asset_id.in_(asset_ids))
        .filter(Vulnerability.status.in_(OPEN_STATUSES))
        .group_by(Vulnerability.affected_asset_id)
        .all()
    )
    return {
        asset_id: {"open": int(total or 0), "critical": int(critical or 0), "high": int(high or 0)}
        for asset_id, total, critical, high in rows
    }


def _next_asset_code() -> str:
    year = utcnow().year
    for _ in range(6):
        candidate = f"AST-{year}-{secrets.randbelow(9000) + 1000}"
        if not Asset.query.filter_by(asset_code=candidate).first():
            return candidate
    return f"AST-{year}-{secrets.token_hex(3).upper()}"


def create_asset(data: dict, actor) -> Asset:
    code = data.get("asset_code") or _next_asset_code()
    if Asset.query.filter_by(asset_code=code).first():
        raise ValidationError("Asset code is already in use", {"asset_code": ["Already exists."]})
    asset = Asset(asset_code=code, created_by=actor.id if actor else None, **{
        k: v for k, v in data.items() if k in {
            "name", "asset_type", "description", "application", "environment", "owner_id",
            "technology_stack", "repository_url", "base_url", "cloud_provider", "criticality",
            "business_impact", "scan_authorized", "metadata",
        }
    })
    asset.extra = data.get("metadata")
    db.session.add(asset)
    db.session.flush()
    write_audit("asset.created", "asset", asset.id, actor=actor,
                new_state={"name": asset.name, "asset_type": asset.asset_type, "environment": asset.environment,
                           "scan_authorized": asset.scan_authorized})
    db.session.commit()
    return asset


def update_asset(asset: Asset, data: dict, actor) -> Asset:
    previous = {k: getattr(asset, k) for k in (
        "name", "asset_type", "environment", "criticality", "owner_id", "security_status", "scan_authorized"
    )}
    for field in ("name", "asset_type", "description", "application", "environment", "owner_id",
                  "technology_stack", "repository_url", "base_url", "cloud_provider", "criticality",
                  "business_impact", "scan_authorized"):
        if field in data and data[field] is not None:
            setattr(asset, field, data[field])
    if "metadata" in data:
        asset.extra = data["metadata"]
    write_audit("asset.updated", "asset", asset.id, actor=actor,
                previous_state={k: str(v) for k, v in previous.items()},
                new_state={k: getattr(asset, k) for k in previous})
    db.session.commit()
    return asset


def retire_asset(asset: Asset, actor):
    previous = {"is_active": asset.is_active}
    asset.is_active = False
    asset.scan_authorized = False
    write_audit("asset.retired", "asset", asset.id, actor=actor, previous_state=previous,
                new_state={"is_active": False})
    db.session.commit()


def add_relationship(asset: Asset, target_id: str, relation_type: str, description: str, actor):
    target = Asset.query.filter_by(id=target_id, is_active=True).first()
    if not target:
        raise NotFoundError("Related asset not found")
    if target.id == asset.id:
        raise ValidationError("An asset cannot relate to itself")
    existing = AssetRelationship.query.filter_by(
        source_asset_id=asset.id, target_asset_id=target.id, relationship_type=relation_type
    ).first()
    if existing:
        raise ValidationError("This relationship already exists")
    rel = AssetRelationship(
        source_asset_id=asset.id, target_asset_id=target.id,
        relationship_type=relation_type, description=description,
    )
    db.session.add(rel)
    write_audit("asset.relationship_created", "asset", asset.id, actor=actor,
                new_state={"target_asset_id": target.id, "relationship_type": relation_type})
    db.session.commit()
    return rel


def security_history(asset: Asset) -> dict:
    from app.common.utilities.time import to_iso
    jobs = AssessmentJob.query.filter_by(asset_id=asset.id).order_by(AssessmentJob.created_at.desc()).limit(20).all()
    vulns = Vulnerability.query.filter_by(affected_asset_id=asset.id).order_by(
        Vulnerability.first_detected_at.desc()).limit(50).all()
    return {
        "assessments": [{"id": j.id, "status": j.status, "trigger": j.trigger,
                         "created_at": to_iso(j.created_at), "summary": j.summary,
                         "assessment_name": j.assessment.name if j.assessment else None} for j in jobs],
        "vulnerabilities": [v.to_dict() for v in vulns],
    }
