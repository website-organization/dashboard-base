from copy import deepcopy

from app.rebuild_plan_storage import validated_rebuild_record
from app.shared_file_materials import verified_delivery_hashes
from app.source_function_inventory import inventory_digest


def required_rebuild_pages(contexts, page_index):
    if page_index is None:
        return list(range(len(contexts.source["pages"])))
    original = contexts.source["pages"][page_index]
    path = contexts.routes[original["url"]]
    capabilities = contexts.inventory["pages"][page_index]["capabilities"]
    if any(entry["source"].get("embedded_path") == path for entry in capabilities):
        raise ValueError(f"Originalseite {page_index} bettet sich selbst ein; einen endlichen gleichwertigen Nachbauplan festlegen")
    paths = {
        entry["source"]["embedded_path"]
        for page in contexts.inventory["pages"]
        if page["source_page"] == page_index
        for entry in page["capabilities"]
        if entry["source"].get("embedded_path")
    }
    if not paths:
        return []
    return [index for index, page in enumerate(contexts.source["pages"]) if index != page_index and contexts.routes[page["url"]] in paths]


def rebuild_scope_order(contexts):
    result, active, visited = [], [], set()

    def visit(index):
        if index in active:
            cycle = " → ".join(map(str, [*active, index]))
            contexts.dependency_findings = getattr(contexts, "dependency_findings", []) + [cycle]
            return
        if index in visited:
            return
        active.append(index)
        try:
            children = required_rebuild_pages(contexts, index)
        except ValueError:
            children = []
        for child in children:
            visit(child)
        active.pop()
        visited.add(index)
        result.append(index)

    for index in range(len(contexts.source["pages"])):
        visit(index)
    return [*result, None]


def remember_verified_rebuild_plan(contexts, context, record, build_id):
    if record["status"] not in {"READY", "PLANNED"} or validated_rebuild_record(record, context) != record:
        raise ValueError("Abhängiger Nachbauplan benötigt seinen unveränderten eigenen Planungsdatensatz")
    deliveries = context.get("text_delivery", [])
    if context["page_index"] is not None and deliveries and (hashes := verified_delivery_hashes.get()) is not None:
        for delivery in deliveries:
            if delivery["source_page"] == context["page_index"]:
                hashes[record["input_sha256"], context["page_index"]] = inventory_digest(delivery)
    contexts.verified_plans[context["page_index"]] = {
        "build_id": build_id,
        **{key: context[key] for key in ["page_index", "path", "source_sha256", "coverage_sha256", "required_positions", "required_occurrences"]},
        **{key: record[key] for key in ["input_sha256", "plan_sha256", "status"]},
        "record_sha256": inventory_digest(record),
        "plan": deepcopy(record["plan"]),
        "review": deepcopy(record["review"]),
    }
