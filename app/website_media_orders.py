import hashlib

from app.website_mapping_media import validate_media_assignment


def mapping_media_orders(source, catalogue, elements):
    items = {entry["id"]: entry for entry in catalogue["items"]}
    result = []
    for element in elements:
        work = element.get("media_work")
        validate_media_assignment(element, items[element["id"]], source)
        if not work:
            continue
        result.append(
            {
                "original_reference": element["id"],
                "source_urls": [work["source_url"]],
                "treatment": element["treatment"],
                "instruction": work["instruction"],
                "placements": element["placements"],
                "expected_result": work["expected_result"],
            }
        )
    return result


def media_tasks(orders, library, site):
    groups = {}
    for order in orders:
        matches = [
            entry for entry in library if not entry.get("prepared_from") and set(order["source_urls"]) & {entry["url"], *entry.get("source_urls", [])}
        ]
        if not matches:
            raise ValueError("Medienauftrag besitzt kein gesichertes Original: " + order["original_reference"])
        for entry in matches:
            content = (site / entry["path"]).read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            group = groups.setdefault(digest, {"id": digest[:24], "sha256": digest, "original": entry, "orders": []})
            if entry["path"] not in group.setdefault("original_paths", []):
                group["original_paths"].append(entry["path"])
            group["source_urls"] = sorted(set(group.get("source_urls", [])) | {entry["url"], *entry.get("source_urls", [])})
            if order not in group["orders"]:
                group["orders"].append(order)
    if len(groups) > 9:
        raise ValueError("Mapping enthält Verbesserungsaufträge für mehr als neun unterschiedliche Bilder; Auswahl im Mapping eingrenzen.")
    return list(groups.values())


def require_media_bindings(orders, bindings):
    expected = {order["original_reference"] for order in orders}
    bound = {order["original_reference"] for binding in bindings for order in binding["orders"] if binding.get("approved_path")}
    if missing := expected - bound:
        raise ValueError("Beauftragte Medien sind noch nicht vollständig freigegeben: " + ", ".join(sorted(missing)))
