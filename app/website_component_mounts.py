from app.pipeline_check_collection import collect_check
from app.source_catalog_content import check_catalog_mounts
from app.source_map_mounts import check_map_mounts
from app.website_planning_handoff import website_planning_handoff


def planned_component_targets(review):
    contract = website_planning_handoff(review)
    if not contract:
        return None, None
    contract = contract["website_planning_contract"]
    pages = {page["id"]: page for page in contract["mapping_pages"]}
    catalogs, maps = {}, {}
    for key, saved in contract["page_plans"].items():
        if key == "__global__":
            continue
        page = pages[key]
        functions = {function["id"]: function for function in page["functions"]}
        for entry in saved["plan"]["functions"]:
            if entry["method"] not in {"SHARED_CATALOG", "SHARED_LOCATION_COLLECTION"}:
                continue
            original = functions[entry["id"]]
            index = original["source_page"]
            if entry["method"] == "SHARED_CATALOG":
                if not original["source"].get("catalog_state"):
                    raise ValueError("Geplanter Katalog benötigt seine erfasste Originalfunktion")
                catalogs.setdefault(index, set()).add(page["path"])
            else:
                if not original["source"].get("original_map"):
                    raise ValueError("Geplante Karte benötigt ihre erfasste Originalfunktion")
                control = int(entry["id"].split(":control", 1)[1])
                maps.setdefault((index, control), set()).add(page["path"])
    return catalogs, maps


def check_component_mounts(workspace, source, catalog_bindings, map_bindings, review, issues):
    catalogs, maps = planned_component_targets(review or {})
    collect_check("catalog_mounts", "Website", lambda: check_catalog_mounts(workspace, source, catalog_bindings, catalogs), issues)
    collect_check("map_mounts", "Website", lambda: check_map_mounts(workspace, source, map_bindings, maps), issues)
