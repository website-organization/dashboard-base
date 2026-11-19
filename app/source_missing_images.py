from app.media_missing_image import valid_missing_image_response
from app.media_process import MediaUnavailable
from app.source_function_inventory import inventory_digest


def empty_image_fallback(source, url):
    mentions = [entry for page in source["pages"] for entry in page.get("media", []) if entry["url"] == url]
    return bool(mentions) and all(
        entry.get("kind") == "img" and entry.get("alt") == "" and entry.get("empty_failed_fallback") is True for entry in mentions
    )


def missing_image_urls(state):
    records = state.get("source_image_unavailable", {})
    if not isinstance(records, dict):
        raise MediaUnavailable("Original-Bildausfälle besitzen keinen gültigen Nachweis")
    if not records:
        return set()
    source = state["source"]
    digest = inventory_digest(source)
    for url, record in records.items():
        if not isinstance(record, dict) or record.get("source_sha256") != digest:
            raise MediaUnavailable("Original-Bildausfall gehört nicht zur unveränderten Quelle")
        response = {key: value for key, value in record.items() if key != "source_sha256"}
        if not valid_missing_image_response(response) or response["final_url"] != url or not empty_image_fallback(source, url):
            raise MediaUnavailable("Original-Bildausfall besitzt keinen leeren inaktiven Originalplatzhalter")
    return set(records)


def save_missing_image(progress, url, response):
    records = {**progress.state.get("source_image_unavailable", {}), url: {**response, "source_sha256": inventory_digest(progress.state["source"])}}
    missing_image_urls({**progress.state, "source_image_unavailable": records})
    progress.save(progress.state["stage"], source_image_unavailable=records)


def source_image_requests(state, urls, required, original, recoveries):
    retained = set(original) | missing_image_urls(state)
    return [(url, url not in required, recoveries.get(url), empty_image_fallback(state["source"], url)) for url in urls if url not in retained]
