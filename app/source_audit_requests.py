import re
from urllib.parse import urlsplit

from app.source_scripts import script_origin

runtime_resource_types = {"script", "stylesheet", "font", "image", "document", "media", "xhr", "fetch", "manifest", "texttrack"}
request_resource_types = runtime_resource_types | {"document", "media", "texttrack", "xhr", "fetch", "eventsource", "websocket", "manifest", "other"}


def original_request_address(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 4096:
        raise ValueError("Originalanforderung benötigt eine begrenzte öffentliche Quelladresse")
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"https", "http"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in {None, 80, 443}
        or parsed.fragment
        or any(ord(character) < 33 or ord(character) == 127 for character in value)
    ):
        raise ValueError("Originalanforderung benötigt eine öffentliche HTTP-Adresse ohne Zugangsdaten")
    return value


def original_audit_requests(values):
    if not isinstance(values, list) or len(values) > 4096:
        raise ValueError("Originalbrowser benötigt begrenzte tatsächliche Ressourcenanforderungen")
    for entry in values:
        fields = {"url", "method", "resource_type", "status", "sha256"}
        if not isinstance(entry, dict) or not fields <= set(entry) <= fields | {"request_body_sha256"}:
            raise ValueError("Originalbrowser benötigt vollständige tatsächliche Ressourcenanforderungen")
        original_request_address(entry["url"])
        if not isinstance(entry["method"], str) or not re.fullmatch(r"[A-Z]{1,20}", entry["method"]):
            raise ValueError("Originalanforderung besitzt keine begrenzte HTTP-Methode")
        if not isinstance(entry["resource_type"], str) or entry["resource_type"] not in request_resource_types:
            raise ValueError("Originalbrowser benötigt den tatsächlich beobachteten Ressourcentyp")
        if entry["status"] not in {"ARCHIVED", "MISSING", "AMBIGUOUS", "BLOCKED"}:
            raise ValueError("Originalbrowser meldet einen unbekannten Ressourcenstatus")
        if entry["status"] == "ARCHIVED":
            catalog = (
                entry["method"] == "POST" and entry["resource_type"] == "xhr" and urlsplit(entry["url"]).path.endswith("/anwendungen-produkte.asp")
            )
            if entry["method"] not in {"GET", "HEAD"} and not catalog:
                raise ValueError("Archivierte Originalanforderung besitzt keine unterstützte lesende Methode")
            if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"]):
                raise ValueError("Archivierte Originalanforderung benötigt ihren unveränderten gelesenen Antwortstand")
            if catalog and "request_body_sha256" not in entry:
                raise ValueError("Archivierte Produktantwort benötigt die exakt gebundene Kategorieanforderung")
        elif entry["sha256"] is not None:
            raise ValueError("Nicht gesicherte Originalanforderung darf keine bestätigten Antwortbytes behaupten")
        if "request_body_sha256" in entry and (
            entry["method"] != "POST"
            or not isinstance(entry["request_body_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", entry["request_body_sha256"])
        ):
            raise ValueError("Originalanforderung besitzt keine gültige tatsächliche Anfrageidentität")
    return values


def original_dependency_origins(page):
    addresses = [page["url"], *page.get("aliases", [])]
    addresses.extend(entry["url"] for entry in [*page.get("scripts", []), *page.get("media", [])] if entry.get("url"))
    addresses.extend(value["url"] for value in page.get("embedded_maps", []))
    addresses.extend(
        entry["attributes"]["src"]
        for entry in page.get("interactive_elements", [])
        if entry["tag"] == "iframe" and entry["attributes"].get("src", "").startswith(("https://", "http://"))
    )
    return {script_origin(original_request_address(address.split("#", 1)[0])) for address in addresses}
