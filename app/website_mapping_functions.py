from app.rebuild_original_positions import original_capability_references
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_function_inventory import source_function_inventory


def original_mapping_functions(source, catalogue):
    source = apply_original_projection(source, native_original_projection(source, catalogue))
    result = []
    for page in source_function_inventory(source)["pages"]:
        index = page["source_page"]
        items = [item for item in catalogue["items"] if any(origin["page"] == index for origin in item["origins"])]
        for function in page["capabilities"]:
            references = original_capability_references(function, items, source["pages"][index])
            kinds = {"FORM": {"FORM"}, "CONTROL": {"ELEMENT", "RENDERED_CONTROL"}, "SCRIPT": {"SCRIPT"}, "PANORAMA": {"PANORAMA"}}
            visitor_positions = [
                item["id"] for item in items if item["id"] in references["original_positions"] and item["kind"] in kinds[function["kind"]]
            ]
            result.append({**references, "visitor_positions": visitor_positions, "source_page": index, "original_path": page["path"]})
    return result
