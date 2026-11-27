from urllib.parse import parse_qsl, urlsplit, urlunsplit


def source_navigation_form_hints(page):
    result = []
    for link in page.get("links", []):
        parsed = urlsplit(link["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.query or parsed.fragment:
            continue
        result.append(
            {
                "url": link["url"],
                "action": urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", "")),
                "method": "get",
                "ordered_hidden_fields": [{"name": name, "value": value} for name, value in parse_qsl(parsed.query, keep_blank_values=True)],
                "label": link["text"],
            }
        )
    return result
