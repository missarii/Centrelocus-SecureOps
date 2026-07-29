"""Authentication API endpoints."""
from flask import Blueprint, current_app, g, request

from app.common.exceptions.errors import NotFoundError, ValidationError
from app.common.permissions.decorators import auth_required
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.authentication import service
from app.modules.authentication.models import RefreshToken
from app.modules.users.models import User

bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL = {"type": str, "required": True, "max_length": 255}
PASSWORD = {"type": str, "required": True, "min_length": 1, "max_length": 256}


def _public_user(user: User) -> dict:
    return user.to_dict()


@bp.post("/login")
def login():
    data = validate_payload(request.get_json(silent=True), {
        "email": EMAIL, "password": PASSWORD,
        "totp_code": {"type": str, "max_length": 10},
    })
    result = service.authenticate(data["email"], data["password"], data.get("totp_code"))
    return ok(result, "Signed in successfully")


@bp.post("/refresh")
def refresh():
    data = validate_payload(request.get_json(silent=True), {"refresh_token": {"type": str, "required": True}})
    return ok(service.rotate_refresh_token(data["refresh_token"]), "Session refreshed")


@bp.post("/logout")
def logout():
    payload = request.get_json(silent=True) or {}
    service.revoke_refresh_token(payload.get("refresh_token"))
    return ok(None, "Signed out")


@bp.post("/forgot-password")
def forgot_password():
    data = validate_payload(request.get_json(silent=True), {"email": EMAIL})
    token = service.request_password_reset(data["email"])
    body = None
    if current_app.debug and token:
        # Development convenience only. Production returns no token.
        body = {"reset_token": token}
    return ok(body, "If the account exists, a reset message has been sent")


@bp.post("/reset-password")
def reset_password():
    data = validate_payload(request.get_json(silent=True), {
        "token": {"type": str, "required": True, "max_length": 200},
        "new_password": {"type": str, "required": True, "max_length": 256},
    })
    service.reset_password(data["token"], data["new_password"])
    return ok(None, "Password has been reset")


@bp.get("/me")
@auth_required
def me():
    return ok(_public_user(g.current_user), "Current user retrieved")


@bp.patch("/me")
@auth_required
def update_me():
    data = validate_payload(request.get_json(silent=True), {
        "full_name": {"type": str, "min_length": 2, "max_length": 160},
        "job_title": {"type": str, "max_length": 120},
        "department": {"type": str, "max_length": 120},
    }, partial=True)
    for field, value in data.items():
        setattr(g.current_user, field, value)
    db.session.commit()
    return ok(_public_user(g.current_user), "Profile updated")


@bp.post("/change-password")
@auth_required
def change_password():
    data = validate_payload(request.get_json(silent=True), {
        "current_password": PASSWORD,
        "new_password": {"type": str, "required": True, "max_length": 256},
    })
    service.change_password(g.current_user, data["current_password"], data["new_password"])
    return ok(None, "Password changed. Other sessions were signed out")


@bp.get("/sessions")
@auth_required
def sessions():
    return ok(service.active_sessions(g.current_user), "Active sessions retrieved")


@bp.delete("/sessions/<session_id>")
@auth_required
def revoke_session(session_id):
    record = RefreshToken.query.filter_by(id=session_id, user_id=g.current_user.id).first()
    if not record:
        raise NotFoundError("Session not found")
    record.revoked_at = db.func.now()
    from app.common.utilities.audit import write_audit
    from app.common.utilities.time import utcnow
    record.revoked_at = utcnow()
    write_audit("auth.session_revoked", "refresh_token", record.id, actor=g.current_user)
    db.session.commit()
    return ok(None, "Session revoked")


@bp.post("/mfa/setup")
@auth_required
def mfa_setup():
    return ok(service.start_mfa_setup(g.current_user), "MFA setup started")


@bp.post("/mfa/verify")
@auth_required
def mfa_verify():
    data = validate_payload(request.get_json(silent=True), {"code": {"type": str, "required": True, "max_length": 10}})
    service.confirm_mfa_setup(g.current_user, data["code"])
    return ok({"mfa_enabled": True}, "MFA enabled")


@bp.post("/mfa/disable")
@auth_required
def mfa_disable():
    data = validate_payload(request.get_json(silent=True), {
        "password": PASSWORD, "code": {"type": str, "required": True, "max_length": 10},
    })
    service.disable_mfa(g.current_user, data["password"], data["code"])
    return ok({"mfa_enabled": False}, "MFA disabled")
