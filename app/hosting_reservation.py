import re

from sqlalchemy import select

from app.database import database
from app.hosting_capacity import HostingCapacityUnavailable, accepts_publication, current_measurement, reservation_bytes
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
    servers = list(database.session.scalars(select(HostingServer).order_by(HostingServer.position).with_for_update()))
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    existing = database.session.scalar(
        select(HostingReservation).where(HostingReservation.customer_id == customer.id, HostingReservation.release == release).with_for_update()
    )
    if existing and existing.state != "RELEASED":
        if existing.artifact_bytes != artifact_bytes or existing.server_id != customer.hosting_server_id:
            raise ValueError("Unveränderliche Hosting-Reservierung widerspricht der Website-Version")
        server = next(server for server in servers if server.id == existing.server_id)
        if not server.active or not current_measurement(server):
            raise HostingCapacityUnavailable("Zugeordneter Hosting-Server ist deaktiviert oder ohne aktuelle Messung")
        return existing
    candidates = [server for server in servers if not customer.hosting_server_id or server.id == customer.hosting_server_id]
    server = next((server for server in candidates if accepts_publication(server, customer.slug, artifact_bytes)), None)
    if server is None:
        raise HostingCapacityUnavailable("Kein geeigneter Hosting-Server mit aktueller Messung und freier Kapazität")
    customer.hosting_server_id = server.id
    reservation = existing or HostingReservation(customer_id=customer.id, server_id=server.id, release=release)
    reservation.server_id, reservation.artifact_bytes = server.id, artifact_bytes
    reservation.reserved_bytes, reservation.state, reservation.confirmed_at = required, "PENDING", None
    database.session.add(reservation)
    database.session.flush()
    return reservation
