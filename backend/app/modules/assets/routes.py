"""Asset inventory API."""
from flask import Blueprint, g, request

from app.common.exceptions.errors import NotFoundError
from app.common.permissions.decorators import require_permissions
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.assets import service
from app.modules.assets.models import (
    ASSET_TYPES, CRITICALITIES, ENVIRONMENTS, SECURITY_STATUSES, Asset, AssetRelationship,
)
from app.modules.users.models import User

bp = Blueprint("assets", __name__, url_prefix="/assets")

ASSET_CREATE = {
    "asset_code": {"type": str, "max_length": 40},
    "name": {"type": str, "required": True, "min_length": 2, "max_length": 160},
    "asset_type": {"type": str, "required": True, "enum": ASSET_TYPES},
    "description": {"type": str, "max_length": 5000, "default": ""},
    "application": {"type": str, "max_length": 120, "default": ""},
    "environment": {"type": str, "enum": ENVIRONMENTS, "default": "production"},
    "owner_id": {"type": str, "max_length": 36, "nullable": True},
    "technology_stack": {"type": str, "max_length": 255, "default": ""},
    "repository_url": {"type": str, "max_length": 500, "default": ""},
    "base_url": {"type": str, "max_length": 500, "default": ""},
    "cloud_provider": {"type": str, "max_length": 80, "default": ""},
    "criticality": {"type": str, "enum": CRITICALITIES, "default": "medium"},
    "business_impact": {"type": str, "max_length": 2000, "default": ""},
    "scan_authorized": {"type": bool, "default": False},
    "metadata": {"type": dict},
}


def _with_counts(assets):
    counts = service.vulnerability_counts([a.id for a in assets])
    out = []
    for asset in assets:
        data = asset.to_dict()
        data["open_vulnerabilities"] = counts.get(asset.id, {"open": 0, "critical": 0, "high": 0})
        out.append(data)
    return out


@bp.get("")
@require_permissions("assets.read")
def list_assets():
    page, per_page = page_params()
    query = Asset.query.filter(Asset.is_active.is_(True))
    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(Asset.name.ilike(like), Asset.asset_code.ilike(like), Asset.application.ilike(like)))
    for field, column in (("asset_type", Asset.asset_type), ("environment", Asset.environment),
                          ("criticality", Asset.criticality), ("security_status", Asset.security_status),
                          ("application", Asset.application), ("owner_id", Asset.owner_id)):
        value = request.args.get(field)
        if value:
            query = query.filter(column == value)
    if request.args.get("scan_authorized") in ("true", "false"):
        query = query.filter(Asset.scan_authorized == (request.args["scan_authorized"] == "true"))
    items, meta = paginate(query.order_by(Asset.name.asc()), page, per_page)
    return ok(_with_counts(items), "Assets retrieved", meta)


@bp.post("")
@require_permissions("assets.create")
def create_asset():
    data = validate_payload(request.get_json(silent=True), ASSET_CREATE)
    asset = service.create_asset(data, g.current_user)
    return ok(asset.to_dict(), "Asset registered", status=201)


@bp.get("/filter-options")
@require_permissions("assets.read", any_of=True)
def filter_options():
    applications = [row[0] for row in db.session.query(Asset.application).filter(Asset.application != "").distinct().all()]
    owners = [{"id": u.id, "name": u.full_name} for u in User.query.filter_by(is_active=True).order_by(User.full_name).all()]
    return ok({
        "asset_types": ASSET_TYPES, "environments": ENVIRONMENTS, "criticalities": CRITICALITIES,
        "security_statuses": SECURITY_STATUSES, "applications": sorted(applications), "owners": owners,
    }, "Asset filter options retrieved")


@bp.get("/<asset_id>")
@require_permissions("assets.read")
def get_asset(asset_id):
    asset = service.get_asset(asset_id)
    data = _with_counts([asset])[0]
    data["relationships"] = []
    relations = AssetRelationship.query.filter(
        db.or_(AssetRelationship.source_asset_id == asset.id, AssetRelationship.target_asset_id == asset.id)
    ).all()
    related_ids = [r.target_asset_id if r.source_asset_id == asset.id else r.source_asset_id for r in relations]
    related = {a.id: a for a in Asset.query.filter(Asset.id.in_(related_ids)).all()} if related_ids else {}
    for rel in relations:
        outgoing = rel.source_asset_id == asset.id
        other = related.get(rel.target_asset_id if outgoing else rel.source_asset_id)
        data["relationships"].append({
            "id": rel.id,
            "relationship_type": rel.relationship_type,
            "direction": "outgoing" if outgoing else "incoming",
            "related_asset_id": other.id if other else None,
            "related_asset_name": other.name if other else "Retired asset",
            "related_asset_type": other.asset_type if other else None,
            "description": rel.description,
        })
    return ok(data, "Asset retrieved")


@bp.patch("/<asset_id>")
@require_permissions("assets.update")
def update_asset(asset_id):
    asset = service.get_asset(asset_id)
    data = validate_payload(request.get_json(silent=True), ASSET_CREATE, partial=True)
    return ok(service.update_asset(asset, data, g.current_user).to_dict(), "Asset updated")


@bp.delete("/<asset_id>")
@require_permissions("assets.delete")
def retire_asset(asset_id):
    asset = service.get_asset(asset_id)
    service.retire_asset(asset, g.current_user)
    return ok(None, "Asset retired")


@bp.post("/<asset_id>/relationships")
@require_permissions("assets.update")
def add_relationship(asset_id):
    asset = service.get_asset(asset_id)
    data = validate_payload(request.get_json(silent=True), {
        "target_asset_id": {"type": str, "required": True, "max_length": 36},
        "relationship_type": {"type": str, "required": True, "max_length": 60},
        "description": {"type": str, "max_length": 255, "default": ""},
    })
    rel = service.add_relationship(asset, data["target_asset_id"], data["relationship_type"],
                                   data["description"], g.current_user)
    return ok({"id": rel.id}, "Relationship added", status=201)


@bp.delete("/relationships/<relationship_id>")
@require_permissions("assets.update")
def delete_relationship(relationship_id):
    rel = db.session.get(AssetRelationship, relationship_id)
    if not rel:
        raise NotFoundError("Relationship not found")
    db.session.delete(rel)
    from app.common.utilities.audit import write_audit
    write_audit("asset.relationship_deleted", "asset", rel.source_asset_id, actor=g.current_user,
                new_state={"relationship_id": relationship_id})
    db.session.commit()
    return ok(None, "Relationship removed")


@bp.get("/<asset_id>/security-history")
@require_permissions("assets.read")
def asset_security_history(asset_id):
    asset = service.get_asset(asset_id)
    return ok(service.security_history(asset), "Security history retrieved")
