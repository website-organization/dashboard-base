from app.database import database
from app.domain_progress import publication_context, publication_guard
from app.hosting_allocation import publication_bytes
from app.hosting_permit import reservation_permit
from app.hosting_reservation import reserve_hosting
from app.website_artifact import export_publication


def prepare_domain_artifact(payload):
    _, domain, intent = publication_context(payload)
    if not intent["enabled"]:
        database.session.rollback()
        return
    snapshot = dict(intent["publication"])
    previous = domain.publish_request.get("artifact")
    database.session.rollback()
    artifact = export_publication(snapshot)
    with publication_guard(payload) as (customer, domain, _):
        reservation = reserve_hosting(customer.id, snapshot, publication_bytes(snapshot))
        reservation.authorized_generation = domain.publish_generation
        capacity = reservation_permit(reservation)
        if previous != artifact or domain.publish_request.get("capacity") != capacity:
            domain.publish_request = {**domain.publish_request, "artifact": artifact, "capacity": capacity}
