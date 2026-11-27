from app.function_generated_controls import add_generated_controls
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import control_requires_case, inventory_digest, source_function_inventory


def function_inventory(review):
    inventory = source_function_inventory(planned_original_source(review))
    pages = inventory["pages"]
    inventory["ownership_findings"] = []
    known = {page["path"] for page in pages}
    for entry in review.get("response", {}).get("files", []):
        path = entry["path"]
        if not path.endswith(".html") or path in known:
            continue
        ownership = review.get("generated_page_ownership", {}).get("pages", {}).get(path)
        if not ownership:
            inventory["ownership_findings"].append({"path": path, "code": "check-not-executable", "message": "Belegte Herkunftszuordnung fehlt"})
            continue
        for owner_index in ownership["source_pages"]:
            owner = next(page for page in pages if page["source_page"] == owner_index)
            add_generated_controls(owner, entry, ownership)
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
