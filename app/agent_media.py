from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.agent_files import AgentFileError, media_extensions, website_path


def media_changes(entries):
    if not isinstance(entries, list) or len(entries) > 200:
        raise AgentFileError("Begrenzte Medienliste erforderlich")
    result, names = [], set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "url"}:
            raise AgentFileError("Medienquelle und eigener Dateipfad erforderlich")
        path = website_path(entry["path"], media=True)
        if PurePosixPath(path).suffix.lower() not in media_extensions or path in names:
            raise AgentFileError("Eindeutige Mediendatei erforderlich")
        url = entry["url"]
        try:
            parsed = urlsplit(url) if isinstance(url, str) else None
            valid = parsed and parsed.scheme in {"http", "https"} and parsed.hostname and parsed.port in {None, 80, 443}
            valid = valid and parsed.username is None and parsed.password is None and len(url) <= 4096
            valid = valid and not any(ord(character) < 33 or ord(character) == 127 for character in url)
        except ValueError:
            valid = False
        if not valid:
            raise AgentFileError("Öffentliche Medien-URL ohne Zugangsdaten erforderlich")
        result.append({"path": path, "url": url})
        names.add(path)
    return result


def source_media_plan(plan, source, consent, response):
    entries = media_changes(plan)
    allowed = {entry["url"] for page in source["pages"] for entry in page["media"]}
    occupied = {entry["path"] for entry in response["files"]} | set(response["delete"])
    if len(entries) + len(response["files"]) + len(response["delete"]) > 200:
        raise AgentFileError("Zu viele kombinierte Website-Dateiänderungen")
    if entries and (not isinstance(consent, str) or not consent.strip()):
        raise AgentFileError("Medienfreigabe fehlt")
    denied = {"keine medien", "keine", "keine medien übernehmen", "no media", "none", "no media permitted"}
    if entries and consent.strip().casefold().rstrip(".!;") in denied:
        raise AgentFileError("Medienübernahme wurde ausgeschlossen")
    if any(entry["url"] not in allowed or entry["path"] in occupied for entry in entries):
        raise AgentFileError("Nur deklarierte Originalmedien in eigenen getrennten Mediendateien erlaubt")
    return entries
