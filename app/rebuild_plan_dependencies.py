from urllib.parse import urldefrag

from app.source_function_inventory import inventory_digest


def related_original_pages(contexts, original):
    if original is None:
        return []
    addresses = {urldefrag(entry["url"])[0] for entry in original["links"]}
    paths = {
        entry["source"]["embedded_path"]
        for page in contexts.inventory["pages"]
        if page["source_page"] == contexts.indices[original["url"]]
        for entry in page["capabilities"]
        if entry["source"].get("embedded_path")
    }
    return [
        {
            "page_index": index,
            "url": page["url"],
            "path": contexts.routes[page["url"]],
            "title": page["title"],
            "language": page.get("language", ""),
            "document_sha256": page["document_sha256"],
            "original_positions_sha256": inventory_digest(contexts.positions[index]),
            "separate_rebuild_plan_required": True,
            "embedded": contexts.routes[page["url"]] in paths,
        }
        for index, page in enumerate(contexts.source["pages"])
        if contexts.routes[page["url"]] in paths or addresses & {urldefrag(url)[0] for url in [page["url"], *page.get("aliases", [])]}
    ]


def embedded_original_evidence(contexts, related):
    return [contexts.page(entry["page_index"], include_dependencies=False) for entry in related if entry["embedded"]]
