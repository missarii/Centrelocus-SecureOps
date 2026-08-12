"""Asset and application inventory models."""
from app.common.models import BaseModel
from app.extensions import db

ASSET_TYPES = [
    "web_application", "mobile_application", "rest_api", "backend_service",
    "database", "cloud_resource", "server", "container", "domain",
    "source_repository", "third_party_integration",
]
ENVIRONMENTS = ["development", "staging", "production"]
CRITICALITIES = ["low", "medium", "high", "critical"]
SECURITY_STATUSES = ["healthy", "attention", "at_risk", "unknown"]


class Asset(BaseModel):
    __tablename__ = "assets"

    asset_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    asset_type = db.Column(db.String(40), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    application = db.Column(db.String(120), nullable=False, default="", index=True)
    environment = db.Column(db.String(20), nullable=False, default="production", index=True)
    owner_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    technology_stack = db.Column(db.String(255), nullable=False, default="")
    repository_url = db.Column(db.String(500), nullable=False, default="")
    base_url = db.Column(db.String(500), nullable=False, default="")
    cloud_provider = db.Column(db.String(80), nullable=False, default="")
    criticality = db.Column(db.String(20), nullable=False, default="medium", index=True)
    business_impact = db.Column(db.Text, nullable=False, default="")
    last_assessed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    security_status = db.Column(db.String(20), nullable=False, default="unknown", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    scan_authorized = db.Column(db.Boolean, nullable=False, default=False)
    extra = db.Column(db.JSON, nullable=True)
    created_by = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    owner = db.relationship("User", foreign_keys=[owner_id], lazy="joined")

    def to_dict(self, include_relations=False) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "asset_code": self.asset_code,
            "name": self.name,
            "asset_type": self.asset_type,
            "description": self.description,
            "application": self.application,
            "environment": self.environment,
            "owner_id": self.owner_id,
            "owner_name": self.owner.full_name if self.owner else None,
            "technology_stack": self.technology_stack,
            "repository_url": self.repository_url,
            "base_url": self.base_url,
            "cloud_provider": self.cloud_provider,
            "criticality": self.criticality,
            "business_impact": self.business_impact,
            "last_assessed_at": to_iso(self.last_assessed_at),
            "security_status": self.security_status,
            "is_active": self.is_active,
            "scan_authorized": self.scan_authorized,
            "metadata": self.extra,
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_relations:
            data["relationships"] = [
                {
                    "id": r.id,
                    "relationship_type": r.relationship_type,
                    "direction": "outgoing" if r.source_asset_id == self.id else "incoming",
                    "related_asset_id": r.target_asset_id if r.source_asset_id == self.id else r.source_asset_id,
                }
                for r in AssetRelationship.query.filter(
                    db.or_(AssetRelationship.source_asset_id == self.id, AssetRelationship.target_asset_id == self.id)
                ).all()
            ]
        return data


class AssetRelationship(BaseModel):
    __tablename__ = "asset_relationships"

    source_asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True)
    target_asset_id = db.Column(db.String(36), db.ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type = db.Column(db.String(60), nullable=False, default="depends_on")
    description = db.Column(db.String(255), nullable=False, default="")

    __table_args__ = (
        db.UniqueConstraint("source_asset_id", "target_asset_id", "relationship_type", name="uq_asset_relationship"),
    )
