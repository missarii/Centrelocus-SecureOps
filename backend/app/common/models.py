"""Shared declarative base with UUID primary keys and UTC timestamps."""
import uuid

from app.extensions import db
from app.common.utilities.time import utcnow


def uuid_str() -> str:
    return str(uuid.uuid4())


class BaseModel(db.Model):
    __abstract__ = True

    id = db.Column(db.String(36), primary_key=True, default=uuid_str)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    def touch(self):
        self.updated_at = utcnow()
