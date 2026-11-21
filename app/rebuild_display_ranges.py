import json
from itertools import groupby


def compact_original_display(asset):
    display = asset.get("original_display")
    placements = display.get("placements") if isinstance(display, dict) else None
    if not isinstance(placements, list) or len(placements) < 2 or "placement_page_ranges" in display:
        return asset
    if any(not isinstance(row, dict) or type(row.get("page")) is not int for row in placements):
        return asset
    ranges = []
    for page, rows in groupby(placements, key=lambda row: row["page"]):
        measurements = [{key: value for key, value in row.items() if key != "page"} for row in rows]
        if ranges and page == ranges[-1]["last_page"] + 1 and measurements == ranges[-1]["measurements"]:
            ranges[-1]["last_page"] = page
        else:
            ranges.append({"first_page": page, "last_page": page, "measurements": measurements})
    if len(json.dumps(ranges)) >= len(json.dumps(placements)):
        return asset
    restored = [
        {"page": page, **measurement}
        for entry in ranges
        for page in range(entry["first_page"], entry["last_page"] + 1)
        for measurement in entry["measurements"]
    ]
    if restored != placements:
        raise ValueError("Seitenbereiche der Bildmessung müssen jede Originalposition in ursprünglicher Reihenfolge erhalten")
    packed = {key: value for key, value in display.items() if key != "placements"}
    return {**asset, "original_display": {**packed, "placement_page_ranges": ranges}}


def compact_display_materials(materials, media_key="media"):
    if not isinstance(materials.get(media_key), list):
        return materials
    media = [compact_original_display(asset) for asset in materials[media_key]]
    if all(original is packed for original, packed in zip(materials[media_key], media, strict=True)):
        return materials
    return {
        **materials,
        media_key: media,
        "placement_page_ranges_format": "For each page from first_page through last_page inclusive, apply every measurement in order. "
        "Each measurement preserves its own original position, viewport and displayed size.",
    }
