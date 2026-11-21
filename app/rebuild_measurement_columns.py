import json
from itertools import groupby


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode())


def compact_column(values):
    if any(type(value) is not str for value in values):
        return values
    unique = list(dict.fromkeys(values))
    if len(unique) == len(values):
        return values
    indices = {value: index for index, value in enumerate(unique)}
    encoded = {"values": unique, "indices": [indices[value] for value in values]}
    return encoded if encoded_size(encoded) < encoded_size(values) else values


def restored_measurements(blocks):
    rows = []
    for block in blocks:
        fields = list(block)
        columns = []
        for field in fields:
            column = block[field]
            if isinstance(column, dict):
                column = [column["values"][index] for index in column["indices"]]
            columns.append(column)
        rows.extend(dict(zip(fields, cells, strict=True)) for cells in zip(*columns, strict=True))
    return rows


def compact_measurement_columns(asset):
    display = asset.get("original_display")
    placements = display.get("placements") if isinstance(display, dict) else None
    if not isinstance(placements, list) or len(placements) < 2 or "placement_columns" in display:
        return asset
    if any(not isinstance(row, dict) or type(row.get("page")) is not int for row in placements):
        return asset
    blocks = []
    for fields, rows in groupby(placements, key=lambda row: tuple(sorted(row))):
        group = list(rows)
        blocks.append({field: compact_column([row[field] for row in group]) for field in fields})
    if encoded_size({"placement_columns": blocks}) >= encoded_size({"placements": placements}):
        return asset
    if restored_measurements(blocks) != placements:
        raise ValueError("Messspalten müssen alle Originalpositionen, Zustände und Maße vollständig in ursprünglicher Reihenfolge erhalten")
    metadata = {key: value for key, value in display.items() if key != "placements"}
    return {**asset, "original_display": {**metadata, "placement_columns": blocks}}
