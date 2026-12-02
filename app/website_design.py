from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_original_materials import original_planning_materials
from app.website_planning_instructions import design_instructions
from app.website_planning_materials import store_planning_materials
from app.website_planning_schema import design_schema
from app.website_planning_state import begin_stage, finish_stage, planning_corrections, planning_response
from app.website_planning_validation import validate_design


def prepare_website_design(progress, workspace, components):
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
    result = validate_design(planning_response(progress, design_instructions, design_schema(), context))
    if workspace.fingerprint() != fingerprint:
        raise ValueError("Design darf keine Website-Dateien erzeugen oder verändern")
    return finish_stage(progress, "DESIGN", stage, result)
