from app.hosting_assessment import recovered_assessment
from app.hosting_capacity import capacity_details, production_server
from app.hosting_policy import policy


def hosting_overview(servers, values=None):
    candidates = [server for server in servers if production_server(server)]
    details = values if values is not None else {server.id: capacity_details(server) for server in candidates}
    enabled = [server for server in candidates if server.active]
    states = {server.id: details[server.id]["assessment"]["state"] if details.get(server.id) else "UNKNOWN" for server in candidates}
    available = [server for server in enabled if states[server.id] == "AVAILABLE"]
    potential = [server for server in candidates if not server.active and states[server.id] in {"AVAILABLE", "PREPARE"}]
    if available:
        state, message = "AVAILABLE", "Weitere Kundenwebsites können aufgenommen werden."
    elif not enabled or potential:
        state, message = "CLOSED", "Aufnahmesperren oder Servereinrichtung prüfen; daraus folgt noch kein Kaufbedarf."
    elif any(states[server.id] == "UNKNOWN" for server in enabled):
        state, message = "UNKNOWN", "Kapazität derzeit nicht zuverlässig bewertbar: aktuelle oder ausreichende Messdaten fehlen."
    elif any(states[server.id] == "FAULT" for server in enabled):
        state, message = "FAULT", "Technische Störung prüfen; ein zusätzlicher Server ist daraus allein nicht ableitbar."
    elif any(states[server.id] == "BUSY" for server in enabled):
        state, message = "BUSY", "Kurzzeitige Lastspitze: weitere Veröffentlichungen warten auf freie Betriebsreserve."
    else:
        state = "PREPARE" if any(states[server.id] == "PREPARE" for server in enabled) else "EXHAUSTED"
        message = "Zusätzlichen Hostingserver vorbereiten: die gemessenen Reserven der freigegebenen Server werden knapp."
    return {
        "state": state,
        "message": message,
        "production_servers": len(candidates),
        "accepting_servers": sum(server.active and states[server.id] in {"AVAILABLE", "PREPARE"} for server in candidates),
        "recovered": any(recovered_assessment(details[server.id], details[server.id]["assessment"]) for server in available),
        "policy": policy,
    }
