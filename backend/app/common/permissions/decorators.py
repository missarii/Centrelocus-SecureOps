"""Server-side permission enforcement."""
from functools import wraps

from flask import g

from app.common.exceptions.errors import AuthenticationError, PermissionDenied
from app.modules.users.models import User


def current_user():
    return getattr(g, "current_user", None)


def _load_user_from_token():
    from flask import request
    from app.common.utilities.security import decode_token
    from app.common.exceptions.errors import AuthenticationError

    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise AuthenticationError("Missing bearer token")
    token = header.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
    except Exception:
        raise AuthenticationError("Invalid or expired access token")
    if payload.get("type") != "access":
        raise AuthenticationError("Wrong token type")
    user = User.query.filter_by(id=payload.get("sub")).first()
    if not user or not user.is_usable:
        raise AuthenticationError("Account is not active")
    return user


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        g.current_user = _load_user_from_token()
        return fn(*args, **kwargs)

    return wrapper


def require_permissions(*permissions: str, any_of: bool = False):
    """Enforce permission-level authorization on the server."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = getattr(g, "current_user", None) or _load_user_from_token()
            g.current_user = user
            granted = user.permission_names()
            allowed = any(p in granted for p in permissions) if any_of else all(p in granted for p in permissions)
            if not allowed:
                raise PermissionDenied(
                    "You do not have permission for this action",
                    errors={"required_permissions": list(permissions)},
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def is_self_or_has(user: User, permission: str) -> bool:
    return user.has_permission(permission)
