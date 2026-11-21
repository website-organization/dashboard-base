import json


def catalog_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def restored_catalog_results(group):
    results = group["catalog_results"]
    items = []
    for item in group["items"]:
        source = item["source"]
        index = source["catalog_result_index"]
        if type(index) is not int or not 0 <= index < len(results) or "texts" in source or "links" in source:
            raise ValueError("Original-Katalogansicht besitzt keine eindeutige Ergebniszuordnung")
        restored = {key: value for key, value in source.items() if key != "catalog_result_index"}
        items.append({**item, "source": {**restored, **results[index]}})
    return {**{key: value for key, value in group.items() if key != "catalog_results"}, "items": items}


def compact_catalog_results(group):
    if group.get("kind") != "CATALOG_VIEW" or "catalog_results" in group:
        return group
    items, results, indices = [], [], {}
    for item in group["items"]:
        source = item["source"]
        if "catalog_result_index" in source or not all(isinstance(source.get(key), list) for key in ("texts", "links")):
            return group
        result = {key: source[key] for key in ("texts", "links")}
        encoded = catalog_bytes(result)
        if encoded not in indices:
            indices[encoded] = len(results)
            results.append(result)
        remaining = {key: value for key, value in source.items() if key not in result}
        items.append({**item, "source": {**remaining, "catalog_result_index": indices[encoded]}})
    if len(results) == len(items):
        return group
    packed = {**group, "items": items, "catalog_results": results}
    if len(catalog_bytes(packed)) >= len(catalog_bytes(group)):
        return group
    if restored_catalog_results(packed) != group:
        raise ValueError("Verdichtete Katalogansichten müssen jeden Originaltext, Link und Herkunftsbeleg erhalten")
    return packed
