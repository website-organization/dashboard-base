from copy import deepcopy
from uuid import uuid4

from app.assessment_context import phase_assessments
from app.original_catalogue_storage import load_original_catalogue
from app.pipeline_failure_types import external_failure, round_failures
from app.pipeline_round_actions import finish_pipeline_phase, record_round_finding
from app.source_capture_policy import collects_function_intent
from app.website_capture_findings import capture_findings
from app.website_capture_reconciliation import reconcile_capture_findings
from app.website_corrected_phases import corrected_iteration_phase
from app.website_initial_phases import initial_iteration_phase
from app.website_iteration_context import iteration_phase_results, record_iteration_result
from app.website_mapping_functions import original_mapping_functions
from app.website_original_failure import classify_original_failures
from app.website_phase_progress import WebsitePhaseProgress
from app.website_pipeline_state import pipeline_phase
from app.website_planning_state import fail_planning_stage
from app.website_project_agents import project_agent_instructions

stage_names = {5: "DESIGN", 6: "MAPPING"}


def execute_project_phase(progress, workspace, repository, phase):
    number = progress.state["pipeline"]["round"]
    workspace.select_phase(number, phase)
    completed = iteration_phase_results(progress.state).get(str(phase))
    if completed:
        record = progress.state["pipeline"]["rounds"][-1]["phases"][str(phase)]
        if not record.get("finished_at"):
            finish_pipeline_phase(progress, phase, completed.get("data", {}).get("blocked_reason"))
        return completed
    pipeline_phase(progress, phase)
    scoped = WebsitePhaseProgress(progress, phase)
    mapping = scoped.state.get("website_planning", {}).get("MAPPING", {})
    if phase in {9, 2} and (mapping.get("status") != "COMPLETED" or mapping.get("round") != number):
        reason = "Nicht ausgeführt: Das Mapping dieses Durchlaufs ist nicht abgeschlossen. Zuerst das Mapping erneut versuchen."
        result = {
            "data": {"execution_status": "BLOCKED", "blocked_reason": reason},
            "findings": [],
            "instructions": scoped.context["instructions"],
        }
        record_iteration_result(progress, phase, result)
        progress.save("PHASE_COMPLETED", active_phase_data=None)
        finish_pipeline_phase(progress, phase, reason)
        return result
    data, findings = {}, []
    capture = None
    try:
        if number == 1 or progress.state["pipeline"].get("policy", 1) >= 5:
            with phase_assessments({"phase_rules": project_agent_instructions(workspace, phase)}):
                data = initial_iteration_phase(scoped, workspace, repository, phase)
        else:
            data, findings = corrected_iteration_phase(scoped, workspace, repository, phase)
        if phase == 0 and scoped.state.get("source", {}).get("pages") and not collects_function_intent(scoped.state):
            catalogue = load_original_catalogue(scoped.state, progress.build_id)
            data["functions"] = original_mapping_functions(scoped.state["source"], catalogue)
            capture = reconcile_capture_findings(scoped, data, catalogue, capture_findings(scoped.state))
            capture = classify_original_failures(scoped, data, capture)
    except round_failures as error:
        if external_failure(error):
            raise
        if phase in stage_names:
            fail_planning_stage(scoped, stage_names[phase], error)
        record_round_finding(progress, phase, "phase_execution", error)
        if phase == 0:
            data["source"] = deepcopy(scoped.state.get("source", {}))
            if not data["source"].get("source_url") and scoped.brief.get("source_url"):
                data["source"]["source_url"] = scoped.brief["source_url"]
    if phase in stage_names:
        field = {5: "design", 6: "mapping"}[phase]
        stage = scoped.state.get("website_planning", {}).get(stage_names[phase], {})
        data.setdefault(field, deepcopy(stage.get("data", {})))
    for entry in progress.state.get("round_findings", []):
        if entry["phase"] == phase:
            findings.extend(deepcopy(entry["feedback"].get("issues", [])))
    if phase == 0:
        findings.extend(capture if capture is not None else capture_findings(scoped.state))
    for finding in findings:
        finding.setdefault("id", uuid4().hex)
        finding.setdefault("status", "OPEN")
        finding.setdefault("problem", str(finding.get("message") or finding.get("reason") or finding.get("code") or "Offener Phasenbefund"))
        finding.setdefault("expected", str(finding.get("next_action") or "Phasenbefund anhand der aktuellen Vorgaben beheben"))
        finding.setdefault("evidence", str(finding.get("subject") or finding.get("path") or finding["problem"]))
    findings = list({finding["id"]: finding for finding in findings}.values())
    values = deepcopy(scoped.changed)
    if phase in stage_names and values.get("website_planning"):
        name = stage_names[phase]
        values["website_planning"] = {name: values["website_planning"][name]}
    result = {"data": {**data, "state": values}, "findings": findings, "instructions": scoped.context["instructions"]}
    record_iteration_result(progress, phase, result)
    progress.save("PHASE_COMPLETED", active_phase_data=None)
    finish_pipeline_phase(progress, phase)
    return result
