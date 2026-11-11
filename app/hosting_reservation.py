import re

from sqlalchemy import select

from app.database import database
from app.hosting_capacity import (
    HostingCapacityUnavailable,
    accepts_publication,
    allocation_rank,
    capacity_details,
    reservation_bytes,
    reserved_execution_ready,
)
from app.models import Customer, HostingReservation, HostingServer


def reserve_hosting(customer_id, publication, artifact_bytes):
    if (
        not isinstance(publication, dict)
        or not isinstance(publication.get("commit"), str)
        or not re.fullmatch(r"[a-f0-9]{40}", publication["commit"])
        or type(publication.get("sequence")) is not int
        or not 0 <= publication["sequence"] <= 999999999999
    ):
        raise ValueError("Konkrete Website-Version für die Hosting-Reservierung erforderlich")
    required = reservation_bytes(artifact_bytes)
    customer = database.session.scalar(select(Customer).where(Customer.id == customer_id).with_for_update().execution_options(populate_existing=True))
    if not customer or publication.get("slug") != customer.slug:
        raise ValueError("Website-Version gehört nicht zum Kunden")
    servers = list(
        database.session.scalars(select(HostingServer).order_by(HostingServer.position).with_for_update().execution_options(populate_existing=True))
    )
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    existing = database.session.scalar(
        select(HostingReservation)
        .where(HostingReservation.customer_id == customer.id, HostingReservation.release == release)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if existing and existing.state != "RELEASED":
        if existing.artifact_bytes != artifact_bytes or existing.server_id != customer.hosting_server_id:
            raise ValueError("Unveränderliche Hosting-Reservierung widerspricht der Website-Version")
        server = next(server for server in servers if server.id == existing.server_id)
        if not reserved_execution_ready(server, existing):
            raise HostingCapacityUnavailable("Zugeordneter Hosting-Server besitzt keine ausreichend geprüfte Betriebsreserve")
        return existing
    candidates = [server for server in servers if not customer.hosting_server_id or server.id == customer.hosting_server_id]
    eligible = [
        server for server in candidates if accepts_publication(server, customer.slug, artifact_bytes, existing=bool(customer.hosting_server_id))
    ]
    server = max(eligible, key=lambda item: allocation_rank(item, capacity_details(item))) if eligible else None
    if server is None:
        raise HostingCapacityUnavailable("Kein geeigneter Hosting-Server mit aktueller Messung und freier Kapazität")
    customer.hosting_server_id = server.id
    reservation = existing or HostingReservation(customer_id=customer.id, server_id=server.id, release=release)
    reservation.server_id, reservation.artifact_bytes = server.id, artifact_bytes
    reservation.reserved_bytes, reservation.state, reservation.confirmed_at = required, "PENDING", None
    database.session.add(reservation)
    database.session.flush()
    return reservation
