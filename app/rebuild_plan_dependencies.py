from urllib.parse import urldefrag

from app.rebuild_material_scope import original_material_values
from app.source_function_inventory import inventory_digest


def related_original_pages(contexts, original):
    current = contexts.indices[original["url"]] if original else None
    addresses = (
        {urldefrag(value)[0] for value in original_material_values(original) if value.startswith(("https://", "http://"))} if original else set()
    )
    paths = {
        entry["source"]["embedded_path"]
        for page in contexts.inventory["pages"]
        if page["source_page"] == current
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
            "matched_original_urls": sorted(addresses & {urldefrag(url)[0] for url in [page["url"], *page.get("aliases", [])]}),
            "original_positions_sha256": inventory_digest(contexts.positions[index]),
            "separate_rebuild_plan_required": True,
            "embedded": contexts.routes[page["url"]] in paths,
        }
        for index, page in enumerate(contexts.source["pages"])
        if index != current
        and (
            original is None
            or contexts.routes[page["url"]] in paths
            or addresses & {urldefrag(url)[0] for url in [page["url"], *page.get("aliases", [])]}
        )
    ]


def embedded_original_evidence(contexts, related):
    result = []
    for entry in related:
        if not entry["embedded"]:
            continue
        verified = contexts.verified_plans.get(entry["page_index"])
        if verified:
            fields = ["page_index", "path", "source_sha256", "coverage_sha256", "required_positions", "required_occurrences", "input_sha256"]
            result.append({**{key: verified[key] for key in fields}, "verified_plan_record_sha256": verified["record_sha256"]})
        else:
            result.append(contexts.page(entry["page_index"], include_dependencies=False))
    return result
