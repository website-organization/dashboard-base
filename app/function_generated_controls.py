from app.function_generated_downloads import generated_download_source
from app.source_document import SourceDocument
from app.source_function_inventory import control_requires_case


def add_generated_controls(owner, entry, ownership, review):
    path = entry["path"]
    parser = SourceDocument("https://website.invalid/" + path, include_hidden=False)
    parser.feed(entry["content"])
    parser.close()
    document = parser.document()
    elements = document.get("interactive_elements", [])
    sources = [
        {
            "tag": "document",
            "attributes": {},
            "html": entry["content"],
            "text": "Zusätzliche Seite: alle Inhalte, Links, Bedienelemente und Zustände auf Desktop und Mobil prüfen.",
        }
    ]
    sources.extend(element for index, element in enumerate(elements) if control_requires_case(element, index, elements))
    existing = {capability["id"] for capability in owner["capabilities"]} | set(owner.get("reserved_capability_ids", []))
    number = 0
    for source in sources:
        source = generated_download_source(review, owner, source)
        while f"p{owner['source_page']}:control{number}" in existing:
            number += 1
        identifier = f"p{owner['source_page']}:control{number}"
        existing.add(identifier)
        owner["capabilities"].append(
            {
                "id": identifier,
                "kind": "CONTROL",
                "source": {**source, "generated_page": True, "target_path": path, "ownership": ownership},
            }
        )
    if path not in owner.setdefault("additional_paths", []):
        owner["additional_paths"].append(path)
