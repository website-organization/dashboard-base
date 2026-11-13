from flask import abort
from itsdangerous import BadData
from sqlalchemy import select

from app.build_progress import build_lock
from app.database import database
from app.demo_access import preview_identity
from app.interactive_access import guard_interactive_business
from app.models import AuditLog, PortalRequest, Target, WebsiteBuild
from app.portal_access import portal_customer
from app.portal_candidate import preview_candidate
from app.portal_updates import submit_portal_update
from app.preview_undo_state import initialize_undo, undo_key, undo_serializer, undo_source
from app.preview_version_lock import preview_version_lock
from app.update_queue import update_lock
from app.website_publication import PublicationUnavailable


def selected_undo(customer, token):
    if not isinstance(token, str) or not 1 <= len(token) <= 12000:
        abort(403, "Die Bestätigung für die Rücknahme fehlt.")
    try:
        selected = undo_serializer().loads(token, max_age=1800)
    except BadData:
        abort(403, "Die Bestätigung für die Rücknahme ist ungültig oder abgelaufen.")
    if (
        not isinstance(selected, dict)
        or set(selected) != {"customer_id", "identity", "build_id", "publication", "artifact"}
        or selected["customer_id"] != customer.id
        or selected["identity"] != preview_identity(customer)
        or type(selected["build_id"]) is not int
        or not 1 <= selected["build_id"] <= 2147483647
    ):
        abort(403, "Die Bestätigung gehört nicht zu Ihrer Demo.")
    return selected


def undo_preview(customer, token, confirmed):
    guard_interactive_business(customer)
    if confirmed is not True:
        abort(400, "Bitte bestätigen Sie die Rücknahme der letzten Demo-Änderung.")
    selected = selected_undo(customer, token)
    with update_lock(customer.target_id), build_lock(selected["build_id"]):
        database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
        customer = portal_customer(locked=True)
        existing = database.session.scalar(
            select(PortalRequest).where(PortalRequest.customer_id == customer.id, PortalRequest.request_key == undo_key(selected))
        )
        if existing:
            database.session.rollback()
            return existing
        try:
            with preview_version_lock(customer.slug):
                current = preview_candidate(customer)
                previous = undo_source(current)
                if current != selected or not previous:
                    abort(409, "Diese Demo wurde bereits geändert oder angenommen. Bitte laden Sie den aktuellen Stand neu.")
                original = database.session.get(WebsiteBuild, current["build_id"])
                database.session.add(AuditLog(action="CUSTOMER_PREVIEW_UNDO", entity=f"preview:{original.id}"))
                return submit_portal_update(
                    customer,
                    f"Letzte Demo-Änderung #{original.id} rückgängig machen.",
                    undo_key(selected),
                    [],
                    initialize=initialize_undo(original, previous),
                )
        except (PublicationUnavailable, OSError):
            abort(409, "Die Demo wird gerade aktualisiert. Bitte versuchen Sie es gleich erneut.")
