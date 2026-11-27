from app.rebuild_model_frames import model_frame_kind, original_model_frame_input
from app.rebuild_original_panoramas import original_panorama_inputs, original_panorama_overview
from app.resource_bitmap_frames import resource_bitmap_kind
from app.resource_bitmap_visuals import original_resource_visual_inputs


def prepared_visual_inputs(build_id, context):
    expected = context.get("prepared_visual_evidence", [])
    if not isinstance(expected, list) or len(expected) > 6:
        raise ValueError("Nachbauplanung benötigt höchstens sechs vollständig zugeordnete Originalbildreferenzen")
    images = []
    panorama_images = iter(original_panorama_inputs(build_id, context))
    resource_images = iter(original_resource_visual_inputs(build_id, context))
    for entry in expected:
        if not isinstance(entry, dict):
            raise ValueError("Originalbildreferenz benötigt ihre vollständige Herkunft")
        kind = entry.get("kind")
        if kind == original_panorama_overview:
            images.append(next(panorama_images))
        elif kind == resource_bitmap_kind:
            images.append(next(resource_images))
        elif kind == model_frame_kind:
            images.append(original_model_frame_input(build_id, entry))
        else:
            raise ValueError("Nachbauplanung enthält eine unbekannte Originalbildreferenz")
    return images
