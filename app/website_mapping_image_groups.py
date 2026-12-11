from copy import deepcopy

from app.website_mapping_media import image_source_urls


def group_identical_images(catalogue, source, aliases):
    groups, items = {}, []
    for item in catalogue["items"]:
        addresses = image_source_urls(item, source, aliases)
        families = {tuple(aliases[url]) for url in addresses if url in aliases}
        eligible = item["kind"] in {"MEDIA", "RENDERED_MEDIA"} or (
            item["kind"] == "ELEMENT" and isinstance(item["source"], dict) and item["source"].get("tag") in {"img", "source"}
        )
        key = next(iter(families)) if eligible and len(families) == 1 and all(url in aliases for url in addresses) else None
        if key is None:
            items.append(item)
            continue
        if key not in groups:
            groups[key] = []
            items.append(item)
        groups[key].append(item)
    members = {group[0]["id"]: group for group in groups.values() if len(group) > 1}
    bundled = []
    for item in items:
        group = members.get(item["id"])
        if not group:
            bundled.append(item)
            continue
        origins, positions = [], []
        for entry in group:
            for origin in entry.get("origins", []):
                if origin not in origins:
                    origins.append(origin)
            for position in entry.get("design_image_positions", []):
                if position not in positions:
                    positions.append(position)
        bundled.append({**item, "origins": origins, "design_image_positions": positions, "byte_identical_positions": group})
    return {**catalogue, "items": bundled}, members


def expand_image_decisions(known, members):
    result = deepcopy(known)
    for identifier, group in members.items():
        decision = result[identifier]
        for item in group:
            result[item["id"]] = {**deepcopy(decision), "id": item["id"], "shared_image_reference": identifier}
    return result
