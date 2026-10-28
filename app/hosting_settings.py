import ipaddress

from flask import abort
from sqlalchemy import func, select, text

from app.database import database
from app.hosting_capacity import capacity_details, current_measurement
from app.models import AuditLog, Customer, HostingServer


def server_details(server):
    measurement = server.measurement
    rates = (measurement or {}).get("network_rates") or {}
    network = (measurement or {}).get("network") or {}
    measured = (
        {
            **{name: measurement[name] for name in ["total_bytes", "used_bytes", "free_bytes", "website_count"]},
            "rx_bytes": network["rx_bytes"],
            "tx_bytes": network["tx_bytes"],
            "rx_bytes_per_second": rates.get("rx_bytes_per_second"),
            "tx_bytes_per_second": rates.get("tx_bytes_per_second"),
            "interfaces": network["interfaces"],
        }
        if measurement
        else None
    )
    state = "DISABLED" if not server.active else "UNREACHABLE" if server.last_error or not measurement else "READY"
    if state == "READY" and not current_measurement(server):
        state = "STALE"
    return {
        "id": server.id,
        "ipv4": server.ipv4,
        "role": server.role,
        "disk_limit_bytes": server.disk_limit_bytes,
        "site_limit": server.site_limit,
        "active": server.active,
        "version": server.version,
        "state": state,
        "measured_at": server.measured_at.isoformat() if server.measured_at else None,
        "measurement": measured,
        "capacity": capacity_details(server),
        "assigned_customers": database.session.scalar(select(func.count()).select_from(Customer).where(Customer.hosting_server_id == server.id)),
    }


def validated_settings(value):
    try:
        address = value.get("ipv4")
        if not isinstance(address, str) or str(ipaddress.IPv4Address(address)) != address or not ipaddress.ip_address(address).is_global:
            raise ValueError()
    except ValueError:
        abort(400, "Öffentliche IPv4-Adresse erforderlich")
    size, limit, active = value.get("disk_limit_bytes"), value.get("site_limit"), value.get("active")
    if type(size) is not int or not 1024 * 1024 <= size <= 9007199254740991:
        abort(400, "Gültige Speichergrenze von mindestens 1 MiB erforderlich")
    if type(limit) is not int or not 1 <= limit <= 10000 or type(active) is not bool:
        abort(400, "Kundenlimit von 1 bis 10000 und aktiver Zustand erforderlich")
    return {"ipv4": address, "disk_limit_bytes": size, "site_limit": limit, "active": active}


def save_hosting_server(value, actor_id, identifier=None):
    settings = validated_settings(value)
    database.session.execute(text("SELECT pg_advisory_xact_lock(805130, 1)"))
    server = database.session.scalar(select(HostingServer).where(HostingServer.id == identifier).with_for_update()) if identifier else None
    if identifier and not server:
        abort(404, "Hosting-Server nicht gefunden")
    if server:
        if type(value.get("version")) is not int or value["version"] != server.version:
            abort(409, "Hosting-Server wurde inzwischen geändert; bitte neu laden")
        assigned = database.session.scalar(select(Customer.id).where(Customer.hosting_server_id == server.id).limit(1))
        if settings["ipv4"] != server.ipv4 and (server.role == "PREVIEW" or assigned):
            abort(409, "Die IP eines zugeordneten Servers kann nicht ohne geprüften Hosting-Umzug geändert werden")
        server.version += 1
    else:
        position = (database.session.scalar(select(func.max(HostingServer.position))) or 0) + 1
        if position > 1000:
            abort(409, "Hosting-Server-Verwaltungsgrenze erreicht")
        server = HostingServer(id=f"server{position}", position=position, role="PRODUCTION", version=1)
    duplicate = database.session.scalar(select(HostingServer.id).where(HostingServer.ipv4 == settings["ipv4"], HostingServer.id != server.id))
    if duplicate:
        abort(409, "IP-Adresse ist bereits einem Hosting-Server zugeordnet")
    if server.ipv4 != settings["ipv4"]:
        server.measurement, server.measured_at, server.last_error = None, None, "MEASUREMENT_UNAVAILABLE"
    for name, value in settings.items():
        setattr(server, name, value)
    database.session.add(server)
    database.session.add(AuditLog(actor_id=actor_id, action="HOSTING_SERVER_UPDATED" if identifier else "HOSTING_SERVER_CREATED", entity=server.id))
    database.session.commit()
    return server_details(server)
