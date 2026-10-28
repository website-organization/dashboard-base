from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.models import Customer, HostingReservation

megabyte = 1024 * 1024


class HostingCapacityUnavailable(RuntimeError):
    pass


def current_measurement(server):
    now = datetime.now(UTC)
    return bool(
        server.measurement
        and server.measured_at
        and now - timedelta(seconds=120) <= server.measured_at <= now + timedelta(seconds=5)
        and not server.last_error
        and server.measurement.get("server_id") == server.id
        and server.measurement.get("ipv4") == server.ipv4
    )


def reservation_bytes(artifact_bytes):
    if type(artifact_bytes) is not int or not 1 <= artifact_bytes <= 256 * megabyte:
        raise ValueError("Gemessene Website-Artefaktgröße außerhalb der unterstützten Grenze")
    return 2 * artifact_bytes + max(64 * megabyte, artifact_bytes // 5)


def capacity_details(server):
    if not current_measurement(server):
        return None
    measured = server.measurement
    rows = database.session.execute(
        select(HostingReservation, Customer.slug)
        .join(Customer, Customer.id == HostingReservation.customer_id)
        .where(HostingReservation.server_id == server.id, HostingReservation.state == "PENDING")
    ).all()
    reserved = sum(row.reserved_bytes for row, _ in rows)
    slots = len({row.customer_id for row, slug in rows if slug not in measured["websites"]})
    limit = min(server.disk_limit_bytes, measured["total_bytes"])
    headroom = max(512 * megabyte, min(measured["total_bytes"] // 20, 2048 * megabyte))
    used = measured["used_bytes"]
    count = measured["website_count"]
    return {
        "reserved_bytes": reserved,
        "reserved_slots": slots,
        "operating_headroom_bytes": headroom,
        "disk_limit_bytes": limit,
        "available_bytes": max(0, min(measured["free_bytes"], limit - used) - reserved - headroom),
        "available_slots": max(0, server.site_limit - count - slots),
        "disk_ratio": (used + reserved + headroom) / limit if limit else 1.0,
        "site_ratio": (count + slots) / server.site_limit,
    }


def accepts_publication(server, slug, artifact_bytes):
    details = capacity_details(server)
    if not server.active or server.role != "PRODUCTION" or not details:
        return False
    pending = database.session.scalar(
        select(HostingReservation.id)
        .join(Customer, Customer.id == HostingReservation.customer_id)
        .where(HostingReservation.server_id == server.id, HostingReservation.state == "PENDING", Customer.slug == slug)
        .limit(1)
    )
    extra_slot = int(slug not in server.measurement["websites"] and pending is None)
    return details["available_bytes"] >= reservation_bytes(artifact_bytes) and details["available_slots"] >= extra_slot


def server_purchase_warning(servers):
    candidates = [server for server in servers if server.active and server.role == "PRODUCTION"]
    details = [capacity_details(server) for server in sorted(candidates, key=lambda server: server.position)]
    if not details or any(value is None for value in details):
        return False
    exhausted = all(value["available_slots"] == 0 or value["available_bytes"] < reservation_bytes(1) for value in details[:-1])
    return exhausted and max(details[-1]["disk_ratio"], details[-1]["site_ratio"]) >= 0.9
