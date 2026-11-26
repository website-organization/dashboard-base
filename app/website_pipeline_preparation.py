from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_function_components import shared_function_components
from app.source_initial_media import prepare_initial_media, prepare_original_inputs
from app.source_rebuild_gate import require_original_rebuild_plan
from app.website_form_inheritance import inherit_form_backend
from app.website_pipeline_state import pipeline_phase


def prepare_pipeline_round(progress, workspace, repository):
    pipeline_phase(progress, 0)
    inherit_form_backend(progress)
    prepare_original_inputs(progress, workspace)
    pipeline_phase(progress, 1)
    rebuild = prepare_rebuild_plans(progress, workspace, shared_function_components(repository.root))
    require_original_rebuild_plan(progress, rebuild["materials"])
    pipeline_phase(progress, 2)
    prepare_initial_media(progress, workspace, repository)
