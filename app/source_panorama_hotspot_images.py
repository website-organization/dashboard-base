import hashlib
import re

from app.agent_files import website_path
from app.source_panorama_references import literal, panorama_literal, panorama_skin_images


def panorama_hotspot_images(source, page, tour, library):
    required = {hotspot.get("attributes", {}).get("skinid") for scene in tour["scenes"] for hotspot in scene["hotspots"]} - {None, ""}
    if not required:
        return {}
    cache = {}
    for original in source.get("pages", []):
        for script in original.get("scripts", []):
            if script.get("url") and script.get("text"):
                if script["url"] in cache and cache[script["url"]] != script["text"]:
                    raise ValueError("Original-Hotspotgrafik besitzt widersprüchliche gemeinsame Skriptquellen")
                cache[script["url"]] = script["text"]
    result = {}
    template = re.compile(r"\bfunction\s+SkinHotspotClass\s*\([^)]{1,256}\)\s*\{([\s\S]{1,131072}?)\}\s*;\s*this\.addSkinHotspot\s*=")
    root = re.compile(r"\bthis\.__div\.ggId\s*=\s*" + literal)
    action = re.compile(r"\bme\.player\.(?:openUrl|openNext)\(\s*me\.hotspot\.url\s*,\s*me\.hotspot\.target\s*\)")
    for script in page.get("scripts", []):
        text = script.get("text") or cache.get(script.get("url"), "")
        for match in template.finditer(text):
            body = match[1]
            roots = [panorama_literal(value[1]) for value in root.finditer(body)]
            if not required.intersection(roots):
                continue
            images = panorama_skin_images({"url": page["url"], "scripts": [{"text": body}]}, {})
            if len(roots) != 1 or len(images) != 1 or not action.search(body):
                raise ValueError("Ursprünglicher Hotspot benötigt eine eindeutig zugeordnete Bildgrafik und Originalaktion")
            name, original = roots[0], images[0]
            asset = library.get(original["url"])
            if not asset or not asset.get("sha256"):
                raise ValueError("Original-Hotspotgrafik fehlt in den tatsächlich vorbereiteten Medien")
            width, height = asset.get("width"), asset.get("height")
            if any(type(side) is not int or not 1 <= side <= 4096 for side in [width, height]):
                raise ValueError("Original-Hotspotgrafik besitzt keine vollständig geprüften Abmessungen")
            value = {
                "url": original["url"],
                "path": website_path(asset["path"], media=True),
                "sha256": asset["sha256"],
                "width": width,
                "height": height,
                "script_sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
            if name in result and result[name] != value:
                raise ValueError("Original-Hotspotgrafik besitzt mehrere widersprüchliche Darstellungen")
            result[name] = value
    if set(result) != required:
        raise ValueError("Mindestens ein ursprünglicher Hotspot besitzt noch keine geklärte grafische Umsetzung")
    return result
