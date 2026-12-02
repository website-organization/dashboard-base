from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.rebuild_correction_findings import planning_corrections
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_function_components import shared_function_components
from app.source_initial_media import prepare_initial_media, prepare_original_inputs
from app.website_design import prepare_website_design
from app.website_form_inheritance import inherit_form_backend
from app.website_mapping import prepare_website_mapping
from app.website_page_plans import prepare_website_page_plans
from app.website_pipeline_phases import phase_order, phase_position
from app.website_pipeline_state import pipeline_phase
from app.website_planning_generation import prepare_planned_generation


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
    position = phase_position(progress.state["pipeline"])
    if phase == 0 and capture:
        run_round_action(progress, 0, "source_capture", capture)
    if not progress.state.get("source", {}).get("pages"):
        for index in phase_order(progress.state["pipeline"])[position:]:
            pipeline_phase(progress, index)
            finish_pipeline_phase(progress, index, "Keine lesbaren Originalseiten erfasst")
            if index == 2:
                break
        return False
    if phase == 0:
        run_round_action(progress, 0, "form_backend", lambda: inherit_form_backend(progress))
        run_round_action(progress, 0, "original_inputs", lambda: prepare_original_inputs(progress, workspace))
        finish_pipeline_phase(progress, 0)
    if progress.state["pipeline"].get("policy", 1) >= 2:
        components = shared_function_components(repository.root)
        actions = (
            (5, "website_design", lambda: prepare_website_design(progress, workspace, components)),
            (6, "website_mapping", lambda: prepare_website_mapping(progress)),
        )
        for index, name, action in actions:
            if position <= phase_position(progress.state["pipeline"], index):
                pipeline_phase(progress, index)
                run_round_action(progress, index, name, action)
                finish_pipeline_phase(progress, index)
    if position <= phase_position(progress.state["pipeline"], 1):
        pipeline_phase(progress, 1)
        run_round_action(progress, 1, "shared_dependencies", repository.prepare)
        if progress.state["pipeline"].get("policy", 1) >= 2:
            run_round_action(progress, 1, "website_page_plans", lambda: prepare_website_page_plans(progress))
        progress.save("REBUILD_CORRECTIONS", rebuild_plan_corrections=planning_corrections(progress.state))
        run_round_action(progress, 1, "rebuild_plan", lambda: prepare_rebuild_plans(progress, workspace, shared_function_components(repository.root)))
        finish_pipeline_phase(progress, 1)
    if position <= phase_position(progress.state["pipeline"], 2):
        pipeline_phase(progress, 2)
        if progress.state["pipeline"].get("policy", 1) >= 2:
            run_round_action(progress, 2, "planned_generation", lambda: prepare_planned_generation(progress, workspace))
        run_round_action(progress, 2, "media_preparation", lambda: prepare_initial_media(progress, workspace, repository))
    return True
