from copy import deepcopy

from app.source_function_inventory import inventory_digest


def website_planning_handoff(review, original_ids=None):
    if review.get("pipeline", {}).get("policy", 1) < 2:
        return {}
    stages = review.get("website_planning", {})
    number = review["pipeline"]["round"]
    for kind in ("DESIGN", "MAPPING", "PAGE_PLANS"):
        stage = stages.get(kind, {})
        if stage.get("round") != number or stage.get("status") != "COMPLETED":
            raise ValueError("Weitergabe benötigt die aktuelle abgeschlossene Planungsphase: " + kind)
        if stage.get("data_sha256") != inventory_digest(stage["data"]):
            raise ValueError("Verbindliche Planungsdaten wurden nach Abschluss verändert: " + kind)
    design, mapping, plans = [stages[kind]["data"] for kind in ("DESIGN", "MAPPING", "PAGE_PLANS")]
    elements = mapping["elements"]
    if original_ids is not None:
        elements = {key: value for key, value in elements.items() if key in original_ids}
    destinations = {place["page_id"] for value in elements.values() for place in value["placements"]}
    selected = {key: value for key, value in plans["pages"].items() if original_ids is None or key in destinations or key == "__global__"}
    result = {"design": design, "elements": elements, "page_plans": selected, "mapping_pages": mapping["pages"]}
    return {"website_planning_contract": deepcopy(result), "website_planning_sha256": inventory_digest(result)}
