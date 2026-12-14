from urllib.parse import urldefrag, urljoin, urlsplit


def embedded_document_addresses(page):
    addresses = []
    for entry in page.get("interactive_elements", []):
        if entry.get("tag") not in {"frame", "iframe", "object", "embed"}:
            continue
        attributes = entry.get("attributes", {})
        value = attributes.get("data" if entry["tag"] == "object" else "src")
        if not isinstance(value, str) or not value or len(value) > 4096 or any(ord(character) < 33 for character in value):
            continue
        try:
            address = urldefrag(urljoin(page["url"], value))[0]
            parsed, origin = urlsplit(address), urlsplit(page["url"])
            if parsed.scheme not in {"http", "https"} or parsed.username is not None or parsed.password is not None:
                continue
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            source_port = origin.port or (443 if origin.scheme == "https" else 80)
            if (parsed.scheme, parsed.hostname, port) != (origin.scheme, origin.hostname, source_port):
                continue
        except ValueError:
            continue
        if address not in addresses:
            addresses.append(address)
    return addresses


def missing_embedded_documents(source, routes):
    unavailable = {entry["url"] for entry in source.get("unavailable_pages", [])}
    return [
        {"source_page": index, "url": address}
        for index, page in enumerate(source["pages"])
        for address in embedded_document_addresses(page)
        if address not in routes and address not in unavailable
    ]
