"""Authentication session models: refresh tokens and password resets."""
from app.common.models import BaseModel
from app.extensions import db


class RefreshToken(BaseModel):
    __tablename__ = "refresh_tokens"

    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)
    replaced_by_id = db.Column(db.String(36), nullable=True)
    user_agent = db.Column(db.String(255), nullable=False, default="")
    ip_address = db.Column(db.String(64), nullable=False, default="")

    user = db.relationship("User", lazy="joined")

    @property
    def is_valid(self) -> bool:
        from app.common.utilities.time import as_utc, utcnow
        expires = as_utc(self.expires_at)
        return self.revoked_at is None and expires is not None and expires > utcnow()


class PasswordResetToken(BaseModel):
    __tablename__ = "password_reset_tokens"

    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(128), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    used_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", lazy="joined")
