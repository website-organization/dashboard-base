from app.rebuild_material_scope import scope_prepared_files
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_media_overview import original_bitmap_overviews


def original_media_visual_metadata(review, catalogue, media, inventory, source_hashes, read):
    source = apply_original_projection(review["source"], native_original_projection(review["source"], catalogue))
    result = []
    fields = {"panoramas": "panorama_bindings", "catalogs": "catalog_bindings", "location_collections": "map_bindings"}
    for index, original in enumerate(source["pages"]):
        selected = {key: [entry for entry in review.get(field, []) if entry["source_page"] == index] for key, field in fields.items()}
        scope_prepared_files({"media": media}, original, selected)
        result.extend(original_bitmap_overviews(selected["media"], inventory, source_hashes, read, index))
    return result
