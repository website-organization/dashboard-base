from app.media_missing_image import missing_image_body


def missing_image_decisions(page, items, responses):
    if not responses:
        return []
    urls = {entry["url"] for entry in page.get("media", [])} & responses.keys()
    decisions = []
    for url in sorted(urls):
        response = responses[url]
        matched = [item for item in items if item["kind"] in {"MEDIA", "RENDERED_MEDIA", "RESOURCE"} and item["source"].get("url") == url]
        media = [item for item in matched if item["kind"] == "MEDIA"]
        if not media or any(item["source"].get("empty_failed_fallback") is not True or item["source"].get("alt") != "" for item in media):
            continue
        rendered = [item for item in matched if item["kind"] == "RENDERED_MEDIA"]
        if {origin.get("width") for item in rendered for origin in item["origins"]} != {390, 1440}:
            continue
        if any(
            item["source"].get("alt") != ""
            or any(type(item["source"].get(k)) is not int or item["source"][k] != 0 for k in ("width", "height", "natural_width", "natural_height"))
            for item in rendered
        ):
            continue
        resources = [item for item in matched if item["kind"] == "RESOURCE"]
        if not resources or any(not same_error_response(item["source"].get("response", {}), response) for item in resources):
            continue
        decisions.append(
            {
                "url": url,
                "response_text": missing_image_body.decode("ascii"),
                "response_sha256": response["sha256"],
                "resource_positions": [item["id"] for item in resources],
                "empty_positions": [item["id"] for item in [*media, *rendered]],
                "decision": "Leeren inaktiven Bildplatzhalter als Originaldefekt dokumentieren und in der Vorschau auslassen.",
                "acceptance": "Alle übrigen Bilder, Beschriftungen und Bedienziele einschließlich der benachbarten Downloads erhalten.",
            }
        )
    return decisions


def same_error_response(archived, response):
    return (
        archived.get("status") == "CAPTURED"
        and archived.get("content_type", "").partition(";")[0].strip().lower() == response["content_type"]
        and all(archived.get(key) == response[key] for key in ["sha256", "bytes", "final_url"])
    )
