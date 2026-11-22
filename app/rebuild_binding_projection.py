from itertools import groupby

from app.rebuild_measurement_columns import encoded_size
from app.source_function_inventory import inventory_digest


def selected_media_fields(entries, library):
    if not isinstance(entries, list) or not entries:
        return None
    if any(not isinstance(entry, dict) or not isinstance(entry.get("path"), str) or entry["path"] not in library for entry in entries):
        return None
    selections = []
    restored = []
    for fields, group in groupby(entries, key=lambda entry: tuple(sorted(entry))):
        paths = [entry["path"] for entry in group]
        for path in paths:
            source = library[path]
            if not all(field in source for field in fields):
                return None
            restored.append({field: source[field] for field in fields})
        selections.append({"fields": list(fields), "paths": paths})
    if inventory_digest(restored) != inventory_digest(entries):
        return None
    return selections if encoded_size(selections) < encoded_size(entries) else None


def compact_binding_media(materials):
    media = materials.get("media")
    if not isinstance(media, list) or not media or "binding_media_format" in materials:
        return materials
    if any(not isinstance(entry, dict) or not isinstance(entry.get("path"), str) for entry in media):
        return materials
    library = {entry["path"]: entry for entry in media}
    if len(library) != len(media):
        return materials
    projected = dict(materials)
    saved = 0
    for group in ("location_collections", "panoramas", "catalogs", "interactions"):
        if not isinstance(materials.get(group), list) or not all(isinstance(binding, dict) for binding in materials[group]):
            continue
        bindings = []
        for binding in materials[group]:
            original = binding.get("media")
            if "media_selection" not in binding and (selection := selected_media_fields(original, library)):
                binding = {**{key: value for key, value in binding.items() if key != "media"}, "media_selection": selection}
                saved += encoded_size(original) - encoded_size(selection)
            bindings.append(binding)
        projected[group] = bindings
    explanation = (
        "media_selection ist die vollständige geordnete media-Liste dieser Bindung. Für jeden Pfad in paths verwende aus dem "
        "gleichnamigen Eintrag der vorbereiteten Medien genau die unter fields benannten Felder. Kompakt dargestellte ursprüngliche "
        "Messwerte werden gemäß ihrem Spaltenformat gelesen. Jeder Pfad behält seine eigene Originaldatei und seine eigenen Nachweise."
    )
    if saved <= encoded_size({"binding_media_format": explanation}):
        return materials
    return {**projected, "binding_media_format": explanation}
