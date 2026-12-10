from collections import Counter
from urllib.parse import quote, urldefrag, urljoin, urlsplit

from app.source_function_inventory import inventory_digest
from app.source_text_normalization import normalized_text
from app.source_view_observations import collect_original_view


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
    observations = collect_original_view(page, view)
    document = view["document"]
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
        if urlsplit(entry["url"]).scheme in {"https", "http", "mailto", "tel"}:
            actual_links.add(original_address(entry["url"], page["url"]))
    for address in sorted(actual_links - expected_links):
        finding("RENDERED_LINK_NOT_CAPTURED", address)
    for address in sorted(expected_links - actual_links):
        finding("CAPTURED_LINK_NOT_RENDERED", address)
    expected_controls = Counter(control_signature(entry, page["url"]) for entry in page.get("interactive_elements", []))
    targets = observed_anchor_targets(document)
    for index, entry in enumerate(document["controls"]):
        signature = control_signature(entry, page["url"], targets.get(index))
        if expected_controls[signature]:
            expected_controls[signature] -= 1
        else:
            finding("RENDERED_CONTROL_NOT_CAPTURED", entry)
    findings.extend(observations)
    return findings
