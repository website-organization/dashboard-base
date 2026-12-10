from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_brief import compact_source, expanded_source
from app.source_maps import original_maps
from app.website_capture_findings import capture_findings


def design_original_context(state, catalogue, materials):
    source = expanded_source(state["source"])
    projected = apply_original_projection(source, native_original_projection(source, catalogue))
    pages = []
    for index, page in enumerate(projected["pages"]):
        value = {key: entry for key, entry in page.items() if key != "scripts"}
        value["source_page_index"] = index
        value["script_references"] = [{"url": script["url"]} for script in page.get("scripts", []) if script.get("url")]
        value["script_maps"] = original_maps(page)
        pages.append(value)
    return {
        "capture": {
            "source": compact_source({**projected, "pages": pages}),
            "findings": capture_findings(state),
        },
        "materials": {key: materials.get(key, []) for key in ("original_image_information", "original_download_information")},
    }
