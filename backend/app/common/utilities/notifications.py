"""Notification fan-out: in-app, optional email and webhook."""
import json
import logging
import smtplib
import threading
from email.message import EmailMessage

from flask import current_app

from app.common.utilities.time import utcnow
from app.extensions import db
from app.modules.notifications.models import Notification, NotificationPreference
from app.modules.users.models import User

logger = logging.getLogger("secureops.notifications")


def _dispatch_email(to_address: str, subject: str, body: str):
    host = current_app.config.get("SMTP_HOST")
    if not host:
        return False
    try:
        msg = EmailMessage()
        msg["From"] = current_app.config["SMTP_FROM"]
        msg["To"] = to_address
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(host, current_app.config["SMTP_PORT"], timeout=10) as smtp:
            smtp.starttls()
            smtp.send_message(msg)
        return True
    except Exception:
        logger.exception("Email notification failed")
        return False


def _dispatch_webhook(payload: dict):
    url = current_app.config.get("NOTIFICATION_WEBHOOK_URL")
    if not url:
        return False

    def _post():
        import urllib.request
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            logger.warning("Webhook notification failed", exc_info=True)

    threading.Thread(target=_post, daemon=True).start()
    return True


def notify(user: User, notif_type: str, title: str, message: str = "", severity: str = "informational", link: str | None = None):
    """Create one notification for a user, honoring their preferences."""
    if not user or not user.is_active:
        return None
    pref = NotificationPreference.query.filter_by(user_id=user.id).first()
    rank = {"informational": 1, "low": 2, "medium": 3, "high": 4, "critical": 5}
    if pref and rank.get(severity, 1) < rank.get(pref.min_severity, 1):
        return None
    notification = Notification(
        user_id=user.id, type=notif_type, title=title[:200], message=message[:2000],
        severity=severity, link=link, channel="in_app",
    )
    db.session.add(notification)
    if pref and pref.email:
        _dispatch_email(user.email, f"[SecureOps] {title}", message)
    _dispatch_webhook({"type": notif_type, "title": title, "severity": severity, "message": message})
    return notification


def notify_permission(permission: str, notif_type: str, title: str, message: str = "", severity: str = "informational", link: str | None = None):
    recipients = [u for u in User.query.filter_by(is_active=True).all() if u.has_permission(permission)]
    for user in recipients:
        notify(user, notif_type, title, message, severity, link)
    return len(recipients)


def mark_read(notification: Notification):
    notification.is_read = True
    notification.read_at = utcnow()
