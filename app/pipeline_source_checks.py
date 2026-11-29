from copy import deepcopy

from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_plan_blockers import incomplete_plan_endings, rebuild_scope_blockers
from app.rebuild_plan_execution import current_rebuild_contexts
from app.rebuild_plan_order import rebuild_scope_order, remember_verified_rebuild_plan
from app.rebuild_plan_protocol import assess_rebuild_plan_contract
from app.rebuild_plan_storage import load_rebuild_record
from app.source_function_inventory import source_function_inventory
from app.source_interaction_program import interaction_program_sha256
from app.source_preservation import check_source_functions
from app.update_interaction_capture import update_interactions_complete
from app.website_form_transfer import transferred_source
from app.website_validation import SiteValidationError


def rebuild_contract_issue(key, error, context):
    issue = {"path": key, "code": "rebuild-plan-invalid", "message": str(error)[:4000]}
    markup = (context or {}).get("prepared_materials", {}).get("original_hidden_media_markup")
    if markup:
        issue["original_html_evidence"] = deepcopy(markup)
        issue["evidence_instruction"] = "Gleiche die beanstandete Planangabe mit den beigefügten gesicherten Original-HTML-Attributen ab."
    return issue


def check_captured_source(progress):
    source = progress.state.get("source", {"pages": []})
    if not progress.brief.get("update_request_id"):
        check_source_functions(transferred_source(progress, projected=False))
    if source.get("capture_pending") or source.get("capture_findings"):
        raise ValueError("Originalerfassung benötigt Ergänzungen: " + str(source.get("capture_pending", source.get("capture_findings")))[:3000])
    inventory = source_function_inventory(source)
    if not source.get("pages") or not inventory["capture_complete"]:
        raise ValueError("Originalseiten oder erfasste Bedienzustände sind unvollständig")
    missing = [
        str(index)
        for index in range(len(source["pages"]))
        if progress.state.get("original_audit", {}).get("pages", {}).get(str(index), {}).get("interaction_complete") is not True
    ]
    if progress.brief.get("update_request_id"):
        if not update_interactions_complete(progress.state):
            raise ValueError("Bedienzustände des unveränderten Update-Ausgangsstands sind noch nicht vollständig erfasst")
    elif progress.state.get("original_audit", {}).get("interaction_program_sha256") != interaction_program_sha256():
        raise ValueError("Originalbedienung wurde mit einem anderen Erfassungsprogramm gesichert")
    elif missing:
        raise ValueError("Allgemeine Originalzustände sind noch nicht vollständig abgearbeitet: " + ", ".join(missing))
    return {"capture": "PASSED"}


def check_rebuild_contract(progress):
    if progress.brief.get("update_request_id"):
        if not progress.state.get("update_plan", {}).get("request"):
            raise ValueError("Autorisierter Änderungsplan fehlt")
        plan = progress.state["update_plan"]
        expected = set(progress.state.get("update_source", progress.state["source"]).get("documents", {}))
        paths = [entry.get("path") for entry in plan.get("pages", [])]
        if not expected <= set(paths) or len(paths) != len(set(paths)):
            raise SiteValidationError({"step": "planning", "issues": [{"path": "Website", "code": "update-plan-invalid"}]})
        return {"planning": "PASSED"}
    state = progress.state.get("rebuild_plan", {})
    if not state.get("materials"):
        raise ValueError("Nachbauplanung fehlt")
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    contexts = current_rebuild_contexts(progress.state, catalogue, state["materials"])
    issues = []
    for index in rebuild_scope_order(contexts):
        key = "global" if index is None else str(index)
        context = None
        try:
            context = contexts.page(index)
            record = load_rebuild_record(progress.build_id, context, state.get("pages", {}).get(key))
            if record is None:
                raise ValueError("Nachbauplan fehlt")
            remember_verified_rebuild_plan(contexts, context, record, progress.build_id)
            assess_rebuild_plan_contract(record["plan"], context)
            endings = incomplete_plan_endings(record["plan"])
            if endings:
                raise ValueError(str(endings)[:4000])
            blockers = rebuild_scope_blockers(record, context)
            if blockers:
                raise ValueError(str(blockers)[:4000])
        except (ValueError, KeyError, TypeError, OSError) as error:
            issues.append(rebuild_contract_issue(key, error, context))
    if issues:
        raise SiteValidationError({"step": "planning", "issues": issues})
    return {"planning": "PASSED"}
