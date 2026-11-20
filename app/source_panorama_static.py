import posixpath
import re
from html import escape
from urllib.parse import parse_qsl, urlsplit, urlunsplit

from app.source_function_inventory import inventory_digest
from app.source_panorama_references import panorama_address


def panorama_copyrights(source, catalogue):
    digest = inventory_digest(source)
    if catalogue["source_sha256"] != digest:
        raise ValueError("Statische Panorama-Informationen benötigen ihren eigenen aktuellen Originalbestand")
    pages = {}
    for index, page in enumerate(source["pages"]):
        if page.get("panoramas"):
            pages[str(index)] = [
                {"position": item["id"], "text": item["source"]}
                for item in catalogue["items"]
                if item["kind"] == "TEXT" and item["source"].lstrip().startswith("©") and any(origin["page"] == index for origin in item["origins"])
            ]
    return {"source_sha256": digest, "catalogue_sha256": inventory_digest(catalogue), "pages": pages}


def prepared_panorama_copyrights(review, page_index):
    if not review.get("original_catalogue"):
        return []
    value = review.get("panorama_static_information", {})
    if value.get("source_sha256") != inventory_digest(review["source"]) or value.get("catalogue_sha256") != review["original_catalogue"]["sha256"]:
        raise ValueError("Statische Panorama-Informationen gehören nicht zum aktuellen gesicherten Originalkatalog")
    entries = value.get("pages", {}).get(str(page_index))
    if not isinstance(entries, list) or len(entries) > 64:
        raise ValueError("Statische Panorama-Informationen benötigen vollständige eigene Originalpositionen")
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"position", "text"}
            or not isinstance(entry["position"], str)
            or not re.fullmatch(r"text-[a-f0-9]{64}", entry["position"])
            or not isinstance(entry["text"], str)
            or not entry["text"].lstrip().startswith("©")
            or len(entry["text"]) > 8192
        ):
            raise ValueError("Statische Panorama-Information besitzt keine begrenzte belegte Originalherkunft")
    return entries


def panorama_static_html(source, page, data, prefix):
    languages = {entry.get("language") for entry in source["pages"]} - {None, ""}
    language = page.get("language") or (next(iter(languages)) if len(languages) == 1 else "und")
    lines = [
        "<!doctype html>",
        '<html lang="' + escape(language, quote=True) + '">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>" + escape(data["information_label"]) + "</title>",
        "<style>",
        "body { margin: 1.5rem auto; padding: 0 1rem; max-width: 60rem; font: 1rem/1.6 system-ui; color: #10212b; }",
        "button, a { display: inline-block; min-height: 44px; max-width: 100%; padding: 8px 12px; box-sizing: border-box; font: inherit; }",
        "a, p { overflow-wrap: anywhere; } img { max-width: 100%; height: auto; }",
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        "<h1>" + escape(data["information_label"]) + "</h1>",
    ]
    for text in data["texts"]:
        if len(escape(text)) <= 120:
            lines.append("<p>" + escape(text) + "</p>")
        else:
            lines.extend(["<p>", *static_text_lines(text), "</p>"])
    for image in data["images"]:
        path = posixpath.relpath(image["path"], prefix)
        lines.extend(
            [
                '<img src="' + escape(path, quote=True) + '" alt="' + escape(image["label"], quote=True) + '"',
                'width="' + str(image["width"]) + '" height="' + str(image["height"]) + '">',
            ]
        )
    links = [{"text": entry["label"], "url": entry["url"]} for entry in data["navigation"] if entry["url"]]
    for link in [*links, *data["links"]]:
        address = panorama_address(page["url"], link["url"], False)
        lines.extend(static_link_lines(address, link["text"]))
    return "\n".join([*lines, "</main>", "</body>", "</html>", ""])


def static_link_lines(address, text):
    if len(escape(address, quote=True)) <= 120:
        return [
            "<p>",
            "<a",
            'href="' + escape(address, quote=True) + '"',
            'target="_blank" rel="noopener noreferrer">',
            *static_text_lines(text),
            "</a>",
            "</p>",
        ]
    parsed = urlsplit(address)
    action = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    fields = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    if not fields or len(escape(action, quote=True)) > 120 or any(len(escape(value, quote=True)) > 120 for field in fields for value in field):
        raise ValueError("Statische Originalnavigation lässt sich nicht unverändert innerhalb der Dateigrenzen darstellen")
    lines = ["<form", 'action="' + escape(action, quote=True) + '"', 'method="get" target="_blank" rel="noopener noreferrer">']
    for name, value in fields:
        lines.extend(['<input type="hidden"', 'name="' + escape(name, quote=True) + '"', 'value="' + escape(value, quote=True) + '">'])
    return [*lines, '<button type="submit">', *static_text_lines(text), "</button>", "</form>"]


def escaped_chunks(text):
    result, pending = [], ""
    for character in text:
        encoded = escape(character, quote=True)
        if pending and len(pending) + len(encoded) > 100:
            result.append(pending)
            pending = ""
        pending += encoded
    return [*result, pending]


def static_text_lines(text):
    chunks, lines = escaped_chunks(text), ["<span"]
    for index, chunk in enumerate(chunks):
        lines.append(">" + chunk + "</span")
        if index < len(chunks) - 1:
            lines.append("><span")
    return [*lines, ">"]
