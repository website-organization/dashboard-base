import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from urllib.parse import urljoin

from app.source_catalog_contract import catalog_controls, catalog_script_sha256
from app.source_document import SourceDocument
from app.source_function_inventory import control_requires_case
from app.source_http import SourceUnavailable, fetch_public
from app.source_scripts import script_origin, script_text


def catalog_response(url, control, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise SourceUnavailable("Einlesen der ursprünglichen Anwendungsfälle überschreitet seine Frist")
    request = f'<msg kat_id="{control["category"]}" lang="{control["language"]}"/>'
    final, content_type, content = fetch_public(
        url, maximum_bytes=256 * 1024, timeout=min(15, remaining), html_only=True, allow_gzip=True, catalog_request=request.encode()
    )
    return parsed_catalog_response(final, content_type, content)


def parsed_catalog_response(final, content_type, content):
    message = Message()
    message["Content-Type"] = content_type
    if message.get_content_type() != "text/html":
        raise SourceUnavailable("Nachgeladener Originalinhalt benötigt eine HTML-Antwort")
    parser = SourceDocument(final)
    try:
        parser.feed(script_text(content, message))
        parser.close()
    except (UnicodeError, LookupError, ValueError):
        raise SourceUnavailable("Nachgeladener Originalinhalt ist nicht vollständig lesbar") from None
    document = parser.document()
    elements = document["interactive_elements"]
    if document["forms"] or document["scripts"] or any(control_requires_case(element, index, elements) for index, element in enumerate(elements)):
        raise SourceUnavailable("Nachgeladene Produktantwort enthält weitere ungeklärte Originalfunktionen")
    return {
        "url": final,
        "response_sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "script_sha256": catalog_script_sha256,
        **{key: document[key] for key in ["text", "links", "media"]},
    }


def collect_catalog(page, deadline, scripts, cache, parallel=False):
    controls = catalog_controls(page)
    if not controls:
        return
    if len(controls) > 64 or len({control["id"] for control in controls}) != len(controls):
        raise SourceUnavailable("Ursprüngliche Anwendungsfälle sind zu umfangreich oder nicht eindeutig zugeordnet")
    supported = any(
        hashlib.sha256((entry.get("text") or scripts.get(entry.get("url"), {}).get("text") or "").encode()).hexdigest() == catalog_script_sha256
        for entry in page.get("scripts", [])
        if not entry.get("external")
    )
    if not supported:
        raise SourceUnavailable("Anwendungsfälle benötigen einen geprüften Vertrag ihrer nachgeladenen Originalinhalte")
    bases = [element["attributes"]["href"] for element in page["interactive_elements"] if element["tag"] == "base"]
    base = urljoin(page["url"], bases[0]) if bases else page["url"]
    url = urljoin(base, "anwendungen-produkte.asp")
    if script_origin(url) != script_origin(page["url"]):
        raise SourceUnavailable("Ursprüngliche Produktabfrage verlässt die freigegebene Website")
    keys = [(url, control["category"], control["language"]) for control in controls]
    pending = [(key, control) for key, control in zip(keys, controls, strict=True) if key not in cache]
    if len(cache) + len(pending) > 512:
        raise SourceUnavailable("Nachgeladene Originalzustände überschreiten ihre Gesamtgrenze")

    def read(entry):
        key, control = entry
        return key, catalog_response(url, control, deadline)

    if parallel:
        with ThreadPoolExecutor(max_workers=4) as executor:
            cache.update(executor.map(read, pending))
    else:
        cache.update(map(read, pending))
    page["catalog_states"] = [{**control, **cache[key]} for key, control in zip(keys, controls, strict=True)]
    for state in page["catalog_states"]:
        for entry in state["media"]:
            if entry["url"] not in {item["url"] for item in page["media"]}:
                page["media"].append({**entry, "initially_hidden": True})
