from app.function_generated_controls import add_generated_controls
from app.function_original_interactions import original_page_interactions
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import control_requires_case, inventory_digest, source_function_inventory
from app.update_interaction_capture import update_interactions_complete
from app.website_planning_materials import retained_mapping_functions


def function_inventory(review):
    inventory = source_function_inventory(planned_original_source(review))
    pages = inventory["pages"]
    if (retained := retained_mapping_functions(review)) is not None:
        for page in pages:
            page["reserved_capability_ids"] = [function["id"] for function in page["capabilities"]]
            page["capabilities"] = [function for function in page["capabilities"] if function["id"] in retained]
    summaries = review.get("original_audit", {}).get("pages", {})
    missing = [page["source_page"] for page in pages if summaries.get(str(page["source_page"]), {}).get("interaction_complete") is not True]
    inventory["interaction_capture_missing"] = missing
    inventory["capture_complete"] = inventory["capture_complete"] and (
        update_interactions_complete(review) if review.get("update_plan") else not missing
    )
    inventory["ownership_findings"] = []
    for page in pages:
        try:
            page["original_interactions"] = original_page_interactions(review, page["source_page"])
        except (ValueError, KeyError, TypeError, OSError) as error:
            inventory["capture_complete"] = False
            inventory["ownership_findings"].append(
                {
                    "path": page["path"],
                    "source_page": page["source_page"],
                    "code": "check-not-executable",
                    "check": "original_interactions",
                    "message": str(error)[:2000],
                }
            )
    known = {page["path"] for page in pages}
    for entry in review.get("response", {}).get("files", []):
        path = entry["path"]
        if not path.endswith(".html") or path in known and review.get("pipeline", {}).get("policy", 1) < 2:
            continue
        ownership = review.get("generated_page_ownership", {}).get("pages", {}).get(path)
        if not ownership:
            if path in known:
                continue
            inventory["ownership_findings"].append({"path": path, "code": "check-not-executable", "message": "Belegte Herkunftszuordnung fehlt"})
            continue
        for owner_index in ownership["source_pages"]:
            owner = next(page for page in pages if page["source_page"] == owner_index)
            if path != owner["path"]:
                add_generated_controls(owner, entry, ownership, review)
    for path, views in review.get("update_source", {}).get("rendered_documents", {}).items():
        owner = next((page for page in pages if page["path"] == path), None)
        if owner is None:
            ownership = review.get("generated_page_ownership", {}).get("pages", {}).get(path)
            if not ownership:
                inventory["ownership_findings"].append({"path": path, "code": "check-not-executable", "message": "Herkunft der Ausgangsseite fehlt"})
                continue
            owner = next(page for page in pages if page["source_page"] == ownership["source_pages"][0])
        observed = {}
        for document in views.values():
            elements = document.get("interactive_elements", [])
            for index, element in enumerate(elements):
                if control_requires_case(element, index, elements):
                    observed[inventory_digest(element)] = element
        for digest, element in observed.items():
            identifier = f"p{owner['source_page']}:control{len(owner['capabilities']) + 10000}"
            owner["capabilities"].append(
                {
                    "id": identifier,
                    "kind": "CONTROL",
                    "source": {
                        "tag": "document",
                        "attributes": {},
                        "target_path": path,
                        "generated_page": True,
                        "text": "Tatsächlich gerenderte Besucherfunktion des unveränderten Update-Ausgangsstands vollständig erhalten und bedienen.",
                        "observed_control": element,
                        "observation_sha256": digest,
                    },
                }
            )
        if path != owner["path"] and path not in owner.get("additional_paths", []):
            owner.setdefault("additional_paths", []).append(path)
    return inventory
