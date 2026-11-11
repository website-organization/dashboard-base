from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.database import database
from app.hosting_assessment import assess_server
from app.hosting_policy import disk_growth, megabyte, operating_headroom, policy
from app.models import HostingReservation


class HostingCapacityUnavailable(RuntimeError):
    pass


def production_server(server):
    return bool(server and server.role == "PRODUCTION" and server.ipv4 != "31.70.152.194")


def current_measurement(server):
    now = datetime.now(UTC)
    return bool(
        server.measurement
        and server.measured_at
        and now - timedelta(seconds=policy["freshness_seconds"]) <= server.measured_at <= now + timedelta(seconds=5)
        and not server.last_error
        and server.measurement.get("server_id") == server.id
        and server.measurement.get("ipv4") == server.ipv4
    )


def reservation_bytes(artifact_bytes):
    if type(artifact_bytes) is not int or not 1 <= artifact_bytes <= 256 * megabyte:
        raise ValueError("Gemessene Website-Artefaktgröße außerhalb der unterstützten Grenze")
    return 2 * artifact_bytes + max(64 * megabyte, artifact_bytes // 5)


def capacity_details(server, excluding=None):
    if not production_server(server) or not current_measurement(server) or server.measurement.get("version") != 2:
        return None
    measured = server.measurement
    pending = list(
        database.session.scalars(select(HostingReservation).where(HostingReservation.server_id == server.id, HostingReservation.state == "PENDING"))
    )
    pending = [row for row in pending if row.id != excluding]
    reserved = sum(row.reserved_bytes for row in pending)
    headroom = operating_headroom(measured["total_bytes"])
    details = {
        "reserved_bytes": reserved,
        "reserved_publications": len(pending),
        "operating_headroom_bytes": headroom,
        "total_bytes": measured["total_bytes"],
        "available_bytes": max(0, measured["free_bytes"] - reserved - headroom),
        "disk_ratio": (measured["used_bytes"] + reserved + headroom) / measured["total_bytes"],
        "disk_growth_bytes_per_day": disk_growth(server),
        "reference_release_bytes": max([reservation_bytes(1), *(row.reserved_bytes for row in pending)]),
    }
    return {**details, "assessment": assess_server(server, details, pending)}


def fits_capacity(details, artifact_bytes, recovering=False):
    if not details or details["assessment"]["state"] not in {"AVAILABLE", "PREPARE", "EXHAUSTED"}:
        return False
    resources = details["assessment"]["resources"]
    required = artifact_bytes + 64 * megabyte if recovering else reservation_bytes(artifact_bytes)
    memory = resources["ram_available_p05_bytes"] - resources["ram_operating_bytes"] - resources["ram_reserved_bytes"]
    cpu = resources["cpu_average"] + resources["cpu_reserved_ratio"] + policy["publication_cpu_ratio"]
    traffic = resources["network_p95_bps"] + resources["network_reserved_bps"] + artifact_bytes * 8 / policy["transfer_window_seconds"]
    return bool(
        details["available_bytes"] >= required
        and memory >= policy["publication_memory_bytes"]
        and cpu < policy["cpu_stop"]
        and traffic < resources["bandwidth_ceiling_bps"] * policy["network_stop"]
    )


def accepts_publication(server, slug, artifact_bytes, existing=False):
    reservation_bytes(artifact_bytes)
    return bool((server.active or existing) and fits_capacity(capacity_details(server), artifact_bytes))


def reserved_execution_ready(server, reservation):
    if not production_server(server) or reservation.server_id != server.id or reservation.state not in {"PENDING", "CONFIRMED"}:
        return False
    details = capacity_details(server, excluding=reservation.id)
    return fits_capacity(details, reservation.artifact_bytes, recovering=reservation.state == "CONFIRMED")


def allocation_rank(server, details):
    resources = details["assessment"]["resources"]
    cpu = 1 - resources["cpu_average"] - resources["cpu_reserved_ratio"]
    ram = (resources["ram_available_p05_bytes"] - resources["ram_reserved_bytes"] - resources["ram_operating_bytes"]) / resources["ram_total_bytes"]
    network = 1 - (resources["network_p95_bps"] + resources["network_reserved_bps"]) / resources["bandwidth_ceiling_bps"]
    return min(cpu, ram, network), details["available_bytes"], server.id
