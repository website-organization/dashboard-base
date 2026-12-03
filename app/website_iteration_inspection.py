from copy import deepcopy
from uuid import uuid4

from app.pipeline_round_actions import finish_pipeline_phase
from app.website_correction_schema import inspection_areas
from app.website_inspection_parallel import parallel_inspection
from app.website_iteration_context import iteration_phase_context, iteration_phase_results
from app.website_pipeline_state import pipeline_phase


def inherited_inspection_findings(context, area):
    phases = {"capture": [0], "mapping": [5, 6], "implementation": [2]}
    findings = []
    for phase in phases[area]:
        findings.extend(deepcopy(context["results"].get(str(phase), {}).get("findings", [])))
    owner = {"mapping": ("MAPPING", "DESIGN"), "implementation": ("IMPLEMENTATION",)}.get(area)
    if owner:
        findings = [finding for finding in findings if finding.get("owner", owner[0]) in owner]
        for result in context["results"].values():
            findings.extend(deepcopy(finding) for finding in result.get("findings", []) if finding.get("owner") in owner)
    return list({finding.get("id") or f"unidentified:{index}": finding for index, finding in enumerate(findings)}.values())


def inspect_iteration(progress, workspace, browser_check):
    pipeline_phase(progress, 4)
    context = iteration_phase_context(progress, 4)
    saved = iteration_phase_results(progress.state).get("4", {})
    areas = deepcopy(saved.get("areas", {})) if saved.get("sampling_policy") == 1 else {}
    if saved.get("sampling_policy") != 1:
        pipeline = deepcopy(progress.state["pipeline"])
        phase = pipeline["rounds"][-1]["phases"]["4"]
        phase["actions"] = [entry for entry in phase.get("actions", []) if entry["name"] != "inspection:overall_plan"]
        progress.save("PIPELINE_PHASE", pipeline=pipeline)
    inherited = {"labels": inspection_areas}
    for area in inspection_areas:
        inherited[area] = inherited_inspection_findings(context, area)
        for finding in inherited[area]:
            finding.setdefault("id", uuid4().hex)
    areas = parallel_inspection(progress, context, workspace, browser_check, areas, inherited)
    finish_pipeline_phase(progress, 4)
    return {"areas": areas, "instructions": context["instructions"], "sampling_policy": 1}
