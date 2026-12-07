import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

from flask import abort, current_app, session
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import delete, select

from app.admin_preview_settings import preview_settings_version
from app.database import database
from app.models import PreviewTicket, User


def review_entry_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="admin-review-handoff-v1")


def issue_admin_review_entry(customer, user):
    if not user or user.role != "ADMIN":
        abort(403)
    now, nonce = datetime.now(UTC), secrets.token_hex(32)
    database.session.execute(delete(PreviewTicket).where(PreviewTicket.expires_at <= now))
    database.session.add(
        PreviewTicket(
            nonce_digest=hashlib.sha256(nonce.encode()).hexdigest(),
            customer_id=customer.id,
            publication={"purpose": "ADMIN_REVIEW", "reviewer": user.id, "version": preview_settings_version()},
            expires_at=now + timedelta(seconds=60),
        )
    )
    database.session.commit()
    return review_entry_serializer().dumps({"nonce": nonce})


def consume_admin_review_entry(customer, token):
    if not isinstance(token, str) or not 0 < len(token) <= 1000:
        abort(403)
    try:
        value = review_entry_serializer().loads(token, max_age=60)
    except BadData:
        abort(403, "Die Anmeldung ist abgelaufen. Bitte die Abnahme erneut im Dashboard öffnen.")
    if not isinstance(value, dict) or set(value) != {"nonce"} or not isinstance(value["nonce"], str):
        abort(403)
    if not re.fullmatch(r"[a-f0-9]{64}", value["nonce"]):
        abort(403)
    digest = hashlib.sha256(value["nonce"].encode()).hexdigest()
    ticket = database.session.scalar(select(PreviewTicket).where(PreviewTicket.nonce_digest == digest).with_for_update())
    if not ticket or ticket.customer_id != customer.id or ticket.expires_at <= datetime.now(UTC):
        abort(403, "Anmeldung wurde bereits verwendet oder gehört zu einem anderen Kunden.")
    details = ticket.publication
    if details.get("purpose") != "ADMIN_REVIEW" or type(details.get("reviewer")) is not int:
        abort(403)
    user = database.session.get(User, details["reviewer"])
    if not user or user.role != "ADMIN" or details.get("version") != preview_settings_version():
        abort(403, "Die Admin-Anmeldung ist nicht mehr gültig.")
    database.session.delete(ticket)
    database.session.commit()
    current = database.session.get(User, session.get("user_id")) if type(session.get("user_id")) is int else None
    same_reviewer = session.get("portal_reviewer_id") == user.id and session.get("portal_reviewer_version") == details["version"]
    if not same_reviewer and (not current or current.role != "ADMIN"):
        session.clear()
    session.update(portal_reviewer_id=user.id, portal_reviewer_version=details["version"])
    session.setdefault("portal_csrf", secrets.token_urlsafe(32))
    session.permanent = True
