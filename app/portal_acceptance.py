from flask import abort
from itsdangerous import BadData
from sqlalchemy import select

from app.build_progress import build_lock
from app.database import database
from app.demo_access import preview_identity
from app.domain_requests import request_customer_domain
from app.interactive_access import guard_interactive_business
from app.models import AuditLog, PortalAcceptance, Target
from app.portal_acceptance_state import acceptance_digest, valid_acceptance
from app.portal_access import portal_customer
from app.portal_candidate import acceptance_serializer, preview_candidate
from app.preview_version_lock import preview_version_lock
from app.website_publication import PublicationUnavailable


def signed_acceptance(customer, token):
    if not isinstance(token, str) or not 1 <= len(token) <= 12000:
        abort(403, "Die Vorschau-Bestätigung fehlt. Bitte laden Sie den aktuellen Stand neu.")
    try:
        value = acceptance_serializer().loads(token, max_age=1800)
    except BadData:
        abort(403, "Die Vorschau-Bestätigung ist abgelaufen oder ungültig.")
    fields = {"customer_id", "identity", "build_id", "publication", "artifact"}
    if (
        not isinstance(value, dict)
        or set(value) != fields
        or value["customer_id"] != customer.id
        or value["identity"] != preview_identity(customer)
        or type(value["build_id"]) is not int
        or not 1 <= value["build_id"] <= 2147483647
    ):
        abort(403, "Die Bestätigung gehört nicht zu Ihrer Vorschau.")
    return value


def accept_preview(customer, token, confirmed):
    guard_interactive_business(customer)
    if confirmed is not True:
        abort(400, "Bitte bestätigen Sie ausdrücklich, dass Sie diese Vorschau annehmen.")
    selected = signed_acceptance(customer, token)
    with build_lock(selected["build_id"]):
        database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
        customer = portal_customer(locked=True)
        existing = database.session.scalar(
            select(PortalAcceptance).where(PortalAcceptance.build_id == selected["build_id"], PortalAcceptance.customer_id == customer.id)
        )
        if existing:
            if not valid_acceptance(existing) or existing.publication != selected["publication"] or existing.artifact != selected["artifact"]:
                abort(409, "Die gespeicherte Annahme gehört zu einer anderen Website-Version.")
            database.session.rollback()
            return existing
        try:
            with preview_version_lock(customer.slug):
                current = preview_candidate(customer)
                if current is None or current != selected:
                    abort(409, "Die Vorschau wurde geändert oder ist noch nicht bereit. Bitte den aktuellen Stand erneut prüfen.")
                record = PortalAcceptance(
                    customer_id=customer.id,
                    build_id=selected["build_id"],
                    publication=selected["publication"],
                    artifact=selected["artifact"],
                    content_sha256=acceptance_digest(customer.id, selected["build_id"], selected["publication"], selected["artifact"]),
                )
                database.session.add(record)
                database.session.flush()
                customer.preview_status = "ACCEPTED"
                database.session.add(AuditLog(action="CUSTOMER_PREVIEW_ACCEPTED", entity=f"preview:{record.build_id}"))
                request_customer_domain(customer)
                database.session.commit()
                return record
        except (PublicationUnavailable, OSError):
            abort(409, "Die Vorschau ist gerade nicht unverändert verfügbar. Bitte laden Sie die Seite neu.")
