from app.original_catalogue_storage import load_original_catalogue


def mapped_original_omissions(review, source):
    stages = (review or {}).get("website_planning", {})
    mapping = stages.get("MAPPING", {}).get("data", {})
    if not mapping.get("discarded"):
        return {}
    state = (review or {}).get("rebuild_plan", {})
    catalogue = load_original_catalogue(review, state["build_id"])
    discarded = {entry["id"] for entry in mapping["discarded"] if entry["necessity"] == "UNNECESSARY"}
    projection = state.get("projection", {})
    result = {}
    for item in catalogue["items"]:
        if item["id"] not in discarded:
            continue
        for origin in item["origins"]:
            index, field = origin["page"], origin.get("field")
            if index is None or index >= len(source["pages"]):
                continue
            page = result.setdefault(index, {})
            fields = {"text", "links", "forms", "media", "interactive_elements"}
            if origin["collection"] == "source" and field in fields and "position" in origin and "path" not in origin:
                page.setdefault(field, set()).add(origin["position"])
        for key, fields in projection.get("pages", {}).items():
            for field, identifiers in fields.items():
                if item["id"] in identifiers:
                    offset = len(review["source"]["pages"][int(key)].get(field, []))
                    result.setdefault(int(key), {}).setdefault(field, set()).add(offset + identifiers.index(item["id"]))
    return result
