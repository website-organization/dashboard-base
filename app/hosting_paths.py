import re
from pathlib import Path

from flask import current_app


def hosting_root(server):
    if not re.fullmatch(r"server[1-9][0-9]*", server.id) or len(server.id) > 32:
        raise ValueError("Eindeutige Hosting-Server-ID erforderlich")
    if server.id == "server1":
        location = current_app.config.get("WEBSITE_PRODUCTION_STORAGE_DIRECTORY")
        if location:
            return Path(location).parent
    location = current_app.config.get("WEBSITE_HOSTING_DIRECTORY")
    if not location:
        raise ValueError("Geschützter Hosting-Speicher ist nicht angebunden")
    return Path(location) / "servers" / server.id / "content"


def metrics_location(server):
    if server.role == "PREVIEW":
        if server.id != "dashboard":
            raise ValueError("Vorschau-Hosting bleibt auf dem Dashboard-Server")
        location = current_app.config.get("WEBSITE_PREVIEW_METRICS_FILE")
        if not location:
            raise ValueError("Dashboard-Hosting-Messung ist nicht angebunden")
        return Path(location), current_app.config.get("WEBSITE_PREVIEW_METRICS_UID", 0)
    return hosting_root(server) / "hosting-metrics" / "status.json", current_app.config.get("WEBSITE_DOMAIN_RECEIPT_UID")
