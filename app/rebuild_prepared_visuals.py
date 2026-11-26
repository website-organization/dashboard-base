from app.rebuild_model_frames import model_frame_kind, original_model_frame_input
from app.rebuild_original_panoramas import original_panorama_inputs, original_panorama_overview
from app.rebuild_panorama_visuals import panorama_visual_input
from app.rebuild_visual_assets import own_visual_asset, visual_asset_metadata
from app.resource_bitmap_frames import resource_bitmap_kind
from app.resource_bitmap_visuals import original_resource_visual_inputs
from app.source_media_overview import original_bitmap_media, original_bitmap_overview_input


def prepared_visual_metadata(media, inventory, source_hashes):
    return [visual_asset_metadata(entry, inventory, source_hashes) for entry in media if entry.get("quality") in {"RESTORE", "REBUILD"}]


def prepared_visual_inputs(build_id, context):
    expected = context.get("prepared_visual_evidence", [])
    if not isinstance(expected, list) or len(expected) > 6:
        raise ValueError("Nachbauplanung benötigt höchstens sechs vollständig zugeordnete vorbereitete Bildreferenzen")
    images, paths, projected, bitmaps = [], set(), set(), set()
    panorama_images = iter(original_panorama_inputs(build_id, context))
    resource_images = iter(original_resource_visual_inputs(build_id, context))
    for entry in expected:
        if not isinstance(entry, dict):
            raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt ihre vollständige Herkunft")
        if entry.get("kind") == original_panorama_overview:
            images.append(next(panorama_images))
            continue
        if entry.get("kind") == resource_bitmap_kind:
            images.append(next(resource_images))
            continue
        if entry.get("kind") == model_frame_kind:
            images.append(original_model_frame_input(build_id, entry))
            continue
        overview = entry.get("kind") == "PANORAMA_OVERVIEW"
        bitmap = entry.get("kind") == "ORIGINAL_BITMAP_OVERVIEW"
        if overview:
            image = panorama_visual_input(build_id, entry, context)
        elif bitmap:
            image = original_bitmap_overview_input(build_id, entry, context)
        else:
            image = own_visual_asset(build_id, entry, {"RESTORE", "REBUILD"})
        members = entry["members"] if overview or bitmap else [entry]
        for member in members:
            key = (member["path"], member["tour"], member["scene"], member["face"]) if overview else (member["path"],)
            if key in paths:
                raise ValueError("Vorbereitete Nachbau-Bildreferenzen enthalten doppelte Dateien")
            paths.add(key)
            if overview:
                projected.add(member["path"])
            elif bitmap:
                bitmaps.add(member["path"])
        images.append(image)
    required = {entry["path"] for entry in context.get("prepared_materials", {}).get("media", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    if projected != required:
        raise ValueError("Panorama-Planungsübersicht lässt eigene vorbereitete Flächen aus")
    if bitmaps != {entry["path"] for entry in original_bitmap_media(context.get("prepared_materials", {}).get("media", []))}:
        raise ValueError("Originalmedien-Planungsübersicht lässt eigene unveränderte Rasterbilder aus")
    return images
