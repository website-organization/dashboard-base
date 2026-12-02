from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_report import acceptance_report
from app.acceptance_static import check_built_sources
from app.acceptance_static_plan import prepare_static_acceptance_plan
from app.build_website_artifacts import pipeline_workspace, receive_website_artifact
from app.media_cache import media_assets, restore_cached_media
from app.pipeline_round_actions import finish_pipeline_phase, record_round_finding, round_failures, run_round_action
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_function_components import shared_function_components
from app.source_initial_media import prepare_initial_media
from app.website_pipeline_implementation import finish_remaining_update, implement_initial_website
from app.website_pipeline_phases import phase_order, phase_position
from app.website_pipeline_state import pipeline_phase
from app.website_snapshot import saved_response


def finish_executable_round(progress, repository, directory):
    phase = progress.state["pipeline"]["phase"]
    position = phase_position(progress.state["pipeline"])
    if position >= phase_position(progress.state["pipeline"], 4):
        return
    with pipeline_workspace(progress, repository.slug, repository.site if repository.site.exists() else None, directory=directory) as workspace:
        if "response" in progress.state:
            run_round_action(progress, phase, "recover_candidate", lambda: workspace.apply(progress.state["response"]))
            run_round_action(progress, phase, "recover_media", lambda: restore_cached_media(progress, workspace))
        if phase != 2:
            finish_pipeline_phase(progress, phase)
        elif progress.brief.get("update_request_id"):
            finish_remaining_update(progress, workspace, repository)
        else:
            implement_initial_website(progress, workspace, repository, None, remaining=True)
        if progress.state["pipeline"].get("policy", 1) >= 2 and position < phase_position(progress.state["pipeline"], 2):
            for index in phase_order(progress.state["pipeline"])[position + 1 :]:
                if index == 2:
                    break
                pipeline_phase(progress, index)
                finish_pipeline_phase(progress, index, "Planungsgrundlage fehlt; Korrektur erfolgt in der nächsten Schleife")
            pipeline_phase(progress, 2)
            finish_pipeline_phase(progress, 2, "Aktueller vollständiger Planungsstand fehlt")
        elif phase < 2:
            if phase < 1:
                pipeline_phase(progress, 1)
                if progress.brief.get("update_request_id"):
                    from app.update_planning import prepare_update_plan

                    run_round_action(progress, 1, "update_plan", lambda: prepare_update_plan(progress, workspace))
                else:
                    run_round_action(
                        progress, 1, "rebuild_plan", lambda: prepare_rebuild_plans(progress, workspace, shared_function_components(repository.root))
                    )
                finish_pipeline_phase(progress, 1)
            pipeline_phase(progress, 2)
            if progress.brief.get("update_request_id"):
                from app.update_generation import generate_update_changes, update_attachments

                attachments = run_round_action(progress, 2, "update_attachments", lambda: update_attachments(progress, workspace)) or []
                run_round_action(progress, 2, "repository_setup", repository.prepare)
                run_round_action(
                    progress,
                    2,
                    "update_generation",
                    lambda: generate_update_changes(progress, workspace, attachments, progress.state.get("feedback")),
                )
                run_round_action(progress, 2, "media_materialization", lambda: media_assets(progress, workspace))
                run_round_action(progress, 2, "repository_receive", lambda: receive_website_artifact(progress, repository, workspace))
                run_round_action(
                    progress, 2, "snapshot", lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state["base_names"]))
                )
                finish_pipeline_phase(progress, 2)
            else:
                from app.website_generation import request_generation

                run_round_action(progress, 2, "media_preparation", lambda: prepare_initial_media(progress, workspace, repository))
                implement_initial_website(
                    progress, workspace, repository, lambda: request_generation(progress, workspace, progress.state.get("feedback"))
                )
        if position <= phase_position(progress.state["pipeline"], 3):
            try:
                prepare_release_plan(progress, repository, workspace)
            except round_failures as error:
                record_round_finding(progress, 3, "remaining_test_plan", error)
                plan = prepare_static_acceptance_plan(progress, workspace)
                progress.save("ACCEPTANCE_PLANNED", acceptance={**acceptance_report(progress.state), "plan": plan})
        if "plan" not in progress.state.get("acceptance", {}):
            plan = prepare_static_acceptance_plan(progress, workspace)
            progress.save("ACCEPTANCE_PLANNED", acceptance={**acceptance_report(progress.state), "plan": plan})
        pipeline_phase(progress, 4)
        checks = check_built_sources(progress, workspace, repository)
        progress.save("PREPARED", checks=checks)
