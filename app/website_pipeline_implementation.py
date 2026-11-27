from app.generation_scope import pending_generation
from app.media_cache import media_assets
from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_interaction_preparation import prepare_interaction_bindings
from app.source_link_cleanup import prepare_source_links
from app.source_map_preparation import prepare_map_bindings
from app.source_panorama_preparation import prepare_panorama_bindings
from app.website_snapshot import saved_response


def implement_initial_website(progress, workspace, repository, generate):
    run_round_action(progress, 2, "repository_setup", repository.prepare)
    if "response" not in progress.state or progress.state.get("feedback") or pending_generation(progress.state):
        run_round_action(progress, 2, "generation", generate)
    actions = {
        "panorama_bindings": lambda: prepare_panorama_bindings(progress, workspace, repository),
        "catalog_bindings": lambda: prepare_catalog_bindings(progress, workspace, repository),
        "map_bindings": lambda: prepare_map_bindings(progress, workspace, repository),
        "interaction_bindings": lambda: prepare_interaction_bindings(progress, workspace, repository),
        "source_links": lambda: prepare_source_links(progress, workspace, saved_response),
        "media_materialization": lambda: media_assets(progress, workspace),
        "repository_receive": lambda: repository.receive(workspace),
        "snapshot": lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state["base_names"])),
    }
    for name, action in actions.items():
        run_round_action(progress, 2, name, action)
    finish_pipeline_phase(progress, 2)
