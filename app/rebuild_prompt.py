import json

from app.source_function_inventory import inventory_digest


def original_value_index(items):
    index = {}

    def visit(identifier, value, path):
        if not isinstance(value, (dict, list, str)) or isinstance(value, str) and len(value) < 128:
            return
        if len(json.dumps(value, ensure_ascii=True).encode()) >= 128:
            index.setdefault(inventory_digest(value), {"position": identifier, "path": path})
        if isinstance(value, dict):
            for key, child in value.items():
                visit(identifier, child, [*path, key])
        elif isinstance(value, list):
            for key, child in enumerate(value):
                visit(identifier, child, [*path, key])

    for item in items.values():
        visit(item["id"], item["source"], [])
    return index


def encoded_original_value(value, index):
    if not isinstance(value, (dict, list, str)) or isinstance(value, str) and len(value) < 128:
        return {"literal": value}
    reference = index.get(inventory_digest(value))
    if reference:
        return {"original": reference}
    if isinstance(value, dict):
        return {"object": {key: encoded_original_value(child, index) for key, child in value.items()}}
    if isinstance(value, list):
        return {"array": [encoded_original_value(child, index) for child in value]}
    return {"literal": value}


def decoded_original_value(value, items):
    if set(value) == {"original"}:
        reference = value["original"]
        source = items[reference["position"]]["source"]
        for key in reference["path"]:
            source = source[key]
        return source
    if set(value) == {"object"}:
        return {key: decoded_original_value(child, items) for key, child in value["object"].items()}
    if set(value) == {"array"}:
        return [decoded_original_value(child, items) for child in value["array"]]
    if set(value) == {"literal"}:
        return value["literal"]
    raise ValueError("Originalfunktions-Eingabe enthält eine unbekannte verlustfreie Referenzart")


def compact_rebuild_context(context):
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    index = original_value_index(items)
    capabilities = []
    for capability in context["capabilities"]:
        original = capability["source"]
        encoded = encoded_original_value(original, index)
        if decoded_original_value(encoded, items) != original:
            raise ValueError("Verlustfreie Originalfunktions-Eingabe stimmt nicht mit ihrem vollständigen Ursprungswert überein")
        if len(json.dumps(encoded)) < len(json.dumps(original)):
            capabilities.append({**{key: value for key, value in capability.items() if key != "source"}, "source_tree": encoded})
        else:
            capabilities.append(capability)
    return {**context, "capabilities": capabilities}
