from urllib.parse import urljoin

from app.source_image_urls import source_image_urls


def image_source_urls(item, source):
    if item["kind"] not in {"MEDIA", "RENDERED_MEDIA", "ELEMENT"}:
        return []
    value = item["source"]
    if not isinstance(value, dict):
        return []
    attributes = value.get("attributes", {})
    addresses = (value.get("url"), value.get("src"), value.get("current_src"), attributes.get("src"), attributes.get("poster"))
    addresses = {address for address in addresses if isinstance(address, str) and address}
    images = set(source_image_urls(source))
    resolved = set(addresses)
    for origin in item.get("origins", []):
        index = origin.get("page")
        if type(index) is int and 0 <= index < len(source["pages"]):
            resolved.update(urljoin(source["pages"][index]["url"], address) for address in addresses)
    return sorted(resolved & images)


def validate_media_assignment(element, item, source):
    work = element.get("media_work")
    target = element.get("execution_target")
    if target not in {None, "IMPLEMENTATION", "MEDIA_PREPARATION"}:
        raise ValueError(element["id"] + ": unbekannte Zuständigkeit")
    if (target == "MEDIA_PREPARATION") != bool(work):
        raise ValueError(element["id"] + ": Nur MEDIA_PREPARATION benötigt einen Bilddatei-Auftrag; Umsetzung verwendet media_work null")
    if work and work["source_url"] not in image_source_urls(item, source):
        raise ValueError(element["id"] + ": Bildauftrag benötigt eine der angegebenen vollständig aufgelösten image_source_urls")
