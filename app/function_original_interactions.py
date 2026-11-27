from app.source_audit_storage import original_audit_rows, stored_original_audit
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes


def original_page_interactions(review, index):
    if review.get("update_plan"):
        path = page_routes(review["source"])[review["source"]["pages"][index]["url"]]
        paths = {
            path,
            *(name for name, entry in review.get("generated_page_ownership", {}).get("pages", {}).items() if index in entry.get("source_pages", [])),
        }
        return {name: value for name, value in review.get("update_interaction_capture", {}).get("pages", {}).items() if name in paths}
    summary = review.get("original_audit", {}).get("pages", {}).get(str(index), {})
    if not summary.get("build_id"):
        raise ValueError("Originalzustände besitzen keine eindeutige eigene Sicherungszuordnung")
    digest = inventory_digest(review["source"])
    stored_original_audit(summary["build_id"], digest, index, summary)
    return {str(row.width): row.proof["view"].get("interactions") for row in original_audit_rows(summary["build_id"], digest, index)}
