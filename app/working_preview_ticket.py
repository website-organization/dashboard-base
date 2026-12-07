import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

from flask import abort
from itsdangerous import BadData
from sqlalchemy import delete, select

from app.admin_preview_settings import preview_settings_version
from app.database import database
from app.models import Customer, PreviewTicket, User
from app.website_project_preview_recovery import restore_project_preview
from app.working_preview import working_candidate
from app.working_preview_session import valid_working_session, working_identity, working_serializer


def issue_working_ticket(customer, reviewer_id, version):
    user = database.session.get(User, reviewer_id)
    if not user or user.role != "ADMIN" or version != preview_settings_version():
        abort(403, "Aktueller Adminzugang erforderlich")
    restore_project_preview(customer)
    publication = working_candidate(customer)
    if not publication:
        abort(409, "Noch keine auslieferbare Arbeitsvorschau vorhanden")
    value = working_identity(customer, publication, reviewer_id, version)
    nonce = secrets.token_hex(32)
    now = datetime.now(UTC)
    database.session.execute(delete(PreviewTicket).where(PreviewTicket.expires_at <= now))
    database.session.add(
        PreviewTicket(
            nonce_digest=hashlib.sha256(nonce.encode()).hexdigest(),
            customer_id=customer.id,
            publication=publication,
            expires_at=now + timedelta(seconds=60),
        )
    )
    database.session.commit()
    return working_serializer("entry").dumps({**value, "nonce": nonce})


def consume_working_ticket(slug, token):
    if not isinstance(token, str) or not 0 < len(token) <= 2000:
        abort(403)
    try:
        value = working_serializer("entry").loads(token, max_age=60)
    except BadData:
        abort(403, "Arbeitsvorschau-Anmeldung ist ungültig oder abgelaufen")
    if not isinstance(value, dict) or not re.fullmatch(r"[a-f0-9]{64}", value.get("nonce", "")):
        abort(403)
    nonce = value.pop("nonce")
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    publication = working_candidate(customer) if customer else None
    signed = working_serializer().dumps(value)
    if not valid_working_session(customer, publication, signed):
        abort(403, "Adminzugang oder Arbeitsvorschau ist nicht mehr gültig")
    ticket = database.session.scalar(
        select(PreviewTicket).where(PreviewTicket.nonce_digest == hashlib.sha256(nonce.encode()).hexdigest()).with_for_update()
    )
    if not ticket or ticket.customer_id != customer.id or ticket.expires_at <= datetime.now(UTC) or ticket.publication != publication:
        abort(403, "Arbeitsvorschau-Anmeldung wurde bereits verwendet oder der Stand wurde geändert")
    database.session.delete(ticket)
    database.session.commit()
    return signed
