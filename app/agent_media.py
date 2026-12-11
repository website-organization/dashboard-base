from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.agent_files import AgentFileError, media_extensions, website_path
from app.source_cms_variants import cms_quality_candidate
from app.source_download_urls import source_download_urls
from app.source_image_locations import larger_original_url
from app.website_limits import maximum_website_files


def media_changes(entries):
    if not isinstance(entries, list) or len(entries) > maximum_website_files:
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


def media_endpoint(address):
    parsed = urlsplit(address)
    return parsed.scheme, parsed.netloc, parsed.path, parsed.query


def source_media_urls(source):
    allowed = {entry["url"] for page in source["pages"] for entry in page["media"]}
    allowed.update(source_download_urls(source))
    allowed.update(url for url in source.get("request_urls", []) if url.startswith(("https://", "http://")))
    endpoints = {media_endpoint(address) for address in allowed}
    allowed.update(
        link["url"]
        for page in source["pages"]
        for link in page.get("links", [])
        if (PurePosixPath(urlsplit(link["url"]).path).suffix.lower() in media_extensions | {".svg"} or media_endpoint(link["url"]) in endpoints)
    )
    allowed.update(address for url in list(allowed) if (address := larger_original_url(url)))
    allowed.update(address for url in list(allowed) if (address := cms_quality_candidate(url)))
    return allowed


def source_media_plan(plan, source, response):
    entries = media_changes(plan)
    allowed = source_media_urls(source)
    occupied = {entry["path"] for entry in response["files"]} | set(response["delete"])
    if len(entries) + len(response["files"]) + len(response["delete"]) > maximum_website_files:
        raise AgentFileError("Zu viele kombinierte Website-Dateiänderungen")
    for entry in entries:
        if entry["url"] not in allowed:
            raise AgentFileError("Medien-URL ist weder als Originalmedium noch als direkter Original-Medienlink deklariert", entry["path"])
        if entry["path"] in occupied:
            raise AgentFileError("Mediendatei darf nicht zugleich als Text geschrieben oder gelöscht werden", entry["path"])
    return entries
