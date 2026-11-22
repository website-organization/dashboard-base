from copy import deepcopy

from app.source_navigation_title import bind_navigation_title, navigation_title_binding
from app.source_text_normalization import normalized_text


def ordered_delivery_text_positions(original, projected, page_index, items, projection):
    originals = original["text"]
    additions = projection["pages"][str(page_index)]["text"]
    if projected["text"][: len(originals)] != originals or len(projected["text"]) != len(originals) + len(additions):
        raise ValueError("Textaufteilung benötigt die unveränderte ursprüngliche und gerenderte Reihenfolge")
    texts = {entry["id"]: entry for entry in items if entry["kind"] == "TEXT"}
    source_positions = {}
    for entry in texts.values():
        for origin in entry["origins"]:
            if origin.get("page") == page_index and origin.get("collection") == "source" and origin.get("field") == "text":
                position = origin["position"]
                if position in source_positions and source_positions[position]["id"] != entry["id"]:
                    raise ValueError("Textaufteilung besitzt widersprüchliche Originalpositionen")
                source_positions[position] = entry
    result = []
    for index, value in enumerate(projected["text"]):
        entry = source_positions.get(index) if index < len(originals) else texts.get(additions[index - len(originals)])
        if entry is None or entry["source"] != value:
            raise ValueError("Textaufteilung enthält einen unbelegten oder anders angeordneten Originaltext")
        if index < len(originals):
            origins = [
                origin
                for origin in entry["origins"]
                if origin.get("page") == page_index
                and origin.get("collection") == "source"
                and origin.get("field") == "text"
                and origin.get("position") == index
            ]
        else:
            origins = [
                origin
                for origin in entry["origins"]
                if origin.get("page") == page_index and origin.get("collection") == "rendered" and origin.get("field") == "texts"
            ]
        if not origins:
            raise ValueError("Textaufteilung enthält einen unbelegten oder anders angeordneten Originaltext")
        result.append(
            {"index": index, "reference": f"{{{{text:{page_index}:{index}}}}}", "original_position": entry["id"], "origins": deepcopy(origins)}
        )
    return result


def delivery_text_position_coverage(projected, positions, items):
    values = [normalized_text(value) for value in projected["text"]]
    if len(positions) != len(values) or [entry["index"] for entry in positions] != list(range(len(values))):
        raise ValueError("Textabdeckung benötigt ihre vollständige geordnete Referenzliste")
    joined, intervals, cursor = " ".join(values), [], 0
    for value in values:
        intervals.append((cursor, cursor + len(value)))
        cursor += len(value) + 1
    result = []
    for item in items:
        if item["kind"] != "TEXT":
            continue
        indices = [entry["index"] for entry in positions if entry["original_position"] == item["id"]]
        if indices:
            result.append({"original_position": item["id"], "text_indices": indices, "kind": "EXACT_REFERENCE"})
            continue
        value = normalized_text(item["source"])
        start = joined.find(value) if value else -1
        if start < 0:
            raise ValueError("Textabdeckung enthält einen Originaltext ohne gebundene Quellreferenz")
        end = start + len(value)
        indices = [index for index, (first, last) in enumerate(intervals) if first < end and last > start]
        result.append({"original_position": item["id"], "text_indices": indices, "kind": "CONTAINED_TEXT", "normalized_range": [start, end]})
    return result


def bind_delivery_text_positions(delivery, original_source, projected_source, positions, projection, interactions=()):
    result = []
    for entry in delivery:
        index = entry["source_page"]
        page = projected_source["pages"][index]
        ordered = ordered_delivery_text_positions(original_source["pages"][index], page, index, positions[index], projection)
        coverage = delivery_text_position_coverage(page, ordered, positions[index])
        bind_navigation_title(coverage, positions[index], navigation_title_binding(interactions, index))
        result.append({**entry, "ordered_positions": ordered, "position_coverage": coverage})
    return result
