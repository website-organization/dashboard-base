from app.original_catalogue_storage import load_original_catalogue
from app.pipeline_round_actions import record_round_action
from app.rebuild_original_materials import original_planning_materials
from app.website_design_images import design_visual_inputs
from app.website_design_value import prepare_design_value
from app.website_planning_materials import store_planning_materials
from app.website_planning_schema import design_schema
from app.website_planning_state import begin_stage, finish_stage, planning_corrections, planning_response
from app.website_planning_validation import validate_design
from app.website_project_agents import project_agent_instructions


def prepare_website_design(progress, workspace, components):
    design_instructions = project_agent_instructions(workspace, 5)
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    materials = original_planning_materials(progress, workspace, components, catalogue)
    context = {
        "brief": progress.brief,
        "capture": {key: value for key, value in progress.state.items() if key == "source" or key.startswith("original_")},
        "catalogue": catalogue,
        "materials": materials,
        "previous_findings": planning_corrections(progress.state, "DESIGN"),
    }
    stage = begin_stage(progress, "DESIGN", context)
    store_planning_materials(progress, materials)
    if stage["status"] == "COMPLETED":
        return stage
    fingerprint = workspace.fingerprint()
    visual_context, images = design_visual_inputs(progress)
    assessment = prepare_design_value(progress, design_instructions, {**context, **visual_context}, images)
    record_round_action(progress, 5, "design_plan", "RUNNING")
    result = planning_response(
        progress,
        design_instructions,
        design_schema(),
        {**context, **visual_context, "approved_value_assessment": assessment},
        stage_name="DESIGN",
        image_documents=images,
    )
    stage = progress.state["website_planning"]["DESIGN"]
    result = validate_design(result)
    if workspace.fingerprint() != fingerprint:
        raise ValueError("Design darf keine Website-Dateien erzeugen oder verändern")
    record_round_action(progress, 5, "design_plan", "COMPLETED")
    return finish_stage(progress, "DESIGN", stage, result)
