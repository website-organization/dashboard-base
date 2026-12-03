import json
from copy import deepcopy

from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_audit_reconciliation import original_address, reconcile_original_view
from app.source_audit_storage import original_audit_rows, stored_original_audit
from app.source_function_inventory import control_requires_case, inventory_digest

capture_collections = {
    "RENDERED_TEXT_NOT_CAPTURED": "texts",
    "RENDERED_LINK_NOT_CAPTURED": "links",
    "RENDERED_CONTROL_NOT_CAPTURED": "controls",
}


def reconcile_capture_findings(progress, data, catalogue, findings):
    candidates = [entry for entry in findings if entry.get("kind") in capture_collections and entry["path"].startswith("original_audit/pages/")]
    if not candidates:
        return findings
    source = data["source"]
    projection = native_original_projection(source, catalogue)
    projected = apply_original_projection(source, projection)
    digest = inventory_digest(source)
    resolved = {}
    for index in sorted({int(entry["path"].rsplit("/", 1)[1]) for entry in candidates}):
        summary = progress.state["original_audit"]["pages"][str(index)]
        stored_original_audit(progress.build_id, digest, index, summary)
        for row in original_audit_rows(progress.build_id, digest, index):
            view = row.proof["view"]
            before = {entry["id"] for entry in reconcile_original_view(source["pages"][index], view)}
            after = {entry["id"] for entry in reconcile_original_view(projected["pages"][index], view)}
            for finding in candidates:
                if finding["path"] != "original_audit/pages/" + str(index):
                    continue
                original = json.loads(finding["evidence"])
                if original.get("width") != row.width or original.get("id") not in before:
                    continue
                proof = reconciled_capture_evidence(index, row.width, original, view["document"], catalogue, data.get("functions", []), projection)
                if proof and (original["id"] not in after or original["kind"] == "RENDERED_CONTROL_NOT_CAPTURED" and not proof["function_ids"]):
                    resolved[finding["id"]] = proof
    result = [{**deepcopy(finding), **resolved.get(finding["id"], {})} for finding in findings]
    if resolved:
        progress.save(
            "SOURCE_READY",
            original_capture_reconciliation={
                "round": progress.context["round"],
                "source_sha256": digest,
                "audit_sha256": inventory_digest(progress.state["original_audit"]),
                "resolutions": resolved,
            },
        )
    return result


def reconciled_capture_evidence(index, width, original, document, catalogue, functions, projection):
    field = capture_collections[original["kind"]]
    positions = {
        position
        for position, entry in enumerate(document[field])
        if (original_address(entry["url"], original["value"]) if field == "links" else entry) == original["value"]
    }
    items = [
        item["id"]
        for item in catalogue["items"]
        if any(
            origin.get("collection") == "rendered"
            and origin.get("page") == index
            and origin.get("width") == width
            and origin.get("field") == field
            and origin.get("position") in positions
            for origin in item["origins"]
        )
    ]
    if not items or any(issue.get("page") == index and issue.get("id") in items for issue in projection["issues"]):
        return {}
    matched = [function["id"] for function in functions if function["source_page"] == index and set(function["original_positions"]) & set(items)]
    if field == "controls" and not matched:
        element = {**original["value"], "parent": None}
        if control_requires_case(element, 0, [element]):
            return {}
    return {
        "status": "RESOLVED",
        "classification": "CAPTURE_RECONCILED",
        "original_positions": items,
        "function_ids": matched,
        "resolution_evidence": "Im endgültigen Erfassungsbestand derselben Seite vollständig übernommen: " + ", ".join(matched or items),
    }
