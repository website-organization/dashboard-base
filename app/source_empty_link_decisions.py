from app.rebuild_generation_plan import rebuild_generation_plan
from app.source_empty_links import omitted_empty_link_indices, removable_empty_links
from app.source_function_inventory import inventory_digest


def approved_empty_link_omissions(review, source):
    if not review or not review.get("original_catalogue", {}).get("kinds", {}).get("LIGHTBOX_UNAVAILABLE"):
        return {}
    state = review.get("rebuild_plan", {})
    if state.get("status") not in {"PLANNED", "APPROVED"}:
        return {}
    if state.get("generation_source_sha256") != inventory_digest(source):
        raise ValueError("Auslassungsentscheidung benötigt den unveränderten geplanten Originalbestand")
    from app.original_catalogue_storage import load_original_catalogue

    catalogue = load_original_catalogue(review, state["build_id"])
    result = {}
    for index, page in enumerate(review["source"]["pages"]):
        candidates = removable_empty_links(page, index, catalogue["items"])
        if candidates:
            approved = rebuild_generation_plan(review, index)
            result[index] = omitted_empty_link_indices(candidates, approved["plan"])
    return result
