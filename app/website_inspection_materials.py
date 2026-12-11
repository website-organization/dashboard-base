import hashlib

from app.build_artifact_records import artifact_records
from app.original_catalogue_storage import load_original_catalogue
from app.source_function_inventory import inventory_digest
from app.website_inspection_dependencies import capture_dependencies
from app.website_inspection_sampling import inspection_instructions_context


def capture_sample_materials(context, build_id, references=None):
    capture = context["results"].get("0", {}).get("data", {})
    source = capture.get("source", {})
    pages = source.get("pages", [])
    if not pages:
        raise ValueError("Erfassungsstichprobe benötigt erfasste Originalseiten")
    if references is None:
        return (
            {
                **inspection_instructions_context(context, (0,)),
                "candidates": [
                    {
                        "id": "page:" + str(index),
                        "url": page["url"],
                        "title": page.get("title"),
                        "counts": {
                            field: len(page.get(field, [])) for field in ("text", "links", "media", "forms", "panoramas", "interactive_elements")
                        },
                    }
                    for index, page in enumerate(pages)
                ],
            },
            [],
        )
    indices = [index for index in range(len(pages)) if "page:" + str(index) in references]
    if not indices:
        raise ValueError("Das Modell muss mindestens eine bekannte Originalseite für die Erfassungsstichprobe auswählen")
    dependencies = capture_dependencies(pages, indices)
    included = [*indices, *dependencies]
    digest = inventory_digest(source)
    images, views = [], []
    for row in artifact_records("views", build_id, source_sha256=digest, page_index=included):
        content = row.screenshot
        if hashlib.sha256(content).hexdigest() != row.screenshot_sha256:
            raise ValueError("Originalbild der Erfassungsstichprobe wurde verändert")
        views.append({"page_index": row.page_index, "width": row.width, "image": len(images), "observed": row.proof["view"]})
        images.append(content)
    if {(view["page_index"], view["width"]) for view in views} != {(index, width) for index in included for width in (1440, 390)}:
        raise ValueError("Erfassungsstichprobe benötigt unabhängige Desktop- und Mobilansichten ihrer Originalseiten")
    resources = artifact_records("resources", build_id, source_sha256=digest)
    documents = []
    for index in included:
        rows = [row for row in resources if row.url == pages[index]["url"] and "html" in row.content_type.lower()]
        for row in rows:
            content = row.content
            if hashlib.sha256(content).hexdigest() != row.sha256:
                raise ValueError("Originaldokument der Erfassungsstichprobe wurde verändert")
            documents.append({"page_index": index, "url": row.url, "html": content.decode("utf-8", errors="replace")})
    return (
        {
            **inspection_instructions_context(context, (0,)),
            "captured_pages": [{"page_index": index, "capture": pages[index]} for index in indices],
            "embedded_dependencies": [{"page_index": index, "capture": pages[index]} for index in dependencies],
            "capture_inventory": [{"page_index": index, "url": page["url"]} for index, page in enumerate(pages)],
            "unavailable_pages": source.get("unavailable_pages", []),
            "original_views": views,
            "original_documents": documents,
            "sample": {
                "mode": "SAMPLE",
                "selected_pages": len(indices),
                "available_pages": len(pages),
                "page_indices": indices,
                "page_urls": [pages[index]["url"] for index in indices],
            },
        },
        images,
    )


def mapping_sample_materials(context, build_id, references=None):
    results = context["results"]
    capture = results.get("0", {}).get("data", {})
    catalogue = load_original_catalogue({**capture.get("state", {}), "source": capture["source"]}, build_id)
    mapping = results.get("6", {}).get("data", {}).get("mapping", {})
    if references is None:
        return (
            {
                **inspection_instructions_context(context, (5, 6)),
                "design": results.get("5", {}).get("data", {}).get("design", {}),
                "media_orders": mapping.get("media_orders", []),
                "candidates": [
                    {
                        "id": item["id"],
                        "kind": item["kind"],
                        "origins": item["origins"],
                        "preview": str(item["source"])[:400],
                        "treatment": mapping.get("elements", {}).get(item["id"], {}).get("treatment"),
                    }
                    for item in catalogue["items"]
                ],
            },
            [],
        )
    selected = [item for item in catalogue["items"] if item["id"] in references]
    identifiers = {entry["id"] for entry in selected}
    return (
        {
            **inspection_instructions_context(context, (5, 6)),
            "design": results.get("5", {}).get("data", {}).get("design", {}),
            "media_orders": mapping.get("media_orders", []),
            "original_positions": selected,
            "mapping_decisions": {identifier: entry for identifier, entry in mapping.get("elements", {}).items() if identifier in identifiers},
            "sample": {
                "mode": "SAMPLE",
                "selected_positions": len(selected),
                "available_positions": len(catalogue["items"]),
                "position_ids": sorted(identifiers),
            },
        },
        [],
    )


def inspection_sample_materials(context, area, build_id, references=None):
    return capture_sample_materials(context, build_id, references) if area == "capture" else mapping_sample_materials(context, build_id, references)
