from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.hosting_capacity import capacity_details, production_server
from app.hosting_overview import hosting_overview
from app.models import HostingAlert, HostingServer, SystemMail
from app.queue import enqueue


def warning_snapshot(servers):
    return [
        {
            "id": server.id,
            "ipv4": server.ipv4,
            "measured_at": server.measured_at.isoformat() if server.measured_at else None,
            "website_count": (server.measurement or {}).get("website_count"),
            "capacity": capacity_details(server),
        }
        for server in servers
        if production_server(server) and server.active
    ]


def warning_text(snapshot):
    lines = [
        "Zusätzlichen Kundenhostingserver vorbereiten.",
        "Alle freigegebenen Produktionsserver weisen anhand des zusammenhängenden Messfensters knappe Ressourcen auf.",
        "Berücksichtigt sind Betriebspuffer, Lastverlauf und ausstehende Veröffentlichungsreservierungen.",
        "Website-Anzahlen sind Bestandsinformationen, keine festen Grenzen. Es wurde kein Server bestellt.",
        "Vor einer Bestellung Engpässe und Anbieterkonditionen prüfen; eine Netzobergrenze garantiert keinen freien Durchsatz.",
    ]
    for value in snapshot:
        capacity = value["capacity"]
        if capacity is None:
            continue
        assessment = capacity["assessment"]
        resources = assessment["resources"]
        lines.extend(["", f"{value['id']} – {value['ipv4']} – Messung {value['measured_at']}", *assessment["reasons"]])
        lines.extend(
            [
                f"Speicher nach Reservierungen und Betriebspuffer: {capacity['available_bytes']} Bytes verfügbar.",
                f"Reservierungen: {capacity['reserved_bytes']} Bytes für {capacity['reserved_publications']} Veröffentlichungen.",
                f"Messfenster: {assessment['covered_seconds']} Sekunden, {assessment['samples']} Stichproben.",
                f"CPU-Mittel: {resources['cpu_average']:.1%}; RAM-P05 verfügbar: {resources['ram_available_p05_bytes']} Bytes.",
                f"Netz-P95: {resources['network_p95_bps']:.0f} bit/s; Obergrenze: {resources['bandwidth_ceiling_bps']} bit/s.",
                f"Bandbreitenquelle: {resources['bandwidth_source']}.",
                "Speichertrend: "
                + (
                    "noch keine vollständige Tageshistorie."
                    if capacity["disk_growth_bytes_per_day"] is None
                    else f"{capacity['disk_growth_bytes_per_day']} Bytes/Tag."
                ),
            ]
        )
    return "\n".join(lines)


def evaluate_hosting_warning():
    database.session.execute(insert(HostingAlert).values(id=1, active=False, episode=0).on_conflict_do_nothing(index_elements=["id"]))
    alert = database.session.scalar(select(HostingAlert).where(HostingAlert.id == 1).with_for_update())
    servers = list(database.session.scalars(select(HostingServer).order_by(HostingServer.position)))
    overview = hosting_overview(servers)
    if alert.active:
        if overview["recovered"] or overview["state"] == "CLOSED":
            alert.active = False
        return
    if overview["state"] not in {"PREPARE", "EXHAUSTED"}:
        return
    alert.active, alert.episode = True, alert.episode + 1
    snapshot = warning_snapshot(servers)
    message = SystemMail(
        business_key=f"hosting-warning:{alert.episode}",
        alert_id=1,
        episode=alert.episode,
        recipient="felix.seidl04@gmail.com",
        subject="Zusätzlichen Website-Hostingserver vorbereiten",
        snapshot=snapshot,
        message=warning_text(snapshot),
    )
    database.session.add(message)
    database.session.flush()
    enqueue("SYSTEM_MAIL", message.business_key, {"notification_id": message.id})
