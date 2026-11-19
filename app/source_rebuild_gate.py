from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable


def require_original_rebuild_plan(progress):
    audit = progress.state.get("original_audit", {})
    plan = progress.state.get("rebuild_plan", {})
    digest = inventory_digest(progress.state["source"])
    if audit.get("complete") is not True or audit.get("source_sha256") != digest:
        reason = "Die Originalseiten wurden noch nicht vollständig automatisch im Browser abgeglichen."
    elif plan.get("source_sha256") != digest or plan.get("original_audit_sha256") != inventory_digest(audit) or plan.get("status") != "APPROVED":
        reason = "Ein aktueller geprüfter Nachbauplan mit Entscheidungen zu allen Originalbefunden fehlt."
    else:
        return
    progress.save("SOURCE_REVIEW", source_review=reason, source_review_step="rebuild_plan")
    raise SourceFunctionUnavailable(reason)
