"""Append-only audit log with hash chaining.

The table is ordinary storage: integrity comes from the hash chain plus
periodic signed checkpoints, not from calling a database table immutable.
"""
import hashlib
import json

from app.common.models import BaseModel
from app.extensions import db


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


class AuditLog(BaseModel):
    __tablename__ = "audit_logs"

    actor_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_email = db.Column(db.String(255), nullable=False, default="system")
    action = db.Column(db.String(120), nullable=False, index=True)
    resource_type = db.Column(db.String(80), nullable=False, index=True)
    resource_id = db.Column(db.String(64), nullable=True, index=True)
    timestamp = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    source_ip = db.Column(db.String(64), nullable=False, default="")
    request_id = db.Column(db.String(64), nullable=False, default="")
    previous_state = db.Column(db.JSON, nullable=True)
    new_state = db.Column(db.JSON, nullable=True)
    outcome = db.Column(db.String(20), nullable=False, default="success")
    extra = db.Column("metadata", db.JSON, nullable=True)
    prev_hash = db.Column(db.String(64), nullable=False, default="")
    entry_hash = db.Column(db.String(64), nullable=False, default="", index=True)

    def compute_hash(self) -> str:
        return hashlib.sha256((_canonical(self.hash_payload()) + self.prev_hash).encode("utf-8")).hexdigest()

    def hash_payload(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "actor_id": self.actor_id,
            "actor_email": self.actor_email,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "timestamp": to_iso(self.timestamp),
            "source_ip": self.source_ip,
            "request_id": self.request_id,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "outcome": self.outcome,
            "metadata": self.extra,
        }

    def to_dict(self) -> dict:
        from app.common.utilities.time import to_iso
        return {
            "id": self.id,
            "actor_id": self.actor_id,
            "actor_email": self.actor_email,
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "timestamp": to_iso(self.timestamp),
            "source_ip": self.source_ip,
            "request_id": self.request_id,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "outcome": self.outcome,
            "metadata": self.extra,
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }
