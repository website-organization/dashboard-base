from app.original_download_archive import original_download_materials
from app.rebuild_form_materials import planning_form_materials
from app.rebuild_map_handlers import planning_map_handlers
from app.rebuild_model_frames import stored_model_frame_visuals
from app.rebuild_module_sources import prepared_repository_layout
from app.rebuild_original_panoramas import original_panorama_materials
from app.rebuild_plan_resources import rebuild_resource_texts
from app.rebuild_plan_visuals import rebuild_visual_metadata
from app.resource_bitmap_visuals import original_resource_visual_metadata
from app.source_function_components import function_component_brief
from app.source_function_inventory import inventory_digest
from app.source_original_information import original_information_materials


def original_planning_materials(progress, workspace, components, catalogue):
    review = progress.state
    panoramas, views = original_panorama_materials(progress.build_id, review["source"])
    return {
        "policy": 1,
        "phase": "ORIGINAL_PLANNING",
        "files": {},
        "repository_layout": prepared_repository_layout(workspace),
        "module_sources": [],
        "components_sha256": inventory_digest(components),
        "components": function_component_brief(components, complete_library_limit=65536),
        "media": [],
        "original_image_references": panoramas,
        "original_image_information": original_information_materials(progress),
        "original_download_information": original_download_materials(progress),
        "prepared_visuals": [*original_resource_visual_metadata(progress.build_id, review, catalogue, panoramas), *views],
        "media_information_ready": False,
        "panoramas": [],
        "catalogs": [],
        "location_collections": [],
        "interactions": [],
        "downloads": [],
        **planning_form_materials(review),
        **stored_model_frame_visuals(progress.build_id, review),
        **planning_map_handlers(progress.build_id, review["source"], catalogue),
        "original_views": rebuild_visual_metadata(review, progress.build_id),
        "original_resource_texts": rebuild_resource_texts(review, progress.build_id, catalogue),
    }


def original_planning_methods(materials, original):
    if materials.get("phase") != "ORIGINAL_PLANNING":
        return ["STATIC_NATIVE"]
    paths = {entry["path"] for entry in materials.get("components", [])}
    methods = ["STATIC_NATIVE"]
    features = (
        ("panoramas", "panorama", "SHARED_PANORAMA"),
        ("catalog_states", "catalog", "SHARED_CATALOG"),
        ("embedded_maps", "location-collection", "SHARED_LOCATION_COLLECTION"),
    )
    for field, component, method in features:
        if original.get(field) and "shared/" + component + ".ts" in paths:
            methods.append(method)
    for component in ("navigation", "slideshow"):
        if "shared/" + component + ".ts" in paths:
            methods.append("SHARED_" + component.upper())
    return methods


def planning_visuals_for_page(materials, page_index, paths):
    kinds = {"PANORAMA_OVERVIEW", "ORIGINAL_BITMAP_OVERVIEW", "ORIGINAL_RESOURCE_BITMAP_OVERVIEW", "MAP_STYLE_OVERVIEW"}
    kinds.add("ORIGINAL_PANORAMA_TEXTURES")
    return [
        entry
        for entry in materials.get("prepared_visuals", [])
        if (entry.get("kind") in kinds and entry["page_index"] == page_index) or entry.get("path") in paths
    ]


def original_planning_state(review, materials):
    if not materials or materials.get("phase") != "ORIGINAL_PLANNING":
        return review
    implementation = {"panorama_bindings", "catalog_bindings", "map_bindings", "interaction_bindings", "source_downloads"}
    return {key: value for key, value in review.items() if key not in implementation}
