from copy import deepcopy

from app.source_function_inventory import inventory_digest

metadata_kinds = {"ARCHIVE_INTEGRITY", "INTERACTION_COVERAGE"}
volatile_fields = {"checked_at", "captured_at"}


def substantive(value):
    if isinstance(value, dict):
        return {key: substantive(item) for key, item in value.items() if key not in volatile_fields}
    if isinstance(value, list):
        return [substantive(item) for item in value]
    return value


def logical_position(item):
    source = item["source"]
    if isinstance(source, dict) and source.get("url"):
        return inventory_digest({"kind": item["kind"], "url": source["url"]})
    origins = [{key: value for key, value in origin.items() if key != "references"} for origin in item["origins"]]
    return inventory_digest({"kind": item["kind"], "origins": origins})


def position_delta(previous, current):
    remaining = {item["id"]: item for item in current}
    bindings, changed, removed = {}, [], []
    for item in previous:
        if item["id"] in remaining:
            remaining.pop(item["id"])
            continue
        matches = [value for value in remaining.values() if value["kind"] == item["kind"] and logical_position(value) == logical_position(item)]
        if len(matches) != 1:
            removed.append(item)
            continue
        replacement = matches[0]
        bindings[item["id"]] = replacement["id"]
        remaining.pop(replacement["id"])
        if item["kind"] not in metadata_kinds and substantive(item["source"]) != substantive(replacement["source"]):
            changed.append({"previous": item, "current": replacement})
    delta = {
        "added": [item for item in remaining.values() if item["kind"] not in metadata_kinds],
        "removed": [item for item in removed if item["kind"] not in metadata_kinds],
        "changed": changed,
    }
    return bindings, delta


def rebind_plan(value, bindings):
    if isinstance(value, dict):
        return {key: rebind_plan(item, bindings) for key, item in value.items()}
    if isinstance(value, list):
        return [rebind_plan(item, bindings) for item in value]
    if isinstance(value, str):
        for previous, current in bindings.items():
            value = value.replace(previous, current)
    return deepcopy(value)
