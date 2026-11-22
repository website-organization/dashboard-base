import json

from app.rebuild_archive_tables import compact_archive_groups
from app.rebuild_binding_projection import compact_binding_media
from app.rebuild_booklet_projection import compact_booklet_projection
from app.rebuild_catalog_comparison import catalog_content_comparison
from app.rebuild_catalog_results import compact_catalog_results
from app.rebuild_display_ranges import compact_display_materials
from app.rebuild_map_module_projection import compact_prepared_map_sources
from app.rebuild_position_references import compact_position_references
from app.rebuild_resource_projection import compact_resolved_imports, compact_resource_group
from app.rebuild_shared_values import SharedOriginalValues
from app.rebuild_visual_projection import compact_visual_projection
from app.source_function_inventory import inventory_digest


def decode_original_origins(rows, formats):
    return [dict(zip(formats[row[0]], row[1:], strict=True)) for row in rows]


def compact_original_origins(groups):
    formats, result = [], []
    for group in groups:
        items = []
        for item in group["items"]:
            if "origins" not in item:
                items.append(item)
                continue
            rows = []
            for origin in item["origins"]:
                fields = sorted(origin)
                if fields not in formats:
                    formats.append(fields)
                rows.append([formats.index(fields), *(origin[field] for field in fields)])
            if decode_original_origins(rows, formats) != item["origins"]:
                raise ValueError("Verdichtete Originalherkunft stimmt nicht vollständig mit ihrem Ursprung überein")
            items.append({**{key: value for key, value in item.items() if key != "origins"}, "origin_rows": rows})
        result.append({**group, "items": items})
    return result, formats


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


def encoded_original_value(value, index, shared=None):
    if not isinstance(value, (dict, list, str)) or isinstance(value, str) and len(value) < 128:
        return {"literal": value}
    reference = index.get(inventory_digest(value))
    if reference:
        return {"original": reference}
    if shared and (reference := shared.reference(value)):
        return reference
    if isinstance(value, dict):
        encoded = {"object": {key: encoded_original_value(child, index, shared) for key, child in value.items()}}
    elif isinstance(value, list):
        encoded = {"array": [encoded_original_value(child, index, shared) for child in value]}
    else:
        return {"literal": value}
    literal = {"literal": value}
    return encoded if len(json.dumps(encoded, ensure_ascii=False)) < len(json.dumps(literal, ensure_ascii=False)) else literal


def decoded_original_value(value, items, shared=None):
    if set(value) == {"shared"}:
        if shared is None or value["shared"] not in shared:
            raise ValueError("Gemeinsamer unveränderter Originalwert fehlt")
        return shared[value["shared"]]
    if set(value) == {"original"}:
        reference = value["original"]
        source = items[reference["position"]]["source"]
        for key in reference["path"]:
            source = source[key]
        return source
    if set(value) == {"object"}:
        return {key: decoded_original_value(child, items, shared) for key, child in value["object"].items()}
    if set(value) == {"array"}:
        return [decoded_original_value(child, items, shared) for child in value["array"]]
    if set(value) == {"literal"}:
        return value["literal"]
    raise ValueError("Originalfunktions-Eingabe enthält eine unbekannte verlustfreie Referenzart")


def compact_rebuild_context(context):
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    index = original_value_index(items)
    shared = SharedOriginalValues(context["capabilities"])
    capabilities = []
    for capability in context["capabilities"]:
        original = capability["source"]
        encoded = encoded_original_value(original, index, shared)
        if decoded_original_value(encoded, items, shared.values) != original:
            raise ValueError("Verlustfreie Originalfunktions-Eingabe stimmt nicht mit ihrem vollständigen Ursprungswert überein")
        if len(json.dumps(encoded)) < len(json.dumps(original)):
            capabilities.append({**{key: value for key, value in capability.items() if key != "source"}, "source_tree": encoded})
        else:
            capabilities.append(capability)
    groups, formats = compact_original_origins(context["groups"])
    if context.get("archive_table_policy") == 1:
        groups = compact_archive_groups(groups)
    groups = [compact_resource_group(compact_catalog_results(group)) for group in groups]
    capabilities = compact_position_references(capabilities, groups)
    result = {**context, "capabilities": capabilities, "groups": groups, "origin_formats": formats}
    if compared := catalog_content_comparison(context):
        result["catalog_content_comparison"] = compared
        result["catalog_comparison_format"] = (
            "Die Pipeline vergleicht jede erfasste Kategorie mit jeder Originalbreite. Verglichen werden die geordneten sichtbaren Texte sowie "
            "alle Linkziele und Beschriftungen in Originalreihenfolge. Textnormalisierung wie im Originalbrowser. Bewerte offene Abweichungen, "
            "sprachliche Besonderheiten und die Einbindung des vorbereiteten Katalogs. Die generierte Vorschau erhält eine eigene Browserprüfung."
        )
    if any("catalog_results" in group for group in groups):
        result["catalog_result_format"] = (
            "In CATALOG_VIEW ergänzt catalog_results[source.catalog_result_index] die vollständigen ursprünglichen texts und links der Position. "
            "Löse diesen Verweis auch für source_tree-Pfade auf. Prüfe jeden verschiedenen Ergebnissatz und seine Zuordnung zu allen Kategorien, "
            "Sprachen und Ansichten. Unterschiedliche Reihenfolgen, Linkziele oder Texte bleiben getrennte Ergebnisse."
        )
    if "prepared_materials" in context:
        materials = compact_resolved_imports(context["prepared_materials"])
        result["prepared_materials"] = compact_display_materials(compact_binding_media(compact_prepared_map_sources(materials)))
    if values := shared.retained_values(capabilities):
        result["source_values"] = values
    if "embedded_original_evidence" in context:
        result["embedded_original_evidence"] = [
            compact_rebuild_context(child) if "groups" in child else child for child in context["embedded_original_evidence"]
        ]
    return compact_booklet_projection(compact_visual_projection(result))
