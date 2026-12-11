import hashlib

from app.website_design_media_orders import design_media_orders
from app.website_design_media_preservation import preserve_design_media
from app.website_mapping_media import archived_image_aliases, validate_media_assignment
from app.website_media_sources import media_order_sources


def mapping_media_orders(source, catalogue, elements, design=None):
    preserve_design_media(design, elements, catalogue, source)
    items = {entry["id"]: entry for entry in catalogue["items"]}
    result = design_media_orders(design, elements, catalogue, source)
    aliases = archived_image_aliases(catalogue)
    shared = {}
    for element in elements:
        shared.setdefault(element.get("shared_image_reference", element["id"]), []).append(element["id"])
    for element in elements:
        work = element.get("media_work")
        validate_media_assignment(element, items[element["id"]], source, aliases)
        reference = element.get("shared_image_reference", element["id"])
        if not work or reference != element["id"]:
            continue
        result.append(
            {
                "original_reference": element["id"],
                "original_references": shared[reference],
                "source_urls": [work["source_url"]],
                "treatment": element["treatment"],
                "action": work["action"],
                "instruction": work["instruction"],
                "placements": element["placements"],
                "expected_result": work["expected_result"],
            }
        )
    if design and design.get("favicon"):
        result.append(
            {
                "original_reference": "favicon",
                "source_urls": [],
                "action": "CREATE",
                "instruction": design["favicon"],
                "placements": [],
                "expected_result": "Passendes quadratisches Favicon als PNG",
                "treatment": "REPLACE",
            }
        )
    return result


def media_tasks(orders, library, site):
    groups = {}
    for order in orders:
        if order.get("action") == "CREATE" and order["original_reference"] == "favicon":
            digest = hashlib.sha256(order["instruction"].encode()).hexdigest()
            groups["favicon"] = {
                "id": digest[:24],
                "sha256": None,
                "original": {"path": "", "url": ""},
                "orders": [order],
                "original_paths": [""],
                "source_urls": [],
            }
            continue
        master, matches = media_order_sources(order, library)
        if master is None or not (site / master["path"]).is_file():
            digest = hashlib.sha256(order["original_reference"].encode()).hexdigest()
            groups["missing:" + digest] = {
                "id": digest[:24],
                "original": {"path": "", "url": order["source_urls"][0]},
                "orders": [order],
                "original_paths": [],
                "source_urls": order["source_urls"],
                "skip_reason": "Originaldatei nicht verfügbar",
            }
            continue
        content = (site / master["path"]).read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        master = {**master, "sha256": digest}
        matches = [
            {**entry, "sha256": hashlib.sha256((site / entry["path"]).read_bytes()).hexdigest()}
            for entry in matches
            if (site / entry["path"]).is_file()
        ]
        group = groups.setdefault(digest, {"id": digest[:24], "sha256": digest, "original": master, "orders": [], "derivatives": []})
        for entry in [master, *matches]:
            entry = {**entry, "sha256": hashlib.sha256((site / entry["path"]).read_bytes()).hexdigest()}
            if entry["path"] not in group.setdefault("original_paths", []):
                group["original_paths"].append(entry["path"])
            if entry["sha256"] != master["sha256"] and entry not in group["derivatives"]:
                group["derivatives"].append(entry)
            group["source_urls"] = sorted(set(group.get("source_urls", [])) | {entry["url"], *entry.get("source_urls", [])})
        if order not in group["orders"]:
            derived = all(entry["sha256"] != master["sha256"] for entry in matches)
            group["orders"].append({**order, **({"derive_from": master["url"]} if derived else {})})
    enhanced = [
        group
        for group in groups.values()
        if not group.get("skip_reason") and any(order.get("action", "ENHANCE") == "ENHANCE" for order in group["orders"])
    ]
    enhanced.sort(key=lambda group: min(order.get("priority", 1000) for order in group["orders"]))
    for group in enhanced[10:]:
        group["skip_reason"] = "Zehnerkontingent ausgeschöpft; Original unverändert verwenden"
    return list(groups.values())


def require_media_bindings(orders, bindings):
    expected = {order["original_reference"] for order in orders}
    bound = {
        order["original_reference"]
        for binding in bindings
        for order in binding["orders"]
        if binding.get("approved_path") or binding.get("status") in {"ORIGINAL", "UNAVAILABLE"}
    }
    if missing := expected - bound:
        raise ValueError("Beauftragte Medien sind noch nicht vollständig freigegeben: " + ", ".join(sorted(missing)))
