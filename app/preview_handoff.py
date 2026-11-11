import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

from flask import abort, current_app
from itsdangerous import BadData, URLSafeTimedSerializer
from sqlalchemy import delete, select

from app.admin_preview_settings import preview_settings_version
from app.customer_access import customer_access_allowed
from app.database import database
from app.demo_access import demo_accessible, preview_identity
from app.models import Customer, PreviewTicket, User
from app.portal_candidate import preview_candidate
from app.website_publication import PublicationUnavailable, published_website


def ticket_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="portal-preview-entry-v1")


def issue_ticket(customer, reviewer_id=None, reviewer_version=None):
    if reviewer_id is None and not customer_access_allowed(customer):
        abort(403, "Die Vorschau wurde noch nicht für den Kunden freigegeben.")
    if reviewer_id is not None:
        reviewer = database.session.get(User, reviewer_id)
        if not reviewer or reviewer.role != "ADMIN":
            abort(403, "Admin-Anmeldung erforderlich")
    candidate = preview_candidate(customer)
    if not candidate:
        abort(409, "Ihre aktuelle Vorschau ist noch nicht verfügbar.")
    now = datetime.now(UTC)
    nonce = secrets.token_hex(32)
    database.session.execute(delete(PreviewTicket).where(PreviewTicket.expires_at <= now))
    database.session.add(
        PreviewTicket(
            nonce_digest=hashlib.sha256(nonce.encode()).hexdigest(),
            customer_id=customer.id,
            publication=candidate["publication"],
            expires_at=now + timedelta(seconds=60),
        )
    )
    value = {"slug": customer.slug, "identity": preview_identity(customer), "nonce": nonce}
    if reviewer_id is not None:
        version = preview_settings_version() if reviewer_version is None else reviewer_version
        value.update(reviewer=reviewer_id, reviewer_version=version)
    database.session.commit()
    return ticket_serializer().dumps(value)


def consume_ticket(slug, token):
    if not isinstance(token, str) or not 1 <= len(token) <= 2000:
        abort(403, "Bitte öffnen Sie die Vorschau erneut über Ihren Kundenbereich.")
    try:
        value = ticket_serializer().loads(token, max_age=60)
    except BadData:
        abort(403, "Die Vorschau-Anmeldung ist abgelaufen oder ungültig.")
    if (
        not isinstance(value, dict)
        or set(value) not in ({"slug", "identity", "nonce"}, {"slug", "identity", "nonce", "reviewer", "reviewer_version"})
        or value["slug"] != slug
        or not isinstance(value["nonce"], str)
        or not re.fullmatch(r"[0-9a-f]{64}", value["nonce"])
    ):
        abort(403, "Diese Anmeldung gehört nicht zu dieser Vorschau.")
    digest = hashlib.sha256(value["nonce"].encode()).hexdigest()
    ticket = database.session.scalar(select(PreviewTicket).where(PreviewTicket.nonce_digest == digest).with_for_update())
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    reviewer_id = value.get("reviewer")
    reviewer = database.session.get(User, reviewer_id) if type(reviewer_id) is int else None
    if "reviewer" in value and (
        not reviewer
        or reviewer.role != "ADMIN"
        or type(value["reviewer_version"]) is not int
        or value["reviewer_version"] != preview_settings_version()
    ):
        abort(403, "Die Admin-Anmeldung ist nicht mehr gültig.")
    if not ticket or not customer or ticket.customer_id != customer.id or ticket.expires_at <= datetime.now(UTC):
        abort(403, "Die Vorschau-Anmeldung wurde bereits verwendet oder ist abgelaufen.")
    if reviewer_id is None and not customer_access_allowed(customer):
        abort(403, "Die Vorschau wurde noch nicht für den Kunden freigegeben.")
    try:
        publication = published_website(slug)
    except PublicationUnavailable:
        publication = None
    if value["identity"] != preview_identity(customer) or publication != ticket.publication or not demo_accessible(customer, publication):
        abort(403, "Die Vorschau wurde geändert oder geschlossen. Bitte erneut im Kundenbereich öffnen.")
    database.session.delete(ticket)
    database.session.commit()
    return customer, reviewer_id, value.get("reviewer_version")
