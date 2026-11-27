from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_plan_execution import current_rebuild_contexts
from app.rebuild_plan_order import rebuild_scope_order, remember_verified_rebuild_plan
from app.rebuild_plan_protocol import assess_rebuild_plan_contract
from app.rebuild_plan_storage import load_rebuild_record
from app.source_function_inventory import source_function_inventory
from app.source_preservation import check_source_functions
from app.website_validation import SiteValidationError


def require_phase_findings(progress, phase):
    issues = [issue for entry in progress.state.get("round_findings", []) if entry["phase"] == phase for issue in entry["feedback"].get("issues", [])]
    if issues:
        raise SiteValidationError({"step": "pipeline-phase", "issues": issues})


def check_captured_source(progress):
    require_phase_findings(progress, 0)
    source = progress.state.get("source", {"pages": []})
    if not progress.brief.get("update_request_id"):
        check_source_functions(source)
    inventory = source_function_inventory(source)
    if not source.get("pages") or not inventory["capture_complete"]:
        raise ValueError("Originalseiten oder erfasste Bedienzustände sind unvollständig")
    return {"capture": "PASSED"}


def check_rebuild_contract(progress):
    require_phase_findings(progress, 1)
    if progress.brief.get("update_request_id"):
        if not progress.state.get("update_plan", {}).get("request"):
            raise ValueError("Autorisierter Änderungsplan fehlt")
        return {"planning": "PASSED"}
    state = progress.state.get("rebuild_plan", {})
    if not state.get("materials"):
        raise ValueError("Nachbauplanung fehlt")
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    contexts = current_rebuild_contexts(progress.state, catalogue, state["materials"])
    issues = []
    for index in rebuild_scope_order(contexts):
        key = "global" if index is None else str(index)
        try:
            context = contexts.page(index)
            record = load_rebuild_record(progress.build_id, context, state.get("pages", {}).get(key))
            if record is None:
                raise ValueError("Nachbauplan fehlt")
            remember_verified_rebuild_plan(contexts, context, record, progress.build_id)
            assess_rebuild_plan_contract(record["plan"], context)
            if record.get("blockers"):
                raise ValueError(str(record["blockers"])[:4000])
        except (ValueError, KeyError, TypeError, OSError) as error:
            issues.append({"path": key, "code": "rebuild-plan-invalid", "message": str(error)[:4000]})
    if issues:
        raise SiteValidationError({"step": "planning", "issues": issues})
    return {"planning": "PASSED"}
