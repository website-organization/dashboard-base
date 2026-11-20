import base64
import hashlib
import re

from app.source_document import SourceDocument
from app.source_panorama_references import panorama_address

encoded_markup = re.compile(r"\.innerHTML\s*=\s*[A-Za-z_$][\w$]*\(\s*[\"']([A-Za-z0-9+/=]{16,131072})[\"']\s*\)")


def attribution_document(page, markup):
    parser = SourceDocument(page["url"])
    parser.feed(markup)
    parser.close()
    return parser.document()


def panorama_player_information(page, cache=None):
    result = []
    for script in page.get("scripts", []):
        text = script.get("text") or (cache or {}).get(script.get("url"), {}).get("text", "")
        if not text:
            continue
        for match in encoded_markup.finditer(text):
            markup = base64.b64decode(match[1], validate=True).decode("utf-8")
            if len(markup) > 65536:
                raise ValueError("Kodierter Panorama-Hinweis überschreitet seinen begrenzten Originalbestand")
            document = attribution_document(page, markup)
            if not any("pano2vr" in value.casefold() for value in document["text"]):
                continue
            end = markup.lower().rfind("</div>") + 6 if "</div>" in markup.lower() else len(markup)
            tail = markup[end:].strip()
            if not re.fullmatch(r"[\s'\";]*", tail):
                raise ValueError("Originaler Panorama-Hinweis enthält weitere nicht zugeordnete Angaben nach seinem Container")
            document = attribution_document(page, markup[:end])
            paragraphs = [attribution_document(page, paragraph[0]) for paragraph in re.finditer(r"<p\b[^>]*>.*?</p\s*>", markup[:end], re.I | re.S)]
            if [value for paragraph in paragraphs for value in paragraph["text"]] != document["text"]:
                raise ValueError("Originaler Panorama-Hinweis enthält weitere nicht zugeordnete sichtbare Angaben")
            for control in document["interactive_elements"]:
                if control["tag"] == "a" and control["attributes"].get("href"):
                    panorama_address(page["url"], control["attributes"]["href"], False)
            for value in paragraphs:
                literal = " ".join(value["text"])
                if not literal and not value["links"]:
                    continue
                if not literal or len(literal) > 300 or len(value["links"]) > 16:
                    raise ValueError("Originaler Panorama-Hinweis benötigt begrenzten vollständigen Text und Linkziele")
                entry = {
                    "text": literal,
                    "links": [{"text": link["text"], "url": panorama_address(page["url"], link["url"], False)} for link in value["links"]],
                    "script_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "decoded_markup_sha256": hashlib.sha256(markup.encode()).hexdigest(),
                    "discarded_tail": tail,
                    "presentation": "Preserve the original paragraph and links; remove stray script punctuation after the closing container.",
                }
                if entry not in result:
                    result.append(entry)
                if len(result) > 16:
                    raise ValueError("Original-Panorama enthält zu viele unabhängige Herkunftshinweise")
    return result


def bound_panorama_player_information(source, page, tour):
    cache = {}
    for original in source.get("pages", []):
        for script in original.get("scripts", []):
            if not script.get("url") or not script.get("text"):
                continue
            url = script["url"]
            if url in cache and cache[url]["text"] != script["text"]:
                raise ValueError("Originaler Panorama-Hinweis besitzt widersprüchliche gemeinsame Skriptquellen")
            cache[url] = script
    information = panorama_player_information(page, cache)
    if "player_information" in tour and tour["player_information"] != information:
        raise ValueError("Gesicherter Panorama-Hinweis stimmt nicht mit seinem unveränderten Originalskript überein")
    return information


def panorama_information_links(information):
    links = {}
    for entry in information:
        for link in entry["links"]:
            links[(link["text"], link["url"])] = link
    if len(links) > 16:
        raise ValueError("Original-Panorama enthält zu viele unterschiedliche Herkunftsverweise")
    return list(links.values())
