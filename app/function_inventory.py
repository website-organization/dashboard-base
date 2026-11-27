from pathlib import PurePosixPath

from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import control_requires_case, inventory_digest, source_function_inventory


def function_inventory(review):
    inventory = source_function_inventory(planned_original_source(review))
    pages = inventory["pages"]
    known = {page["path"] for page in pages}
    for entry in review.get("response", {}).get("files", []):
        path = entry["path"]
        if not path.endswith(".html") or path in known:
            continue
        owner = next((page for page in pages if path.startswith(str(PurePosixPath(page["path"]).with_suffix("")) + "-")), pages[0])
        capabilities = owner["capabilities"]
        existing = {capability["id"] for capability in capabilities}
        number = 0
        while f"p{owner['source_page']}:control{number}" in existing:
            number += 1
        capabilities.append(
            {
                "id": f"p{owner['source_page']}:control{number}",
                "kind": "CONTROL",
                "source": {
                    "tag": "document",
                    "attributes": {},
                    "generated_page": True,
                    "target_path": path,
                    "html": entry["content"],
                    "text": "Zusätzliche erzeugte Seite: Inhalte, Links, Bedienelemente und Zustände vollständig auf Desktop und Mobil prüfen.",
                },
            }
        )
        owner.setdefault("additional_paths", []).append(path)
    for path, views in review.get("update_source", {}).get("rendered_documents", {}).items():
        owner = next((page for page in pages if page["path"] == path), pages[0])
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
