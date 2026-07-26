"""Authentication business logic: sessions, lockout, MFA, password resets."""
import logging
import pyotp
from datetime import timedelta

from flask import current_app, request

from app.common.exceptions.errors import AuthenticationError, ValidationError
from app.common.utilities.audit import write_audit
from app.common.utilities.security import (
    create_access_token, hash_password, hash_token, new_opaque_token, password_policy_errors,
    refresh_expiry, reset_expiry, verify_password,
)
from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.authentication.models import PasswordResetToken, RefreshToken
from app.modules.users.models import User

logger = logging.getLogger("secureops.auth")


def _issue_tokens(user: User, mfa_verified: bool) -> dict:
    access = create_access_token(user, {"mfa": mfa_verified, "roles": user.role_names()})
    raw_refresh = new_opaque_token()
    db.session.add(RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        expires_at=refresh_expiry(),
        user_agent=request.headers.get("User-Agent", "")[:255],
        ip_address=getattr(request, "remote_addr", "") or "",
    ))
    db.session.flush()
    return {
        "access_token": access,
        "refresh_token": raw_refresh,
        "token_type": "Bearer",
        "expires_in": int(current_app.config["ACCESS_TOKEN_TTL"].total_seconds()),
    }


def register_failed_login(user: User, reason: str):
    limit = current_app.config["LOGIN_MAX_FAILURES"]
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
    if user.failed_login_attempts >= limit:
        user.locked_until = utcnow() + timedelta(minutes=current_app.config["LOGIN_LOCKOUT_MINUTES"])
        write_audit(
            "auth.account_locked", "user", user.id, actor=None, outcome="failure",
            new_state={"locked_until": str(user.locked_until)},
            metadata={"reason": "too_many_failed_logins"},
        )
    write_audit(
        "auth.login_failed", "user", user.id, actor=None, outcome="failure",
        metadata={"reason": reason, "attempts": user.failed_login_attempts},
    )
    db.session.commit()


def authenticate(email: str, password: str, totp_code: str | None = None) -> dict:
    user = User.query.filter(db.func.lower(User.email) == email.lower().strip()).first()
    generic = "Email or password is incorrect"
    if not user:
        write_audit("auth.login_failed", "user", None, actor=None, outcome="failure",
                    metadata={"reason": "unknown_email"}, commit=True)
        raise AuthenticationError(generic)
    if user.deleted_at is not None or not user.is_active:
        write_audit("auth.login_failed", "user", user.id, actor=None, outcome="failure",
                    metadata={"reason": "inactive_account"}, commit=True)
        raise AuthenticationError("This account is not active")
    if user.is_locked:
        raise AuthenticationError("Account is temporarily locked. Try again later", status=423, code="account_locked")

    if not verify_password(password, user.password_hash):
        register_failed_login(user, "bad_password")
        raise AuthenticationError(generic)

    if user.mfa_enabled:
        if not totp_code:
            raise AuthenticationError("Multi-factor code required", status=401, code="mfa_required")
        totp = pyotp.TOTP(user.mfa_secret)
        if not totp.verify(totp_code, valid_window=1):
            register_failed_login(user, "bad_mfa_code")
            raise AuthenticationError("Invalid multi-factor code", status=401, code="mfa_required")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    tokens = _issue_tokens(user, mfa_verified=user.mfa_enabled)
    write_audit("auth.login", "user", user.id, actor=user, new_state={"email": user.email}, commit=False)
    db.session.commit()
    return {"tokens": tokens, "user": user.to_dict()}


def rotate_refresh_token(raw_token: str) -> dict:
    record = RefreshToken.query.filter_by(token_hash=hash_token(raw_token or "")).first()
    if not record or not record.is_valid:
        raise AuthenticationError("Refresh token is invalid or expired")
    user = record.user
    if not user or not user.is_usable:
        raise AuthenticationError("Account is not active")
    record.revoked_at = utcnow()
    tokens = _issue_tokens(user, mfa_verified=user.mfa_enabled)
    new_record = RefreshToken.query.filter_by(token_hash=hash_token(tokens["refresh_token"])).first()
    record.replaced_by_id = new_record.id if new_record else None
    write_audit("auth.token_refreshed", "refresh_token", new_record.id if new_record else record.id, actor=user)
    db.session.commit()
    return {"tokens": tokens, "user": user.to_dict()}


def revoke_refresh_token(raw_token: str | None, user: User | None = None):
    if not raw_token:
        return False
    record = RefreshToken.query.filter_by(token_hash=hash_token(raw_token)).first()
    if record and (user is None or record.user_id == user.id) and record.revoked_at is None:
        record.revoked_at = utcnow()
        write_audit("auth.logout", "user", record.user_id, actor=user)
        db.session.commit()
        return True
    return False


def revoke_all_sessions(user_id: str, except_token: str | None = None):
    q = RefreshToken.query.filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
    for record in q.all():
        if except_token and record.token_hash == hash_token(except_token):
            continue
        record.revoked_at = utcnow()


def change_password(user: User, current_password: str, new_password: str):
    if not verify_password(current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect")
    errors = password_policy_errors(new_password)
    if errors:
        raise ValidationError("Password does not meet the policy", {"new_password": errors})
    user.password_hash = hash_password(new_password)
    user.password_changed_at = utcnow()
    revoke_all_sessions(user.id)
    write_audit("auth.password_changed", "user", user.id, actor=user)
    db.session.commit()


def request_password_reset(email: str) -> str | None:
    user = User.query.filter(db.func.lower(User.email) == email.lower().strip()).first()
    if not user or not user.is_usable:
        return None
    raw = new_opaque_token()
    db.session.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(raw), expires_at=reset_expiry()))
    write_audit("auth.password_reset_requested", "user", user.id, actor=None)
    db.session.commit()
    _send_reset_email(user, raw)
    return raw


def _send_reset_email(user: User, raw_token: str):
    host = current_app.config.get("SMTP_HOST")
    if not host:
        logger.warning("Password reset email not sent: SMTP_HOST is not configured")
        return
    from app.common.utilities.notifications import _dispatch_email
    _dispatch_email(
        user.email, "Centrelocus SecureOps password reset",
        f"Use this token to reset your password: {raw_token}\nThe token expires shortly and works once.",
    )


def reset_password(raw_token: str, new_password: str):
    record = PasswordResetToken.query.filter_by(token_hash=hash_token(raw_token or "")).first()
    from app.common.utilities.time import is_past
    if not record or record.used_at is not None or is_past(record.expires_at):
        raise ValidationError("Reset token is invalid or expired")
    errors = password_policy_errors(new_password)
    if errors:
        raise ValidationError("Password does not meet the policy", {"new_password": errors})
    user = record.user
    user.password_hash = hash_password(new_password)
    user.password_changed_at = utcnow()
    user.failed_login_attempts = 0
    user.locked_until = None
    record.used_at = utcnow()
    revoke_all_sessions(user.id)
    write_audit("auth.password_reset", "user", user.id, actor=user)
    db.session.commit()


def start_mfa_setup(user: User) -> dict:
    if user.mfa_enabled:
        raise ValidationError("MFA is already enabled")
    secret = pyotp.random_base32()
    user.mfa_secret = secret
    db.session.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="Centrelocus SecureOps")
    return {"secret": secret, "otpauth_uri": uri}


def confirm_mfa_setup(user: User, code: str):
    if not user.mfa_secret:
        raise ValidationError("Start MFA setup first")
    if not pyotp.TOTP(user.mfa_secret).verify(code or "", valid_window=1):
        raise ValidationError("Invalid verification code", {"code": ["Code did not match."]})
    user.mfa_enabled = True
    write_audit("auth.mfa_enabled", "user", user.id, actor=user)
    db.session.commit()


def disable_mfa(user: User, password: str, code: str):
    if not verify_password(password, user.password_hash):
        raise AuthenticationError("Password is incorrect")
    if not user.mfa_enabled or not pyotp.TOTP(user.mfa_secret).verify(code or "", valid_window=1):
        raise ValidationError("Invalid MFA code")
    user.mfa_enabled = False
    user.mfa_secret = None
    write_audit("auth.mfa_disabled", "user", user.id, actor=user)
    db.session.commit()


def active_sessions(user: User) -> list[dict]:
    from app.common.utilities.time import to_iso
    records = RefreshToken.query.filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > utcnow()
    ).order_by(RefreshToken.created_at.desc()).all()
    return [{
        "id": r.id, "user_agent": r.user_agent, "ip_address": r.ip_address,
        "created_at": to_iso(r.created_at), "expires_at": to_iso(r.expires_at),
    } for r in records]
