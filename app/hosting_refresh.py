from sqlalchemy import select

from app.database import database
from app.hosting_measurement import read_measurement
from app.models import Customer, HostingReservation, HostingServer


def network_rates(current, previous):
    if not previous or previous["boot_id"] != current["boot_id"] or previous["network"]["interfaces"] != current["network"]["interfaces"]:
        return None
    elapsed = current["uptime_seconds"] - previous["uptime_seconds"]
    deltas = {name: current["network"][name] - previous["network"][name] for name in ["rx_bytes", "tx_bytes"]}
    if elapsed <= 0 or any(value < 0 for value in deltas.values()):
        return None
    return {name.replace("_bytes", "_bytes_per_second"): value / elapsed for name, value in deltas.items()}


def confirm_reservations(server):
    rows = database.session.execute(
        select(HostingReservation, Customer.slug)
        .join(Customer, HostingReservation.customer_id == Customer.id)
        .where(HostingReservation.server_id == server.id, HostingReservation.state == "PENDING")
        .with_for_update(of=HostingReservation)
    ).all()
    for reservation, slug in rows:
        releases = server.measurement["websites"].get(slug, {}).get("releases", [])
        if reservation.release in releases and server.measured_at >= reservation.created_at:
            reservation.state, reservation.confirmed_at = "CONFIRMED", server.measured_at


def refresh_hosting_measurements():
    servers = list(database.session.scalars(select(HostingServer).order_by(HostingServer.position).with_for_update(skip_locked=True)))
    for server in servers:
        try:
            value, observed = read_measurement(server)
            previous = server.measurement
            if server.measured_at and observed < server.measured_at:
                raise ValueError("Hosting-Messung würde einen neueren Stand ersetzen")
            if server.measured_at == observed and {key: entry for key, entry in previous.items() if key != "network_rates"} != value:
                raise ValueError("Derselbe Messzeitpunkt enthält widersprüchliche Daten")
            if not server.measured_at or observed > server.measured_at:
                server.measurement = {**value, "network_rates": network_rates(value, previous)}
                server.measured_at = observed
            server.last_error = None
            if server.disk_limit_bytes == 0:
                server.disk_limit_bytes = value["total_bytes"]
                server.version += 1
            confirm_reservations(server)
        except (OSError, ValueError, TypeError, KeyError):
            server.last_error = "MEASUREMENT_UNAVAILABLE"
    database.session.commit()
