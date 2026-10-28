from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.hosting_capacity import capacity_details, reservation_bytes, server_purchase_warning
from app.models import HostingAlert, HostingServer, SystemMail
from app.queue import enqueue


def warning_recovered(servers):
    values = [capacity_details(server) for server in servers]
    if not values or any(value is None for value in values):
        return False
    earlier_available = any(value["available_slots"] > 0 and value["available_bytes"] >= reservation_bytes(1) for value in values[:-1])
    return earlier_available or max(values[-1]["disk_ratio"], values[-1]["site_ratio"]) < 0.8


def warning_snapshot(servers):
    return [
        {
            "id": server.id,
            "ipv4": server.ipv4,
            "measured_at": server.measured_at.isoformat(),
            "used_bytes": server.measurement["used_bytes"],
            "free_bytes": server.measurement["free_bytes"],
            "website_count": server.measurement["website_count"],
            "site_limit": server.site_limit,
            **capacity_details(server),
        }
        for server in servers
    ]


def warning_text(snapshot):
    lines = [
        "Neuer Website-Hosting-Server muss gekauft werden.",
        "Alle früheren aktiven Produktionsserver sind ausgelastet; der letzte erreicht mindestens 90 % eines Kapazitätslimits.",
        "Die Belegung berücksichtigt gemessene Dateien, ausstehende Reservierungen und den Betriebspuffer.",
        "Es wurde kein Server bestellt. Bitte Kapazität prüfen und bei Bedarf einen weiteren Server im Admin einrichten.",
    ]
    for value in snapshot:
        lines.extend(
            [
                "",
                f"{value['id']} – {value['ipv4']} – Messung {value['measured_at']}",
                f"Speicher: {value['used_bytes']} Bytes belegt, {value['free_bytes']} Bytes tatsächlich frei; "
                f"Grenze {value['disk_limit_bytes']} Bytes.",
                f"Reserviert: {value['reserved_bytes']} Bytes; Betriebspuffer {value['operating_headroom_bytes']} Bytes.",
                f"Websites: {value['website_count']} gemessen + {value['reserved_slots']} reserviert / {value['site_limit']} erlaubt.",
                f"Auslastung einschließlich Reservierungen/Puffer: Speicher {value['disk_ratio']:.1%}, Websites {value['site_ratio']:.1%}.",
            ]
        )
    return "\n".join(lines)


def evaluate_hosting_warning():
    database.session.execute(insert(HostingAlert).values(id=1, active=False, episode=0).on_conflict_do_nothing(index_elements=["id"]))
    alert = database.session.scalar(select(HostingAlert).where(HostingAlert.id == 1).with_for_update())
    servers = list(
        database.session.scalars(
            select(HostingServer).where(HostingServer.active.is_(True), HostingServer.role == "PRODUCTION").order_by(HostingServer.position)
        )
    )
    if alert.active:
        if warning_recovered(servers):
            alert.active = False
        return
    if not server_purchase_warning(servers):
        return
    alert.active, alert.episode = True, alert.episode + 1
    snapshot = warning_snapshot(servers)
    message = SystemMail(
        business_key=f"hosting-warning:{alert.episode}",
        alert_id=1,
        episode=alert.episode,
        recipient="felix.seidl04@gmail.com",
        subject="Neuer Website-Hosting-Server muss gekauft werden",
        snapshot=snapshot,
        message=warning_text(snapshot),
    )
    database.session.add(message)
    database.session.flush()
    enqueue("SYSTEM_MAIL", message.business_key, {"notification_id": message.id})
