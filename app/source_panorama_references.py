import ast
import json
import re
from urllib.parse import urldefrag, urljoin, urlsplit

from app.source_http import SourceUnavailable

literal = r"(\"(?:[^\"\\\r\n]|\\.)*\"|'(?:[^'\\\r\n]|\\.)*')"
panorama_call = re.compile(r"\.(readConfigUrl|openNext|openUrl)\(\s*" + literal)
skin_label = re.compile(r"\.ggId\s*=\s*" + literal)
skin_image = re.compile(r"basePath\s*\+\s*" + literal)


def panorama_literal(value):
    return json.loads(value) if value.startswith('"') else ast.literal_eval(value).replace("\\/", "/")


def panorama_address(base, value, same_origin=True):
    if not isinstance(value, str) or not value or len(value) > 4096 or any(ord(character) < 33 or ord(character) == 127 for character in value):
        raise SourceUnavailable("Panorama-Referenz ist nicht als begrenzte öffentliche Adresse lesbar")
    try:
        address = urldefrag(urljoin(base, value))[0]
        parsed, original = urlsplit(address), urlsplit(base)
        valid = parsed.scheme in {"http", "https"} and parsed.hostname and parsed.port in {None, 80, 443}
        valid = valid and parsed.username is None and parsed.password is None
        if same_origin:
            valid = valid and (parsed.scheme, parsed.hostname, parsed.port) == (original.scheme, original.hostname, original.port)
        if not valid:
            raise ValueError()
        return address
    except ValueError:
        raise SourceUnavailable("Panorama-Referenz verlässt den freigegebenen Originalbereich") from None


def panorama_config_address(base, value):
    if value.endswith(".swf"):
        value = value[:-4] + ".xml"
    if not value.endswith(".xml"):
        return None
    return panorama_address(base, value)


def panorama_script_calls(page, cache):
    scripts = [entry.get("text") or cache.get(entry.get("url"), {}).get("text", "") for entry in page.get("scripts", [])]
    if not any(re.search(r"new\s+pano2vrPlayer\s*\(", script) for script in scripts):
        return []
    result = []
    for script in scripts:
        for match in panorama_call.finditer(script):
            try:
                value = panorama_literal(match[2])
                labels = list(skin_label.finditer(script, 0, match.start()))
                label = panorama_literal(labels[-1][1]) if labels and match[1] != "readConfigUrl" else ""
            except (ValueError, SyntaxError):
                raise SourceUnavailable("Panorama-Aufruf enthält keine eindeutig lesbare Originalreferenz") from None
            if len(result) >= 64:
                raise SourceUnavailable("Panorama enthält zu viele Originalübergänge")
            result.append({"operation": match[1], "value": value, "label": re.sub(r"^Icon[-_]", "", label)})
    return result


def panorama_skin_images(page, cache):
    images = {}
    for entry in page.get("scripts", []):
        script = entry.get("text") or cache.get(entry.get("url"), {}).get("text", "")
        for match in skin_image.finditer(script):
            value = panorama_literal(match[1])
            if value.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
                address = panorama_address(page["url"], value)
                labels = list(skin_label.finditer(script, 0, match.start()))
                label = panorama_literal(labels[-1][1]) if labels else ""
                if address not in images or label:
                    informative = not label.startswith(("Icon-", "Hotspot")) and not label.casefold().startswith("loading")
                    images[address] = {"url": address, "label": label, "informative": informative}
    if len(images) > 128:
        raise SourceUnavailable("Panorama-Oberfläche enthält zu viele Originalbilder")
    return list(images.values())
