from sqlalchemy import func, select

from app.database import database
from app.hosting_capacity import capacity_details, current_measurement
from app.hosting_history import recent_samples
from app.models import Customer


def server_history(server):
    return [
        {
            "observed_at": item.observed_at.isoformat(),
            "free_bytes": item.value["free_bytes"],
            "ram_available_bytes": item.value["resources"]["memory"]["available_bytes"],
            "cpu_ratio": (item.value.get("resource_rates") or {}).get("busy"),
            "rx_bytes_per_second": (item.value.get("network_rates") or {}).get("rx_bytes_per_second"),
            "tx_bytes_per_second": (item.value.get("network_rates") or {}).get("tx_bytes_per_second"),
        }
        for item in recent_samples(server)
    ]


def server_details(server, capacity=None):
    measurement = server.measurement
    rates, network = (measurement or {}).get("network_rates") or {}, (measurement or {}).get("network") or {}
    resources = (measurement or {}).get("resources") or {}
    measured = None
    if measurement:
        measured = {
            **{name: measurement[name] for name in ["total_bytes", "used_bytes", "free_bytes", "website_count"]},
            "rx_bytes": network["rx_bytes"],
            "tx_bytes": network["tx_bytes"],
            "rx_bytes_per_second": rates.get("rx_bytes_per_second"),
            "tx_bytes_per_second": rates.get("tx_bytes_per_second"),
            "interfaces": network["interfaces"],
            "cpu_ratio": (measurement.get("resource_rates") or {}).get("busy"),
            "cpu_cores": resources.get("cpu", {}).get("cores"),
            "ram_total_bytes": resources.get("memory", {}).get("total_bytes"),
            "ram_available_bytes": resources.get("memory", {}).get("available_bytes"),
            "origin_seconds": resources.get("origin", {}).get("seconds"),
            "origin_status": resources.get("origin", {}).get("status"),
        }
    state = "DISABLED" if not server.active else "UNREACHABLE" if server.last_error or not measurement else "READY"
    if state == "READY" and not current_measurement(server):
        state = "STALE"
    return {
        "id": server.id,
        "ipv4": server.ipv4,
        "role": server.role,
        "active": server.active,
        "version": server.version,
        "state": state,
        "measured_at": server.measured_at.isoformat() if server.measured_at else None,
        "bandwidth_ceiling_bps": server.bandwidth_ceiling_bps,
        "bandwidth_source": server.bandwidth_source,
        "measurement": measured,
        "capacity": capacity if capacity is not None else capacity_details(server),
        "history": server_history(server),
        "assigned_customers": database.session.scalar(select(func.count()).select_from(Customer).where(Customer.hosting_server_id == server.id)),
        "live_websites": database.session.scalar(
            select(func.count()).select_from(Customer).where(Customer.hosting_server_id == server.id, Customer.live.is_(True))
        ),
    }
