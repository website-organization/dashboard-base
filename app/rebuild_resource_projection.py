from collections import Counter, defaultdict

from app.rebuild_measurement_columns import compact_column, encoded_size, restored_measurements
from app.source_function_inventory import inventory_digest

resource_format = (
    "RESOURCE: resource_row enthält resource_id, Original-URL, Index in response_formats und danach alle values in Feldreihenfolge. "
    "Die vollständige source.response besteht aus constant, den url_fields mit der Original-URL und diesen values. "
    "origin_set ist ein Index in origin_sets derselben Gruppe und ersetzt unverändert origin_rows. "
    "Dies gilt auch für Verweise auf source innerhalb von source_tree. Fehlgeschlagene Antworten und Umleitungen gehören zum Original."
)


def restored_resource_group(group):
    formats = group["response_formats"]
    origins = group["origin_sets"]
    items = []
    for entry in group["items"]:
        resource_id, url, number, *values = entry["resource_row"]
        template = formats[number]
        response = {**template["constant"], **dict.fromkeys(template["url_fields"], url), **dict(zip(template["values"], values, strict=True))}
        item = {key: value for key, value in entry.items() if key not in {"resource_row", "origin_set"}}
        item["source"] = {"resource_id": resource_id, "url": url, "response": response}
        if "origin_set" in entry:
            item["origin_rows"] = origins[entry["origin_set"]]
        items.append(item)
    return {**{key: value for key, value in group.items() if key not in {"response_formats", "origin_sets", "resource_format"}}, "items": items}


def compact_resource_group(group):
    items = group["items"]
    if group["kind"] != "RESOURCE" or len(items) < 16 or {"response_formats", "origin_sets", "resource_format"} & group.keys():
        return group
    shapes = defaultdict(list)
    origins = {}
    origin_keys = []
    for index, item in enumerate(items):
        source = item.get("source")
        if not isinstance(source, dict) or set(source) != {"resource_id", "url", "response"} or {"resource_row", "origin_set"} & item.keys():
            return group
        response = source["response"]
        if not isinstance(response, dict) or not isinstance(source["url"], str):
            return group
        aliases = tuple(key for key in ("url", "final_url") if response.get(key) == source["url"])
        shapes[tuple(sorted(response.keys() - set(aliases))), aliases].append(index)
        origin = item.get("origin_rows")
        key = inventory_digest(origin) if isinstance(origin, list) and encoded_size(origin) > 40 else None
        origin_keys.append(key)
        if key is not None:
            origins[key] = origin
    counts = Counter(origin_keys)
    shared = {key: index for index, key in enumerate(key for key in origins if counts[key] > 1)}
    formats, entries = [], list(items)
    for (fields, aliases), indices in shapes.items():
        first = items[indices[0]]["source"]["response"]
        constants = {key: first[key] for key in fields if all(items[i]["source"]["response"][key] == first[key] for i in indices)}
        columns = [key for key in fields if key not in constants]
        number = len(formats)
        formats.append({"constant": constants, "url_fields": list(aliases), "values": columns})
        for index in indices:
            item = items[index]
            source = item["source"]
            entry = {key: value for key, value in item.items() if key != "source"}
            entry["resource_row"] = [source["resource_id"], source["url"], number, *(source["response"][key] for key in columns)]
            if origin_keys[index] in shared:
                del entry["origin_rows"]
                entry["origin_set"] = shared[origin_keys[index]]
            entries[index] = entry
    packed = {
        **group,
        "items": entries,
        "response_formats": formats,
        "origin_sets": [origins[key] for key in shared],
        "resource_format": resource_format,
    }
    if encoded_size(packed) >= encoded_size(group):
        return group
    if inventory_digest(restored_resource_group(packed)) != inventory_digest(group):
        return group
    return packed


def compact_resolved_imports(materials):
    imports = materials.get("resolved_relative_imports")
    if not isinstance(imports, list) or len(imports) < 2 or {"import_columns", "import_columns_format"} & materials.keys():
        return materials
    if not all(isinstance(entry, dict) for entry in imports):
        return materials
    fields = list(imports[0])
    if not fields or not all(entry.keys() == imports[0].keys() for entry in imports):
        return materials
    columns = {key: compact_column([entry[key] for entry in imports]) for key in fields}
    replacement = {
        "import_columns": columns,
        "import_columns_format": (
            "Vollständige resolved_relative_imports in Originalreihenfolge: Jede Zeile verbindet die Werte desselben Index aller Spalten. "
            "Bei Wörterbuchspalten gilt values[indices[index]]. Prüfe jede Zuordnung aus Aufrufer, Importpfad, Ziel und Dateiprüfsumme."
        ),
    }
    if encoded_size(replacement) >= encoded_size({"resolved_relative_imports": imports}):
        return materials
    if inventory_digest(restored_measurements([columns])) != inventory_digest(imports):
        return materials
    return {**{key: value for key, value in materials.items() if key != "resolved_relative_imports"}, **replacement}
