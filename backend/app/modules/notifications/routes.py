"""Notification API (always scoped to the current user)."""
from flask import Blueprint, g, request

from app.common.exceptions.errors import NotFoundError
from app.common.permissions.decorators import auth_required, require_permissions
from app.common.utilities.notifications import mark_read
from app.common.utilities.pagination import page_params, paginate
from app.common.utilities.responses import ok
from app.common.validators.fields import validate_payload
from app.extensions import db
from app.modules.notifications.models import Notification, NotificationPreference
from app.modules.vulnerabilities.models import SEVERITIES

bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@bp.get("")
@require_permissions("notifications.read", any_of=True)
def list_notifications():
    page, per_page = page_params()
    query = Notification.query.filter_by(user_id=g.current_user.id)
    if request.args.get("unread") == "true":
        query = query.filter_by(is_read=False)
    items, meta = paginate(query.order_by(Notification.created_at.desc()), page, per_page)
    meta["unread_count"] = Notification.query.filter_by(user_id=g.current_user.id, is_read=False).count()
    return ok([n.to_dict() for n in items], "Notifications retrieved", meta)


@bp.get("/unread-count")
@auth_required
def unread_count():
    count = Notification.query.filter_by(user_id=g.current_user.id, is_read=False).count()
    return ok({"unread": count}, "Unread count retrieved")


@bp.post("/<notification_id>/read")
@auth_required
def read_notification(notification_id):
    notification = Notification.query.filter_by(id=notification_id, user_id=g.current_user.id).first()
    if not notification:
        raise NotFoundError("Notification not found")
    mark_read(notification)
    db.session.commit()
    return ok(notification.to_dict(), "Notification marked as read")


@bp.post("/read-all")
@auth_required
def read_all():
    items = Notification.query.filter_by(user_id=g.current_user.id, is_read=False).all()
    for item in items:
        mark_read(item)
    db.session.commit()
    return ok({"updated": len(items)}, "All notifications marked as read")


@bp.get("/preferences")
@auth_required
def get_preferences():
    pref = NotificationPreference.query.filter_by(user_id=g.current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=g.current_user.id)
        db.session.add(pref)
        db.session.commit()
    return ok(pref.to_dict(), "Notification preferences retrieved")


@bp.patch("/preferences")
@auth_required
def update_preferences():
    data = validate_payload(request.get_json(silent=True), {
        "in_app": {"type": bool},
        "email": {"type": bool},
        "min_severity": {"type": str, "enum": SEVERITIES},
    }, partial=True)
    pref = NotificationPreference.query.filter_by(user_id=g.current_user.id).first()
    if not pref:
        pref = NotificationPreference(user_id=g.current_user.id)
        db.session.add(pref)
    for field, value in data.items():
        setattr(pref, field, value)
    db.session.commit()
    return ok(pref.to_dict(), "Notification preferences updated")
