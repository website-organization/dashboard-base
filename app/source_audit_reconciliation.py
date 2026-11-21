from collections import Counter
from urllib.parse import quote, urldefrag, urljoin, urlsplit

from app.source_audit_requests import original_audit_requests
from app.source_function_inventory import inventory_digest
from app.source_text_normalization import normalized_text


def original_address(value, base):
    return quote(urldefrag(urljoin(base, value))[0], safe=":/?[]@!$&'()*+,;=%")


def observed_anchor_targets(document):
    anchors = [
        (index, entry)
        for index, entry in enumerate(document["controls"])
        if isinstance(entry, dict) and entry.get("tag") == "a" and isinstance(entry.get("attributes"), dict) and "href" in entry["attributes"]
    ]
    links = document["links"]
    if len(anchors) != len(links) or any(anchor.get("text") != link["text"] for (_, anchor), link in zip(anchors, links, strict=True)):
        return {}
    return {index: link["url"] for (index, _), link in zip(anchors, links, strict=True) if urlsplit(link["url"]).scheme in {"http", "https"}}


def control_signature(element, base, observed_href=None):
    names = {"id", "name", "type", "href", "src", "action", "method", "role", "controls", "data"}
    attributes = {key: value for key, value in element["attributes"].items() if key in names or key.startswith(("on", "aria-"))}
    for name in {"href", "src", "action", "data"} & set(attributes):
        value = observed_href if name == "href" and observed_href is not None else attributes[name]
        parsed = urlsplit(urljoin(base, value))
        if parsed.scheme in {"http", "https"} and parsed.netloc and not parsed.path:
            parsed = parsed._replace(path="/")
        attributes[name] = quote(parsed.geturl(), safe=":/?#[]@!$&'()*+,;=%")
    return inventory_digest({"tag": element["tag"], "attributes": attributes})


def reconcile_original_view(page, view):
    document = view["document"]
    fields = {"title", "language", "texts", "links", "media", "controls", "frames"}
    if not isinstance(document, dict) or set(document) != fields:
        raise ValueError("Originalbrowser benötigt ein vollständiges gerendertes Dokument")
    for name, limit in [("texts", 8192), ("links", 2048), ("media", 2048), ("controls", 2048), ("frames", 32)]:
        if not isinstance(document[name], list) or len(document[name]) > limit:
            raise ValueError("Gerenderter Originalbestand überschreitet seine begrenzte Elementmenge")
    strings = [document["title"], document["language"], *document["texts"], *document["frames"]]
    if any(not isinstance(value, str) or len(value) > 8192 for value in strings):
        raise ValueError("Gerenderter Originalbestand benötigt begrenzte Textwerte")
    findings = []

    def finding(kind, value):
        if len(findings) >= 4096:
            raise ValueError("Originalabgleich enthält zu viele ungeklärte Befunde")
        findings.append({"id": "finding-" + inventory_digest({"kind": kind, "value": value}), "kind": kind, "value": value})

    original_text = normalized_text(" ".join(page["text"]))
    rendered_text = normalized_text(" ".join(document["texts"]))
    for value in page["text"]:
        if normalized_text(value) not in rendered_text:
            finding("CAPTURED_TEXT_NOT_RENDERED", value)
    for value in document["texts"]:
        if normalized_text(value) not in original_text:
            finding("RENDERED_TEXT_NOT_CAPTURED", value)
    if normalized_text(document["title"]) != normalized_text(page.get("title", "")):
        finding("TITLE_DIFFERS", document["title"])
    language = document["language"].casefold().replace("gb", "en")
    if page.get("language") and language != page["language"].casefold():
        finding("LANGUAGE_DIFFERS", document["language"])
    expected_links = {original_address(entry["url"], page["url"]) for entry in page["links"]}
    actual_links = set()
    for entry in document["links"]:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"url", "text"}
            or any(not isinstance(value, str) or len(value) > 8192 for value in entry.values())
        ):
            raise ValueError("Originalbrowser benötigt begrenzte tatsächliche Links")
        if urlsplit(entry["url"]).scheme in {"https", "http", "mailto", "tel"}:
            actual_links.add(original_address(entry["url"], page["url"]))
    for address in sorted(actual_links - expected_links):
        finding("RENDERED_LINK_NOT_CAPTURED", address)
    for address in sorted(expected_links - actual_links):
        finding("CAPTURED_LINK_NOT_RENDERED", address)
    expected_controls = Counter(control_signature(entry, page["url"]) for entry in page.get("interactive_elements", []))
    targets = observed_anchor_targets(document)
    for index, entry in enumerate(document["controls"]):
        if not isinstance(entry, dict) or set(entry) != {"tag", "attributes", "text"} or not isinstance(entry["attributes"], dict):
            raise ValueError("Originalbrowser benötigt vollständige tatsächliche Bedienelemente")
        if len(entry["attributes"]) > 128 or any(not isinstance(value, str) or len(value) > 8192 for value in entry["attributes"].values()):
            raise ValueError("Gerendertes Originalbedienelement überschreitet seine Attributgrenzen")
        signature = control_signature(entry, page["url"], targets.get(index))
        if expected_controls[signature]:
            expected_controls[signature] -= 1
        else:
            finding("RENDERED_CONTROL_NOT_CAPTURED", entry)
    if not isinstance(view["errors"], list):
        raise ValueError("Originalbrowser benötigt begrenzte tatsächliche Ressourcenbefunde")
    for request in original_audit_requests(view["requests"]):
        if request["status"] != "ARCHIVED":
            finding("RESOURCE_" + request["status"], request)
    for error in view["errors"]:
        if not isinstance(error, str) or not error.startswith("ORIGINAL_") or len(error) > 500:
            raise ValueError("Originalbrowser meldet keinen begrenzten Ausführungsbefund")
        finding("RENDER_ERROR", error)
    for unavailable in view.get("lightbox", {}).get("unavailable", []):
        finding("ORIGINAL_CONTROL_EMPTY", unavailable)
    return findings
