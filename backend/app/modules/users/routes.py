"""Employee and role management API."""
from flask import Blueprint, g, request

from app.common.exceptions.errors import ConflictError, NotFoundError, ValidationError
from app.common.permissions.decorators import auth_required, require_permissions
from app.common.utilities.audit import write_audit
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.audit.models import AuditLog
from app.modules.users import service
from app.modules.users.models import Permission, Role, User

bp = Blueprint("users", __name__, url_prefix="/users")
roles_bp = Blueprint("roles", __name__, url_prefix="/roles")

USER_SCHEMA = {
    "email": {"type": str, "required": True, "email": True, "max_length": 255},
    "full_name": {"type": str, "required": True, "min_length": 2, "max_length": 160},
    "password": {"type": str, "required": True, "max_length": 256},
    "department": {"type": str, "max_length": 120, "default": ""},
    "job_title": {"type": str, "max_length": 120, "default": ""},
    "role_ids": {"type": list},
    "role_names": {"type": list},
    "is_active": {"type": bool},
}


def _get_user(user_id: str) -> User:
    user = User.query.filter_by(id=user_id, deleted_at=None).first()
    if not user:
        raise NotFoundError("User not found")
    return user


@bp.get("")
@require_permissions("users.read")
def list_users():
    page, per_page = page_params()
    query = User.query.filter(User.deleted_at.is_(None))
    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(User.full_name.ilike(like), User.email.ilike(like)))
    if request.args.get("is_active") in ("true", "false"):
        query = query.filter(User.is_active == (request.args["is_active"] == "true"))
    role_name = request.args.get("role")
    if role_name:
        query = query.join(User.roles).filter(Role.name == role_name)
    items, meta = paginate(query.order_by(User.created_at.desc()), page, per_page)
    return ok([u.to_dict() for u in items], "Users retrieved", meta)


@bp.post("")
@require_permissions("users.create")
def create_user():
    data = validate_payload(request.get_json(silent=True), USER_SCHEMA)
    user = service.create_user(data, g.current_user)
    return ok(user.to_dict(), "Employee account created", status=201)


@bp.get("/<user_id>")
@require_permissions("users.read")
def get_user(user_id):
    return ok(_get_user(user_id).to_dict(), "User retrieved")


@bp.patch("/<user_id>")
@require_permissions("users.update")
def update_user(user_id):
    user = _get_user(user_id)
    data = validate_payload(request.get_json(silent=True), {
        "full_name": {"type": str, "min_length": 2, "max_length": 160},
        "department": {"type": str, "max_length": 120},
        "job_title": {"type": str, "max_length": 120},
        "role_ids": {"type": list},
        "role_names": {"type": list},
        "is_active": {"type": bool},
    }, partial=True)
    return ok(service.update_user(user, data, g.current_user).to_dict(), "User updated")


@bp.delete("/<user_id>")
@require_permissions("users.deactivate")
def deactivate_user(user_id):
    user = _get_user(user_id)
    service.set_user_active(user, False, g.current_user)
    return ok(user.to_dict(), "Account deactivated")


@bp.post("/<user_id>/activate")
@require_permissions("users.deactivate")
def activate_user(user_id):
    user = _get_user(user_id)
    service.set_user_active(user, True, g.current_user)
    return ok(user.to_dict(), "Account activated")


@bp.post("/<user_id>/reset-password")
@require_permissions("users.update")
def reset_user_password(user_id):
    user = _get_user(user_id)
    data = validate_payload(request.get_json(silent=True), {
        "new_password": {"type": str, "required": True, "max_length": 256},
    })
    service.admin_reset_password(user, data["new_password"], g.current_user)
    return ok(None, "Password reset")


@bp.get("/<user_id>/activity")
@require_permissions("audit_logs.read")
def user_activity(user_id):
    user = _get_user(user_id)
    page, per_page = page_params()
    query = AuditLog.query.filter(AuditLog.actor_id == user.id).order_by(AuditLog.timestamp.desc())
    items, meta = paginate(query, page, per_page)
    return ok([e.to_dict() for e in items], "User activity retrieved", meta)


# --- roles and permissions ---------------------------------------------------

@roles_bp.get("")
@require_permissions("roles.read", any_of=True)
def list_roles():
    return ok([{
        "id": r.id, "name": r.name, "description": r.description, "is_system": r.is_system,
        "permissions": r.permission_names(), "user_count": len(r.users),
    } for r in Role.query.order_by(Role.name).all()], "Roles retrieved")


@roles_bp.post("")
@require_permissions("roles.manage")
def create_role():
    data = validate_payload(request.get_json(silent=True), {
        "name": {"type": str, "required": True, "min_length": 2, "max_length": 80},
        "description": {"type": str, "max_length": 255, "default": ""},
        "permissions": {"type": list, "required": True},
    })
    if Role.query.filter(db.func.lower(Role.name) == data["name"].lower()).first():
        raise ConflictError("A role with this name already exists")
    perms = Permission.query.filter(Permission.name.in_(data["permissions"])).all()
    if len(perms) != len(set(data["permissions"])):
        raise ValidationError("One or more permissions do not exist")
    role = Role(name=data["name"], description=data["description"], is_system=False, permissions=perms)
    db.session.add(role)
    write_audit("role.created", "role", role.id, actor=g.current_user,
                new_state={"name": role.name, "permissions": role.permission_names()})
    db.session.commit()
    return ok({"id": role.id, "name": role.name, "description": role.description,
               "permissions": role.permission_names(), "is_system": role.is_system, "user_count": 0},
              "Role created", status=201)


@roles_bp.patch("/<role_id>")
@require_permissions("roles.manage")
def update_role(role_id):
    role = db.session.get(Role, role_id)
    if not role:
        raise NotFoundError("Role not found")
    data = validate_payload(request.get_json(silent=True), {
        "description": {"type": str, "max_length": 255},
        "permissions": {"type": list},
    }, partial=True)
    previous = {"permissions": role.permission_names(), "description": role.description}
    if role.is_system and "permissions" in data:
        raise ValidationError("System role permissions cannot be changed")
    if "permissions" in data:
        perms = Permission.query.filter(Permission.name.in_(data["permissions"])).all()
        if len(perms) != len(set(data["permissions"])):
            raise ValidationError("One or more permissions do not exist")
        role.permissions = perms
    if "description" in data:
        role.description = data["description"]
    write_audit("role.updated", "role", role.id, actor=g.current_user, previous_state=previous,
                new_state={"permissions": role.permission_names(), "description": role.description})
    db.session.commit()
    return ok({"id": role.id, "name": role.name, "description": role.description,
               "permissions": role.permission_names(), "is_system": role.is_system,
               "user_count": len(role.users)}, "Role updated")


@roles_bp.get("/permissions")
@require_permissions("roles.read", any_of=True)
def list_permissions():
    return ok([{"id": p.id, "name": p.name, "description": p.description}
               for p in Permission.query.order_by(Permission.name).all()], "Permissions retrieved")
