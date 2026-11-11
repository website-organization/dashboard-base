import ipaddress

from flask import abort
from sqlalchemy import delete, func, select, text

from app.database import database
from app.hosting_capacity import accepts_publication
from app.hosting_server_record import server_details
from app.models import AuditLog, Customer, HostingSample, HostingServer


def validated_settings(value):
    try:
        address = value.get("ipv4")
        if not isinstance(address, str) or str(ipaddress.IPv4Address(address)) != address or not ipaddress.ip_address(address).is_global:
            raise ValueError()
    except ValueError:
        abort(400, "Öffentliche IPv4-Adresse erforderlich")
    if address == "31.70.152.194":
        abort(400, "Der Dashboard-Server darf kein Kundenhostingziel sein")
    active, bandwidth, source = value.get("active"), value.get("bandwidth_ceiling_bps"), value.get("bandwidth_source")
    if type(active) is not bool:
        abort(400, "Aufnahmestatus erforderlich")
    if source is not None and (not isinstance(source, str) or not source.strip() or len(source) > 253 or any(ord(char) < 32 for char in source)):
        abort(400, "Nachvollziehbare Quelle der Anbindungsobergrenze erforderlich")
    if bandwidth is not None and (type(bandwidth) is not int or not 1 <= bandwidth <= 9007199254740991):
        abort(400, "Gültige vertragliche oder physische Anbindungsobergrenze erforderlich")
    if (source is None) != (bandwidth is None):
        abort(400, "Anbindungsobergrenze und Quelle gemeinsam angeben oder beide leer lassen")
    return {"ipv4": address, "active": active, "bandwidth_ceiling_bps": bandwidth, "bandwidth_source": source.strip() if source else None}


def save_hosting_server(value, actor_id, identifier=None):
    settings = validated_settings(value)
    database.session.execute(text("SELECT pg_advisory_xact_lock(805130, 1)"))
    server = database.session.scalar(select(HostingServer).where(HostingServer.id == identifier).with_for_update()) if identifier else None
    if identifier and not server:
        abort(404, "Hosting-Server nicht gefunden")
    if server:
        if server.role != "PRODUCTION":
            abort(409, "Dashboard-Vorschauen werden getrennt eingerichtet")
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
        if settings["active"]:
            abort(409, "Neuen Server zunächst einrichten und ausreichend messen; anschließend für neue Websites freigeben")
        server = HostingServer(id=f"server{position}", position=position, role="PRODUCTION", version=1, active=False)
    duplicate = database.session.scalar(select(HostingServer.id).where(HostingServer.ipv4 == settings["ipv4"], HostingServer.id != server.id))
    if duplicate:
        abort(409, "IP-Adresse ist bereits einem Hosting-Server zugeordnet")
    was_active = server.active
    if server.ipv4 != settings["ipv4"]:
        if settings["active"]:
            abort(409, "Eine neue Serveradresse zunächst gesperrt einrichten und messen")
        database.session.execute(delete(HostingSample).where(HostingSample.server_id == server.id))
        server.measurement, server.measured_at, server.last_error = None, None, "MEASUREMENT_UNAVAILABLE"
    for name, value in settings.items():
        setattr(server, name, value)
    database.session.add(server)
    database.session.flush()
    if settings["active"] and not was_active and not accepts_publication(server, "", 1):
        abort(409, "Einrichtung, frische vollständige Messreihe und ausreichende Betriebsreserve vor der Aufnahmefreigabe erforderlich")
    database.session.add(AuditLog(actor_id=actor_id, action="HOSTING_SERVER_UPDATED" if identifier else "HOSTING_SERVER_CREATED", entity=server.id))
    database.session.commit()
    return server_details(server)
