"""Employee account management."""
from app.common.exceptions.errors import ConflictError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.security import hash_password, password_policy_errors
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.authentication.models import RefreshToken
from app.modules.notifications.models import NotificationPreference
from app.modules.users.models import Role, User

ASSIGNABLE_ROLES = {
    "Super Admin", "Security Admin", "Security Analyst", "Security Engineer",
    "Developer", "Auditor", "Management",
}


def resolve_roles(role_ids: list[str] | None, role_names: list[str] | None) -> list[Role]:
    roles: list[Role] = []
    if role_ids:
        roles = Role.query.filter(Role.id.in_(role_ids)).all()
        if len(roles) != len(set(role_ids)):
            raise ValidationError("One or more roles do not exist")
    elif role_names:
        roles = Role.query.filter(Role.name.in_(role_names)).all()
        if len(roles) != len(set(role_names)):
            raise ValidationError("One or more roles do not exist")
    if not roles:
        raise ValidationError("At least one role is required", {"role_ids": ["Select a role."]})
    return roles


def create_user(data: dict, actor: User) -> User:
    email = data["email"].lower()
    if User.query.filter(db.func.lower(User.email) == email, User.deleted_at.is_(None)).first():
        raise ConflictError("An account with this email already exists")
    errors = password_policy_errors(data["password"])
    if errors:
        raise ValidationError("Password does not meet the policy", {"password": errors})
    roles = resolve_roles(data.get("role_ids"), data.get("role_names"))
    if not actor.has_permission("roles.manage") and any(r.name in ("Super Admin", "Security Admin") for r in roles):
        raise ValidationError("You cannot grant an administrative role", {"role_ids": ["Not permitted."]})

    user = User(
        email=email,
        full_name=data["full_name"],
        password_hash=hash_password(data["password"]),
        department=data.get("department", ""),
        job_title=data.get("job_title", ""),
        is_active=data.get("is_active", True),
        roles=roles,
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(NotificationPreference(user_id=user.id))
    write_audit(
        "user.created", "user", user.id, actor=actor,
        new_state={"email": user.email, "roles": user.role_names()},
    )
    db.session.commit()
    return user


def update_user(user: User, data: dict, actor: User) -> User:
    previous = {"full_name": user.full_name, "department": user.department,
                "job_title": user.job_title, "roles": user.role_names(), "is_active": user.is_active}
    for field in ("full_name", "department", "job_title"):
        if field in data and data[field] is not None:
            setattr(user, field, data[field])
    if "role_ids" in data or "role_names" in data:
        roles = resolve_roles(data.get("role_ids"), data.get("role_names"))
        if not actor.has_permission("roles.manage") and any(r.name in ("Super Admin", "Security Admin") for r in roles):
            raise ValidationError("You cannot grant an administrative role", {"role_ids": ["Not permitted."]})
        user.roles = roles
    if data.get("is_active") is not None and data["is_active"] != user.is_active:
        set_user_active(user, data["is_active"], actor)
    write_audit(
        "user.updated", "user", user.id, actor=actor, previous_state=previous,
        new_state={"full_name": user.full_name, "department": user.department,
                   "job_title": user.job_title, "roles": user.role_names(), "is_active": user.is_active},
    )
    db.session.commit()
    return user


def set_user_active(user: User, active: bool, actor: User):
    if user.id == actor.id and not active:
        raise ValidationError("You cannot deactivate your own account")
    if not active:
        super_admins = [u for u in User.query.filter_by(is_active=True).all() if "Super Admin" in u.role_names()]
        if "Super Admin" in user.role_names() and len(super_admins) <= 1:
            raise ValidationError("The last active Super Admin cannot be deactivated")
    user.is_active = active
    user.deactivated_at = None if active else utcnow()
    if not active:
        for record in RefreshToken.query.filter_by(user_id=user.id).all():
            if record.revoked_at is None:
                record.revoked_at = utcnow()
    write_audit(
        "user.activated" if active else "user.deactivated", "user", user.id, actor=actor,
        new_state={"is_active": active},
    )
    db.session.commit()


def admin_reset_password(user: User, new_password: str, actor: User):
    errors = password_policy_errors(new_password)
    if errors:
        raise ValidationError("Password does not meet the policy", {"new_password": errors})
    user.password_hash = hash_password(new_password)
    user.password_changed_at = utcnow()
    user.failed_login_attempts = 0
    user.locked_until = None
    for record in RefreshToken.query.filter_by(user_id=user.id).all():
        if record.revoked_at is None:
            record.revoked_at = utcnow()
    write_audit("user.password_reset_by_admin", "user", user.id, actor=actor)
    db.session.commit()
