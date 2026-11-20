from app.rebuild_panorama_visuals import panorama_visual_input
from app.rebuild_visual_assets import own_visual_asset, visual_asset_metadata


def prepared_visual_metadata(media, inventory, source_hashes):
    return [visual_asset_metadata(entry, inventory, source_hashes) for entry in media if entry.get("quality") in {"RESTORE", "REBUILD"}]


def prepared_visual_inputs(build_id, context):
    expected = context.get("prepared_visual_evidence", [])
    if not isinstance(expected, list) or len(expected) > 6:
        raise ValueError("Nachbauplanung benötigt höchstens sechs vollständig zugeordnete vorbereitete Bildreferenzen")
    images, paths, projected = [], set(), set()
    for entry in expected:
        if not isinstance(entry, dict):
            raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt ihre vollständige Herkunft")
        overview = entry.get("kind") == "PANORAMA_OVERVIEW"
        image = panorama_visual_input(build_id, entry, context) if overview else own_visual_asset(build_id, entry, {"RESTORE", "REBUILD"})
        members = entry["members"] if overview else [entry]
        for member in members:
            key = (member["path"], member["tour"], member["scene"], member["face"]) if overview else (member["path"],)
            if key in paths:
                raise ValueError("Vorbereitete Nachbau-Bildreferenzen enthalten doppelte Dateien")
            paths.add(key)
            if overview:
                projected.add(member["path"])
        images.append(image)
    required = {entry["path"] for entry in context.get("prepared_materials", {}).get("media", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    if projected != required:
        raise ValueError("Panorama-Planungsübersicht lässt eigene vorbereitete Flächen aus")
    return images
