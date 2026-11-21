import json
from itertools import groupby

from app.rebuild_measurement_columns import compact_measurement_columns, encoded_size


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


def formatted_media(media_key, media):
    result = {media_key: media}
    formats = {key for asset in media if isinstance(display := asset.get("original_display"), dict) for key in display}
    if "placement_page_ranges" in formats:
        result["placement_page_ranges_format"] = (
            "For each page from first_page through last_page inclusive, apply every measurement in order. "
            "Each measurement preserves its own original position, viewport and displayed size."
        )
    if "placement_columns" in formats:
        result["placement_columns_format"] = (
            "Read the blocks in order. Within each block the same index in each named column belongs to one original measurement. "
            "For dictionary columns read values[indices[row]]. Preserve every page, viewport, state, position and pixel dimension."
        )
    return result


def compact_display_materials(materials, media_key="media"):
    original = materials.get(media_key)
    if not isinstance(original, list) or not original:
        return materials
    ranges = [compact_original_display(asset) for asset in original]
    mixed = []
    for asset, ranged in zip(original, ranges, strict=True):
        columns = compact_measurement_columns(asset)
        if ranged is asset or columns is not asset and encoded_size(columns) < encoded_size(ranged):
            mixed.append(columns)
        else:
            mixed.append(ranged)
    options = [{media_key: original}]
    if any(first is not second for first, second in zip(original, ranges, strict=True)):
        options.append(formatted_media(media_key, ranges))
    if any(first is not second for first, second in zip(ranges, mixed, strict=True)):
        options.append(formatted_media(media_key, mixed))
    if len(options) == 1:
        return materials
    smallest = min(options, key=encoded_size)
    return materials if smallest is options[0] else {**materials, **smallest}
