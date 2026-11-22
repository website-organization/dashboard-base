from math import isfinite
from urllib.parse import parse_qs, urlsplit

from app.source_map_markup import map_address, map_content_text, map_markup
from app.source_umap_backup import umap_exports_enabled


def original_view_bounds(properties):
    limits = properties.get("limitBounds") or {}
    keys = ("south", "west", "north", "east")
    if not any(limits.get(key) not in (None, "") for key in keys):
        return {}
    try:
        south, west, north, east = (float(limits[key]) for key in keys)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Originalkarte besitzt unvollständige Ansichtsgrenzen") from error
    if not all(isfinite(n) for n in (south, west, north, east)) or not -90 <= south < north <= 90 or west >= east:
        raise ValueError("Originalkarte besitzt ungültige Ansichtsgrenzen")
    return {"viewBounds": [[south, west], [north, east]]}


def collection_presentation(value, media):
    base = value["url"]
    properties = value["configuration"]["properties"]
    query = parse_qs(urlsplit(value.get("frame_url") or base).query)

    def enabled(name):
        return query.get(name, [properties.get(name)])[-1] in (True, "true")

    result = {"scale": enabled("scaleControl"), **original_view_bounds(properties)}
    if umap_exports_enabled(value):
        result["dataExport"] = True
        if "backup" in value:
            result["originalBackup"] = value["backup"]["text"]
    credits = []
    for key in ("shortCredit", "longCredit"):
        if properties.get(key):
            markup, _ = map_markup(properties[key], base, media)
            if text := map_content_text(markup).strip():
                credits.append(text)
    if credits:
        result["mapCredit"] = " · ".join(dict.fromkeys(credits))
    if not enabled("captionControl"):
        return result
    nodes = []

    def link(label, url):
        target = map_address(url, base)
        nodes.append({"kind": "element", "tag": "a", "href": target, "children": [{"kind": "text", "text": label}]})
        nodes.append({"kind": "element", "tag": "br", "children": []})

    link(properties["name"], base)
    for key in ("description", "shortCredit", "longCredit"):
        content, changes = map_markup(properties.get(key) or "", base, media)
        if changes:
            raise ValueError("Karteninformationen benötigen eine gesonderte Überprüfung ihrer Medien und Verweise")
        nodes.extend(content)
    licence = properties.get("licence") or {}
    if licence.get("url"):
        link(licence.get("name") or licence["url"], licence["url"])
    elif licence.get("name"):
        nodes.append({"kind": "element", "tag": "p", "children": [{"kind": "text", "text": licence["name"]}]})
    for item in properties.get("help_links") or []:
        label = item["label"] + (" (" + item["lang"] + ")" if item.get("lang") else "")
        link(label, item["url"])
    return {**result, "information": nodes}
