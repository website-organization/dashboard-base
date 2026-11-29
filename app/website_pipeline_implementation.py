from app.build_website_artifacts import receive_website_artifact
from app.generation_scope import pending_generation
from app.media_cache import media_assets
from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_interaction_preparation import prepare_interaction_bindings
from app.source_link_cleanup import prepare_source_links
from app.source_map_preparation import prepare_map_bindings
from app.source_panorama_preparation import prepare_panorama_bindings
from app.website_snapshot import saved_response
from app.website_source_formatting import format_generated_sources
from app.working_preview_publish import publish_working_preview


def implement_initial_website(progress, workspace, repository, generate, remaining=False):
    records = progress.state["pipeline"]["rounds"][-1]["phases"]["2"].get("actions", [])
    attempted = {entry["name"] for entry in records if entry["status"] != "RUNNING"}

    def perform(name, action):
        if not remaining or name not in attempted:
            return run_round_action(progress, 2, name, action)
        return None

    perform("repository_setup", repository.prepare)
    if generate is not None and ("response" not in progress.state or progress.state.get("feedback") or pending_generation(progress.state)):
        perform("generation", generate)
    actions = {
        "panorama_bindings": lambda: prepare_panorama_bindings(progress, workspace, repository),
        "catalog_bindings": lambda: prepare_catalog_bindings(progress, workspace, repository),
        "map_bindings": lambda: prepare_map_bindings(progress, workspace, repository),
        "interaction_bindings": lambda: prepare_interaction_bindings(progress, workspace, repository),
        "source_links": lambda: prepare_source_links(progress, workspace, saved_response),
        "media_materialization": lambda: media_assets(progress, workspace),
        "source_formatting": lambda: format_generated_sources(progress, workspace, repository),
        "repository_receive": lambda: receive_website_artifact(progress, repository, workspace),
        "snapshot": lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state["base_names"])),
        "working_preview": lambda: publish_working_preview(progress, repository),
    }
    for name, action in actions.items():
        perform(name, action)
    finish_pipeline_phase(progress, 2)


def finish_remaining_update(progress, workspace, repository):
    records = progress.state["pipeline"]["rounds"][-1]["phases"]["2"].get("actions", [])
    attempted = {entry["name"] for entry in records if entry["status"] != "RUNNING"}
    actions = {
        "repository_setup": repository.prepare,
        "media_materialization": lambda: media_assets(progress, workspace),
        "repository_receive": lambda: receive_website_artifact(progress, repository, workspace),
        "snapshot": lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state.get("base_names", []))),
        "working_preview": lambda: publish_working_preview(progress, repository),
    }
    for name, action in actions.items():
        if name not in attempted:
            run_round_action(progress, 2, name, action)
    finish_pipeline_phase(progress, 2)
