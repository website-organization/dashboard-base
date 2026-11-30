from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.rebuild_correction_findings import planning_corrections
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_function_components import shared_function_components
from app.source_initial_media import prepare_initial_media, prepare_original_inputs
from app.website_form_inheritance import inherit_form_backend
from app.website_pipeline_state import pipeline_phase


def begin_pipeline_round(progress):
    pipeline = progress.state.get("pipeline", {})
    rounds = pipeline.get("rounds", [])
    if not rounds or rounds[-1]["number"] != pipeline.get("round"):
        pipeline_phase(progress, 0)
    elif not rounds[-1].get("phases", {}).get(str(pipeline.get("phase", 0)), {}).get("started_at"):
        pipeline_phase(progress, pipeline.get("phase", 0))
    if progress.state.get("round_actions_started") != progress.state["pipeline"]["round"]:
        progress.save("PIPELINE_ROUND_STARTED", round_findings=[], round_actions_started=progress.state["pipeline"]["round"])


def prepare_pipeline_round(progress, workspace, repository, capture=None):
    begin_pipeline_round(progress)
    phase = progress.state["pipeline"]["phase"]
    if phase == 0 and capture:
        run_round_action(progress, 0, "source_capture", capture)
    if not progress.state.get("source", {}).get("pages"):
        finish_pipeline_phase(progress, 0, "Keine lesbaren Originalseiten erfasst")
        pipeline_phase(progress, 1)
        finish_pipeline_phase(progress, 1, "Planung benötigt erfasste Originalseiten")
        pipeline_phase(progress, 2)
        finish_pipeline_phase(progress, 2, "Umsetzung benötigt erfasste Originalseiten")
        return False
    if phase == 0:
        run_round_action(progress, 0, "form_backend", lambda: inherit_form_backend(progress))
        run_round_action(progress, 0, "original_inputs", lambda: prepare_original_inputs(progress, workspace))
        finish_pipeline_phase(progress, 0)
    if phase <= 1:
        pipeline_phase(progress, 1)
        run_round_action(progress, 1, "shared_dependencies", repository.prepare)
        progress.save("REBUILD_CORRECTIONS", rebuild_plan_corrections=planning_corrections(progress.state))
        run_round_action(progress, 1, "rebuild_plan", lambda: prepare_rebuild_plans(progress, workspace, shared_function_components(repository.root)))
        finish_pipeline_phase(progress, 1)
    if phase <= 2:
        pipeline_phase(progress, 2)
        run_round_action(progress, 2, "media_preparation", lambda: prepare_initial_media(progress, workspace, repository))
    return True
