from copy import deepcopy

from app.assessment_context import phase_assessments
from app.original_catalogue_storage import load_original_catalogue
from app.source_capture_build import prepare_source_capture
from app.source_function_inventory import inventory_digest
from app.source_initial_media import prepare_original_inputs
from app.source_process import collect_public_source
from app.website_design_images import design_visual_inputs
from app.website_initial_phases import captured_iteration_data
from app.website_phase_patches import corrected_phase_data
from app.website_planning_state import save_stage
from app.website_planning_validation import validate_design, validate_mapping
from app.website_project_implementation import implement_project

phase_stage_names = {5: "DESIGN", 6: "MAPPING"}


def corrected_iteration_phase(progress, workspace, repository, phase):
    context = progress.context
    baseline = next((entry.get("context_data", {}) for entry in context["instructions"] if "context_data" in entry), {})
    changed = any(entry["finding_ids"] for entry in context["instructions"])
    if phase == 2:
        return implement_project(progress, workspace), []
    if phase == 0 and changed:
        source = baseline.get("source", {})
        address = source.get("source_url")
        if not address:
            raise ValueError("Erfassungskorrektur benötigt ihre Originaladresse in den Korrekturanweisungen")
        progress.brief = {"source_url": address, "slug": workspace.slug, "independent_website": True}
        with phase_assessments(context):
            if "source" not in progress.state:
                prepare_source_capture(progress, workspace, repository, workspace.root, collect_public_source)
            prepare_original_inputs(progress, workspace)
        return captured_iteration_data(progress), []
    visual_context, images = design_visual_inputs(progress) if phase == 5 else ({}, ())
    data, findings = (deepcopy(baseline), []) if phase == 0 else corrected_phase_data(context, visual_context=visual_context, image_documents=images)
    if phase == 5:
        stage = {"round": context["round"], "status": "RUNNING", "data": {}}
        save_stage(progress, "DESIGN", stage, draft_response=deepcopy(data["design"]))
        validate_design(data["design"])
    if phase == 6:
        source = progress.state["source"]
        catalogue = progress.state.get("original_catalogue", {})
        if not source or not catalogue:
            raise ValueError("Mapping benötigt die Erfassung derselben Schleife")
        catalogue = load_original_catalogue(progress.state, progress.build_id)
        validate_mapping({"elements": list(data["mapping"]["elements"].values())}, catalogue["items"])
    if phase in phase_stage_names:
        name = phase_stage_names[phase]
        field = {5: "design", 6: "mapping"}[phase]
        stage = {"round": context["round"], "status": "COMPLETED", "data": data[field], "data_sha256": inventory_digest(data[field])}
        stages = {**progress.state.get("website_planning", {}), name: stage}
        progress.save("WEBSITE_" + name, website_planning=stages)
    if phase == 0:
        progress.save("SOURCE_READY", **{**data.get("state", {}), "source": data["source"]})
    return {key: value for key, value in data.items() if key != "state"}, findings
