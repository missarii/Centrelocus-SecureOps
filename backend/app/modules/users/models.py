"""Identity models: users, roles, permissions."""
from flask import current_app
from sqlalchemy import UniqueConstraint

from app.common.models import BaseModel
from app.extensions import db

user_roles = db.Table(
    "user_roles",
    db.Column("user_id", db.String(36), db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    db.Column("role_id", db.String(36), db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)

role_permissions = db.Table(
    "role_permissions",
    db.Column("role_id", db.String(36), db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    db.Column("permission_id", db.String(36), db.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Permission(BaseModel):
    __tablename__ = "permissions"

    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False, default="")


class Role(BaseModel):
    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("name", name="uq_roles_name"),)

    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    is_system = db.Column(db.Boolean, nullable=False, default=False)

    permissions = db.relationship("Permission", secondary=role_permissions, lazy="selectin")
    users = db.relationship("User", secondary=user_roles, back_populates="roles", lazy="selectin")

    def permission_names(self) -> list[str]:
        return sorted(p.name for p in self.permissions)


class User(BaseModel):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    email = db.Column(db.String(255), nullable=False, index=True)
    full_name = db.Column(db.String(160), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    department = db.Column(db.String(120), nullable=False, default="")
    job_title = db.Column(db.String(120), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    mfa_enabled = db.Column(db.Boolean, nullable=False, default=False)
    mfa_secret = db.Column(db.String(64), nullable=True)
    failed_login_attempts = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime(timezone=True), nullable=True)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    password_changed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deactivated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    deleted_at = db.Column(db.DateTime(timezone=True), nullable=True)

    roles = db.relationship("Role", secondary=user_roles, back_populates="users", lazy="selectin")

    # --- authorization helpers -------------------------------------------------
    def permission_names(self) -> set[str]:
        perms: set[str] = set()
        for role in self.roles:
            for perm in role.permissions:
                perms.add(perm.name)
        return perms

    def role_names(self) -> list[str]:
        return sorted(r.name for r in self.roles)

    def has_permission(self, permission: str) -> bool:
        return permission in self.permission_names()

    def has_any(self, *permissions: str) -> bool:
        granted = self.permission_names()
        return any(p in granted for p in permissions)

    @property
    def is_locked(self) -> bool:
        from app.common.utilities.time import as_utc, utcnow
        locked = as_utc(self.locked_until)
        return bool(locked and locked > utcnow())

    @property
    def is_usable(self) -> bool:
        return self.is_active and self.deleted_at is None

    def to_dict(self, include_roles=True) -> dict:
        from app.common.utilities.time import to_iso
        data = {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "department": self.department,
            "job_title": self.job_title,
            "is_active": self.is_active,
            "mfa_enabled": self.mfa_enabled,
            "locked_until": to_iso(self.locked_until),
            "last_login_at": to_iso(self.last_login_at),
            "created_at": to_iso(self.created_at),
            "updated_at": to_iso(self.updated_at),
        }
        if include_roles:
            data["roles"] = [{"id": r.id, "name": r.name} for r in self.roles]
            data["role_names"] = self.role_names()
            data["permissions"] = sorted(self.permission_names())
        return data
