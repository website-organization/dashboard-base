from app.rebuild_form_materials import scope_form_materials
from app.rebuild_hidden_markup import scope_hidden_markup
from app.rebuild_map_handlers import scope_map_handlers
from app.rebuild_original_evidence import scope_original_evidence
from app.rebuild_original_materials import original_planning_methods, planning_visuals_for_page
from app.source_maps import original_maps


def scope_rebuild_materials(materials, original, page_index):
    selected = {key: value for key, value in materials.items() if key != "model_frame_visuals"}
    scope_map_handlers(selected, page_index)
    scope_hidden_markup(selected, page_index)
    selected["original_views"] = materials["original_views"].get(str(page_index), [])
    selected["original_resource_texts"] = [
        entry for entry in materials["original_resource_texts"] if page_index is None or page_index in entry["pages"]
    ]
    scope_form_materials(selected, original, page_index)
    scope_original_evidence(selected, materials, original, page_index)
    selected["prepared_visuals"] = planning_visuals_for_page(materials, page_index) if page_index is not None else []
    methods = selected["available_methods"] = original_planning_methods(materials, original or {})
    if selected["form_backend"]:
        methods.append("OWN_FORM_BACKEND")
    if original and original_maps(original):
        methods.append("APPROVED_OSM_LOCATION")
        selected["map_replacements"] = original_maps(original)
    return selected
