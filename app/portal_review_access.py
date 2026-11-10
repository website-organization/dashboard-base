import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from flask import abort, current_app, request, session
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.customer_identity import valid_customer_code
from app.database import database
from app.models import Customer, PortalLoginLimit, Target, User
from app.security import verify_admin


def reviewer():
    identifier = session.get("portal_reviewer_id")
    user = database.session.get(User, identifier) if type(identifier) is int else None
    if not user or user.role != "ADMIN":
        session.pop("portal_reviewer_id", None)
        return None
    return user


def require_reviewer():
    user = reviewer()
    if user is None:
        abort(401, "Bitte mit der Admin-Kennung anmelden.")
    return user


def review_customer(code):
    if not valid_customer_code(code):
        abort(404, "Kunde nicht gefunden")
    customer = database.session.scalar(
        select(Customer)
        .join(Target)
        .where(
            Customer.access_code == code, Target.email_approved.is_(True), Target.consent_at.is_not(None), Target.telephone_status == "EMAIL_APPROVED"
        )
    )
    if customer is None:
        abort(404, "Kunde nicht gefunden")
    return customer


def login_reviewer(username, password):
    now = datetime.now(UTC)
    key = hmac.new(current_app.secret_key, ("portal-review:" + (request.remote_addr or "unknown")).encode(), hashlib.sha256).hexdigest()
    database.session.execute(insert(PortalLoginLimit).values(key=key, window_started_at=now, attempts=0).on_conflict_do_nothing())
    limit = database.session.scalar(select(PortalLoginLimit).where(PortalLoginLimit.key == key).with_for_update())
    if now - limit.window_started_at >= timedelta(minutes=15):
        limit.window_started_at, limit.attempts = now, 0
    if limit.attempts >= 10:
        database.session.commit()
        abort(429, "Zu viele Anmeldeversuche. Bitte in 15 Minuten erneut versuchen.")
    limit.attempts += 1
    user = database.session.scalar(select(User).where(User.username == username, User.role == "ADMIN")) if len(username) <= 80 else None
    valid = bool(user and user.password_hash and 10 <= len(password) <= 256 and verify_admin(password, user.password_hash))
    if valid:
        limit.attempts = 0
    database.session.commit()
    if not valid:
        abort(401, "Admin-Anmeldung fehlgeschlagen.")
    session.clear()
    session.update(portal_reviewer_id=user.id, portal_csrf=secrets.token_urlsafe(32))
    session.permanent = True
    return user
