from urllib.parse import unquote, urldefrag, urlsplit


def generated_download_source(review, owner, element):
    attributes = element.get("attributes", {})
    address = attributes.get("href", "")
    target = urlsplit(address)
    if element.get("tag") != "a" or target.hostname != "website.invalid":
        return element
    path = unquote(target.path.lstrip("/"))
    records = [entry for entry in review.get("source_downloads", []) if entry["path"] == path]
    if not records:
        return element
    origins = {entry["url"] for entry in records}
    if len(origins) != 1:
        raise ValueError("Zusätzlicher Download benötigt eine eindeutige ursprüngliche Dateizuordnung")
    url = records[0]["url"]
    original = review["source"]["pages"][owner["source_page"]]
    controls = [entry for entry in original.get("interactive_elements", []) if urldefrag(entry.get("attributes", {}).get("href", ""))[0] == url]
    source = controls[0] if controls else {**element, "attributes": {**attributes, "href": url}}
    return {**source, "original_download_url": url, "generated_control": element}
