from datetime import datetime

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.domain_receipts import DomainReceiptError, deployment_receipt
from app.domain_requests import domain_owner, domain_record
from app.domain_state import domain_candidate
from app.hosting_capacity import current_measurement
from app.models import Customer, Domain, HostingReservation, HostingServer, Target
from app.payment_coverage import domain_payment


def release_name(publication):
    return f"{publication['sequence']:012d}-{publication['commit']}" if publication else None


def superseding_receipt(customer, domain, server):
    request = domain.publish_request or {}
    intent = request.get("intent")
    if not intent or intent.get("hosting_server_id") != server.id or not domain.publish_commit:
        return None
    try:
        record = domain_record(domain.publish_generation, intent, request.get("artifact"), request.get("capacity"))
        receipt = deployment_receipt(domain_owner(customer.id), record)
        if receipt and server.measured_at >= datetime.fromisoformat(receipt["observed_at"]):
            return receipt
    except (DomainReceiptError, OSError, ValueError, KeyError, TypeError):
        pass
    return None


def retire_customer_reservations(customer, domain, servers):
    candidate = domain_candidate(customer, domain) if domain and domain_payment(customer) else None
    requested = (domain.publish_request or {}).get("intent", {}).get("publication") if domain else None
    retained = {release_name(candidate), release_name(requested)}
    reservations = list(
        database.session.scalars(
            select(HostingReservation)
            .where(HostingReservation.customer_id == customer.id, HostingReservation.state == "PENDING")
            .order_by(HostingReservation.id)
            .with_for_update()
        )
    )
    for reservation in reservations:
        if reservation.release in retained:
            continue
        if reservation.authorized_generation is None:
            reservation.state = "RELEASED"
            continue
        server = servers.get(reservation.server_id)
        if not domain or not server or not current_measurement(server):
            continue
        if reservation.release in server.measurement["websites"].get(customer.slug, {}).get("releases", []):
            continue
        receipt = superseding_receipt(customer, domain, server)
        if receipt and receipt["generation"] > reservation.authorized_generation:
            reservation.state = "RELEASED"


def retire_hosting_reservations():
    identifiers = list(database.session.scalars(select(HostingReservation.customer_id).where(HostingReservation.state == "PENDING").distinct()))
    database.session.rollback()
    for identifier in identifiers:
        check_job_lease()
        target = database.session.scalar(select(Customer.target_id).where(Customer.id == identifier))
        database.session.execute(select(Target).where(Target.id == target).with_for_update())
        customer = database.session.scalar(select(Customer).where(Customer.id == identifier).with_for_update())
        if not customer:
            database.session.rollback()
            continue
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == identifier).with_for_update())
        servers = {server.id: server for server in database.session.scalars(select(HostingServer).order_by(HostingServer.position).with_for_update())}
        retire_customer_reservations(customer, domain, servers)
        check_job_lease(lock=True)
        database.session.commit()
