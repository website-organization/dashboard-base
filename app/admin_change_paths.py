import re

from app.agent_files import website_path


def change_route_path(value):
    if not isinstance(value, str) or value.startswith("//"):
        raise ValueError("Lokaler Seitenpfad erforderlich")
    path = "index.html" if value == "/" else value.removeprefix("/")
    website_path(path)
    if not path.endswith(".html"):
        raise ValueError("Browserprüfung benötigt eine HTML-Seitenadresse")
    return path


def change_request_path(value):
    path = change_route_path(value)
    return "/" if value == "/" else path


def change_check_kind(entry):
    return entry.get("kind") or ("BROWSER" if entry.get("path") == "/" or entry.get("path", "").endswith(".html") else "TECHNICAL")


def validate_technical_target(value):
    if value == ".":
        return value
    if not isinstance(value, str) or len(value) > 150 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*)*", value):
        raise ValueError("Technische Prüfung benötigt einen relativen Datei- oder Verzeichnisbereich")
    if any(part in {".", "..", "node_modules", ".git", "dist"} for part in value.split("/")):
        raise ValueError("Technischer Prüfbereich verlässt den eigenen Website-Code")
    return value
