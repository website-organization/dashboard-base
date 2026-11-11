import math


def checked_number(value, minimum=0, maximum=9223372036854775807, nullable=False):
    if value is None and nullable:
        return
    if type(value) not in {int, float} or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Ungültiger Hosting-Ressourcenwert")


def checked_count(value, minimum=0, maximum=9223372036854775807, nullable=False):
    if value is None and nullable:
        return
    if type(value) is not int:
        raise ValueError("Ganzzahliger Hosting-Ressourcenwert erforderlich")
    checked_number(value, minimum, maximum)


def validate_resources(resources):
    if not isinstance(resources, dict) or set(resources) != {"cpu", "memory", "network", "origin", "requests"}:
        raise ValueError("Vollständige Hosting-Ressourcenmessung fehlt")
    cpu, memory, network, origin, requests = (resources[name] for name in ["cpu", "memory", "network", "origin", "requests"])
    if not isinstance(cpu, dict) or set(cpu) != {"cores", "total_ticks", "idle_ticks", "steal_ticks", "load"}:
        raise ValueError("CPU-Messung fehlt")
    checked_count(cpu["cores"], 1, 4096)
    for name in ["total_ticks", "idle_ticks", "steal_ticks"]:
        checked_count(cpu[name])
    if cpu["idle_ticks"] + cpu["steal_ticks"] > cpu["total_ticks"] or not isinstance(cpu["load"], list) or len(cpu["load"]) != 3:
        raise ValueError("CPU-Messung ist widersprüchlich")
    for value in cpu["load"]:
        checked_number(value, maximum=1000000)
    if not isinstance(memory, dict) or set(memory) != {"total_bytes", "available_bytes", "swap_total_bytes", "swap_free_bytes"}:
        raise ValueError("RAM-Messung fehlt")
    for value in memory.values():
        checked_count(value)
    if not memory["total_bytes"] or memory["available_bytes"] > memory["total_bytes"] or memory["swap_free_bytes"] > memory["swap_total_bytes"]:
        raise ValueError("RAM-Messung ist widersprüchlich")
    if not isinstance(network, dict) or set(network) != {"rx_errors", "tx_errors", "rx_dropped", "tx_dropped", "reported_link_bps"}:
        raise ValueError("Netzwerkzustand fehlt")
    for name in ["rx_errors", "tx_errors", "rx_dropped", "tx_dropped"]:
        checked_count(network[name])
    checked_count(network["reported_link_bps"], minimum=1, nullable=True)
    if not isinstance(origin, dict) or set(origin) != {"status", "seconds", "error"}:
        raise ValueError("Antwortprüfung fehlt")
    checked_count(origin["status"], 100, 599, nullable=True)
    checked_number(origin["seconds"], maximum=60, nullable=True)
    if origin["error"] is not None and (not isinstance(origin["error"], str) or len(origin["error"]) > 80):
        raise ValueError("Fehlerzustand ungültig")
    if origin["status"] is None and (origin["error"] is None or origin["seconds"] is not None):
        raise ValueError("Fehlende Antwort wurde nicht als Fehler gekennzeichnet")
    if origin["status"] is not None and (origin["error"] is not None or origin["seconds"] is None):
        raise ValueError("Antwortprüfung ist unvollständig")
    if not isinstance(requests, dict) or set(requests) != {"window_seconds", "requests", "server_errors", "response_p95_seconds", "complete"}:
        raise ValueError("Anfragezustand fehlt")
    if requests["window_seconds"] != 300 or type(requests["complete"]) is not bool:
        raise ValueError("Anfrage-Messfenster ungültig")
    for name in ["requests", "server_errors"]:
        checked_count(requests[name], nullable=True)
    checked_number(requests["response_p95_seconds"], maximum=3600, nullable=True)
    if requests["requests"] is not None and requests["server_errors"] is not None and requests["server_errors"] > requests["requests"]:
        raise ValueError("Fehlerzahl widerspricht den Anfragen")
    if requests["requests"] is None:
        if requests["complete"] or requests["server_errors"] is not None or requests["response_p95_seconds"] is not None:
            raise ValueError("Fehlende Anfragewerte dürfen nicht als vollständig gelten")
    elif requests["server_errors"] is None or (requests["requests"] == 0) != (requests["response_p95_seconds"] is None):
        raise ValueError("Anfrageanzahl und Antwortzeiten passen nicht zusammen")
