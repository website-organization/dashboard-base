from datetime import UTC, datetime, timedelta

from app.database import database
from app.models import HostingSample, HostingServer

gibibyte = 1024**3


def measured_server(index=1, free=30 * gibibyte, cpu=0.2, preview=False, identifier=None):
    server = HostingServer(
        id=identifier or f"own-hosting-{index}",
        position=index,
        ipv4="31.70.152.194" if preview else f"203.0.113.{index}",
        role="PREVIEW" if preview else "PRODUCTION",
        active=True,
        bandwidth_ceiling_bps=1000000000,
        bandwidth_source="Own isolated test upper bound",
    )
    database.session.add(server)
    database.session.flush()
    now = datetime.now(UTC)
    for index in range(31):
        observed = now - timedelta(seconds=(30 - index) * 30)
        resources = {
            "cpu": {"cores": 1, "total_ticks": 100000 + index * 3000, "idle_ticks": 80000 + index * 2400, "steal_ticks": 0, "load": [cpu, cpu, cpu]},
            "memory": {"total_bytes": 4 * gibibyte, "available_bytes": 3 * gibibyte, "swap_total_bytes": 0, "swap_free_bytes": 0},
            "network": {"rx_errors": 0, "tx_errors": 0, "rx_dropped": 0, "tx_dropped": 0, "reported_link_bps": None},
            "origin": {"status": 204, "seconds": 0.002, "error": None},
            "requests": {"window_seconds": 300, "requests": 10, "server_errors": 0, "response_p95_seconds": 0.03, "complete": True},
        }
        measurement = {
            "version": 2,
            "server_id": server.id,
            "ipv4": server.ipv4,
            "observed_at": observed.isoformat(),
            "boot_id": "12345678-1234-1234-1234-123456789abc",
            "uptime_seconds": 10000 + index * 30,
            "total_bytes": 60 * gibibyte,
            "used_bytes": 60 * gibibyte - free - gibibyte,
            "free_bytes": free,
            "website_count": 500,
            "websites": {},
            "resources": resources,
            "network": {"interfaces": ["eth0"], "rx_bytes": index * 1000, "tx_bytes": index * 2000},
            "network_rates": {"rx_bytes_per_second": 1000, "tx_bytes_per_second": 2000},
            "resource_rates": {"busy": cpu, "steal": 0, "network_faults": 0, "elapsed_seconds": 30},
        }
        database.session.add(HostingSample(server_id=server.id, observed_at=observed, value=measurement))
    server.measurement, server.measured_at, server.last_error = measurement, now, None
    database.session.commit()
    return server


def publication(customer, sequence=1):
    return {"slug": customer.slug, "commit": "a" * 40, "sequence": sequence}
