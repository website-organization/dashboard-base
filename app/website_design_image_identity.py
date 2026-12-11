import re
from urllib.parse import urljoin


def design_image_assignments(design, catalogue, source):
    digests, aliases = {}, {}
    for item in catalogue["items"]:
        value = item.get("source")
        if item["kind"] != "ARCHIVED_RESPONSE" or not isinstance(value, dict) or not value.get("sha256"):
            continue
        for url in (value.get("url"), value.get("final_url")):
            if url:
                digests[url] = value["sha256"]
                aliases.setdefault(value["sha256"], set()).add(url)
    positions = []
    for position in (design or {}).get("image_positions", []):
        urls = set(re.findall(r"https?://[^\s;]+", position.get("source_reference", "")))
        for url in list(urls):
            urls.update(aliases.get(digests.get(url), set()))
        positions.append((urls, position))
    result = {}
    for item in catalogue["items"]:
        value = item.get("source")
        if item["kind"] not in {"MEDIA", "RENDERED_MEDIA", "ELEMENT"} or not isinstance(value, dict):
            continue
        attributes = value.get("attributes") or {}
        addresses = {value.get("url"), value.get("src"), value.get("current_src"), attributes.get("src"), attributes.get("poster")}
        addresses.discard(None)
        resolved = set(addresses)
        for origin in item.get("origins", []):
            index = origin.get("page")
            if type(index) is int and 0 <= index < len(source.get("pages", [])):
                resolved.update(urljoin(source["pages"][index]["url"], address) for address in addresses)
        matched = [position for urls, position in positions if urls.intersection(resolved)]
        if matched:
            result[item["id"]] = matched
    return result
