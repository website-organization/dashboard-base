from app.pipeline_round_actions import run_round_action
from app.source_text_formatting import format_project_files
from app.website_implementation_parallel import implement_pages_in_parallel
from app.website_media_orders import require_media_bindings
from app.website_planning_state import require_stage
from app.website_project_materials import prepare_project_materials
from app.website_snapshot import saved_response


def implement_project(progress, workspace):
    mapping = require_stage(progress, "MAPPING")
    require_media_bindings(mapping.get("media_orders", []), progress.state.get("prepared_media_bindings", []))
    source = prepare_project_materials(progress)
    pages = progress.state["website_planning"]["DESIGN"]["data"]["pages"]
    implement_pages_in_parallel(progress, workspace, source, pages)
    run_round_action(progress, 2, "source_formatting", lambda: format_project_files(workspace, workspace.inventory()))
    progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state.get("base_names", [])))
    return {"files": workspace.snapshot(), "source_downloads": progress.state.get("source_downloads", [])}
