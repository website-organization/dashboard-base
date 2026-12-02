from copy import deepcopy
from uuid import uuid4

from app.pipeline_failure_types import external_failure, round_failures
from app.pipeline_round_actions import finish_pipeline_phase, record_round_action
from app.website_correction_schema import inspection_areas
from app.website_inspection_area import inspect_current_area
from app.website_iteration_context import iteration_phase_context, iteration_phase_results, record_iteration_area
from app.website_pipeline_state import pipeline_phase


def inherited_inspection_findings(context, area):
    phases = {"capture": [0], "mapping": [6], "page_plans": [1], "overall_plan": [5, 1], "implementation": [2]}
    findings = []
    for phase in phases[area]:
        findings.extend(deepcopy(context["results"].get(str(phase), {}).get("findings", [])))
    return findings


def inspect_iteration(progress, workspace, browser_check):
    pipeline_phase(progress, 4)
    context = iteration_phase_context(progress, 4)
    saved = iteration_phase_results(progress.state).get("4", {})
    areas = deepcopy(saved.get("areas", {}))
    for area, label in inspection_areas.items():
        if area in areas:
            continue
        record_round_action(progress, 4, "inspection:" + area, "RUNNING")
        inherited = inherited_inspection_findings(context, area)
        for finding in inherited:
            finding.setdefault("id", uuid4().hex)
        try:
            if area == "implementation":
                result = browser_check(context, workspace, inherited)
            else:
                result = inspect_current_area(context, area, label, inherited)
        except round_failures as error:
            if external_failure(error):
                raise
            message = "Teilbereich konnte nicht vollständig geprüft werden: " + str(error)
            finding = {"id": uuid4().hex, "status": "OPEN", "problem": message, "evidence": message, "expected": "Vollständige aktuelle Prüfung"}
            result = {"status": "FAILED", "findings": [*inherited, finding], "evidence": message}
        areas[area] = result
        record_iteration_area(progress, area, result, {"areas": areas, "instructions": context["instructions"]})
    finish_pipeline_phase(progress, 4)
    return {"areas": areas, "instructions": context["instructions"]}
