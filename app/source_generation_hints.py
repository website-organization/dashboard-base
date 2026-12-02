from app.generation_forms import source_navigation_form_hints
from app.rebuild_generation_plan import rebuild_generation_plan
from app.source_booklet_evidence import generation_booklet_entries
from app.source_catalog_content import catalog_runtime_texts
from app.source_maps import original_maps
from app.source_missing_images import missing_image_urls
from app.source_navigation_title import navigation_mounts, navigation_restoration, navigation_title_binding
from app.source_text_normalization import normalized_text
from app.source_text_options import source_text_options as source_text_options
from app.source_text_references import source_text_hints


def generation_text_hints(state, page, index):
    if rebuild := rebuild_generation_plan(state, index):
        page = {**page, "rebuild_plan": rebuild}
    if title := navigation_title_binding(state.get("interaction_bindings", []), index):
        page = {**page, "original_navigation_title": title}
    if navigation_mounts(state.get("interaction_bindings", []), index):
        page = {**page, "navigation_restoration": navigation_restoration}
    if entries := generation_booklet_entries(state, page):
        page = {**page, "verified_original_booklet_links": entries}
    if navigation := source_navigation_form_hints(page):
        page = {**page, "navigation_form_hints": navigation}
    maps = original_maps(page)
    if maps:
        page = {**page, "map_replacements": maps}
    unavailable = {entry["url"] for entry in page.get("media", [])} & set(state.get("source_image_unavailable", {}))
    if unavailable:
        missing_image_urls(state)
        page = {
            **page,
            "media": [entry for entry in page["media"] if entry["url"] not in unavailable],
            "unavailable_media": [state["source_image_unavailable"][url] for url in sorted(unavailable)],
        }
    options = source_text_options(state, page)
    result = source_text_hints(page, index, **options)
    if state.get("text_constant_policy") == 1:
        result["text_delivery"] = "BUILD_TIME_CONSTANTS_SINGLE_PUBLIC_PAGE"
    elif state.get("text_section_policy") == 3:
        result["text_section_budget"] = {"content_lines": options["maximum_text_lines"], "layout_lines": 150 - options["maximum_text_lines"]}
    binding = next((binding for binding in state.get("catalog_bindings", []) if binding["source_page"] == index), None)
    if binding:
        runtime = {normalized_text(value) for value in catalog_runtime_texts(page)}
        result["catalog_runtime_text_indices"] = [position for position, text in enumerate(page["text"]) if normalized_text(text) in runtime]
        result["text_sections"] = [{"path": binding["page"], "start": 0, "end": len(page["text"])}]
    return result
