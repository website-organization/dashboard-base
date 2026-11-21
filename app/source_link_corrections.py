from urllib.parse import urlsplit


def original_link_corrections(source, page_index=None):
    first = source["pages"][0]
    home = urlsplit(first["url"])
    if home.scheme not in {"http", "https"} or home.path not in {"", "/"} or home.query or home.fragment:
        return []
    unavailable = {entry["url"]: entry["status"] for entry in source.get("unavailable_pages", []) if entry.get("status") in {404, 410}}
    existing = {address for page in source["pages"] for address in [page["url"], *page.get("aliases", [])]}
    result = []
    for index, page in enumerate(source["pages"]):
        if page_index is not None and index != page_index:
            continue
        for position, link in enumerate(page.get("links", [])):
            address = link["url"]
            if address not in unavailable or address in existing:
                continue
            parsed = urlsplit(address)
            if (parsed.scheme, parsed.netloc) != (home.scheme, home.netloc) or parsed.query or parsed.fragment:
                continue
            if parsed.path not in {"/undefined", "/undefined/", "/null", "/null/"} or link["text"].strip().casefold() != home.hostname:
                continue
            result.append(
                {
                    "policy": 1,
                    "source_page": index,
                    "link_index": position,
                    "url": address,
                    "target": first["url"],
                    "label": link["text"],
                    "original_status": unavailable[address],
                    "reason": "UNAVAILABLE_MALFORMED_HOME_LINK",
                }
            )
    return result
