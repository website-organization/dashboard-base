from app.rebuild_form_materials import scope_form_materials
from app.rebuild_material_scope import scope_component_materials, scope_planning_receipts, scope_prepared_files
from app.rebuild_module_imports import resolved_prepared_imports
from app.rebuild_original_evidence import scope_original_evidence
from app.rebuild_original_materials import original_planning_methods, planning_visuals_for_page
from app.rebuild_panorama_quality_index import panorama_quality_index
from app.source_maps import original_maps


def scope_rebuild_materials(materials, original, page_index, history=None):
    selected = {key: value for key, value in materials.items() if key != "model_frame_visuals"}
    scope_planning_receipts(selected, page_index)
    selected["original_views"] = materials["original_views"].get(str(page_index), [])
    selected["original_resource_texts"] = [
        entry for entry in materials["original_resource_texts"] if page_index is None or page_index in entry["pages"]
    ]
    for field in ["panoramas", "catalogs", "location_collections", "interactions"]:
        selected[field] = [entry for entry in materials.get(field, []) if entry["source_page"] == page_index]
    scope_form_materials(selected, original, page_index)
    scope_original_evidence(selected, materials, original, page_index)
    if page_index is not None:
        scope_prepared_files(materials, original, selected)
        paths = {entry["path"] for entry in selected["media"]}
        selected["prepared_visuals"] = planning_visuals_for_page(materials, page_index, paths)
        selected["module_sources"] = [entry for entry in materials.get("module_sources", []) if entry["path"] in selected.get("files", {})]
        scope_component_materials(materials, original, selected, page_index, history)
    else:
        selected.update(media=[], prepared_visuals=[], module_sources=[])
    selected["resolved_relative_imports"] = resolved_prepared_imports(selected)
    selected["panorama_face_quality_index"] = panorama_quality_index(selected)
    methods = selected["available_methods"] = original_planning_methods(materials, original or {})
    if selected["panoramas"]:
        methods.append("SHARED_PANORAMA")
    if selected["location_collections"]:
        methods.append("SHARED_LOCATION_COLLECTION")
    if selected["catalogs"]:
        methods.append("SHARED_CATALOG")
    methods.extend("SHARED_" + kind for kind in ["NAVIGATION", "SLIDESHOW"] if any(entry["kind"] == kind for entry in selected["interactions"]))
    if selected["form_backend"]:
        methods.append("OWN_FORM_BACKEND")
    if original and original_maps(original):
        methods.append("APPROVED_OSM_LOCATION")
        selected["map_replacements"] = original_maps(original)
    return selected
