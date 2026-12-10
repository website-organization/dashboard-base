from app.generation_capacity import prepare_generation_capacity
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_source_projection import apply_original_projection, native_original_projection, planned_original_source
from app.source_audit_execution import prepare_original_audit
from app.source_booklet_archive import prepare_linked_booklets
from app.source_booklet_browser import prepare_booklet_browser
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_document_intents import prepare_document_intents
from app.source_downloads import prepare_source_downloads
from app.source_information_conflict import ImageInformationConflict, information_correction
from app.source_interaction_preparation import prepare_interaction_bindings
from app.source_map_menu_browser import prepare_map_menu_browser
from app.source_map_preparation import prepare_map_bindings
from app.source_media_preparation import prepare_source_media
from app.source_model_archive import prepare_model_viewer_documents
from app.source_model_assets import prepare_model_assets
from app.source_model_browser import prepare_model_browser
from app.source_model_labels import prepare_model_labels
from app.source_original_downloads import prepare_original_downloads
from app.source_original_information import prepare_original_information
from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_preparation import prepare_panorama_bindings
from app.source_resource_preparation import prepare_source_resources
from app.source_umap_backup import prepare_missing_umap_backups


def prepare_original_inputs(progress, workspace):
    from app.pipeline_round_actions import run_round_action

    def information():
        try:
            prepare_original_information(progress)
        except ImageInformationConflict as error:
            raise information_correction(progress, error) from error

    actions = {
        "original_resources": lambda: prepare_source_resources(progress, workspace.root),
        "original_map_backups": lambda: prepare_missing_umap_backups(progress),
        "original_booklets": lambda: prepare_linked_booklets(progress, workspace.root),
        "original_booklet_browser": lambda: prepare_document_intents(progress, "booklet")
        if progress.state.get("source_intent_policy") == 1
        else prepare_booklet_browser(progress, workspace.root),
        "original_model_documents": lambda: prepare_model_viewer_documents(progress, workspace.root),
        "original_model_assets": lambda: prepare_model_assets(progress),
        "original_model_labels": lambda: prepare_model_labels(progress),
        "original_model_browser": lambda: prepare_document_intents(progress, "model")
        if progress.state.get("source_intent_policy") == 1
        else prepare_model_browser(progress, workspace.root),
        "original_browser": lambda: prepare_original_audit(progress),
        "original_maps": lambda: None if progress.state.get("source_intent_policy") == 1 else prepare_map_menu_browser(progress, workspace.root),
        "original_catalogue": lambda: prepare_original_catalogue(progress),
        "original_information": information,
        "original_downloads": lambda: prepare_original_downloads(progress),
    }
    for name, action in actions.items():
        run_round_action(progress, 0, name, action)


def prepare_initial_media(progress, workspace, repository=None):
    from app.pipeline_round_actions import run_round_action

    catalogue = run_round_action(progress, 2, "media_catalogue", lambda: prepare_original_catalogue(progress))
    actions = {
        "source_media": lambda: prepare_source_media(progress, workspace),
        "source_downloads": lambda: prepare_source_downloads(progress, workspace),
        "panorama_media": lambda: prepare_panorama_media(progress, workspace),
        "panorama_bindings": lambda: prepare_panorama_bindings(progress, workspace, repository),
        "catalog_bindings": lambda: prepare_catalog_bindings(progress, workspace, repository, catalogue),
        "map_bindings": lambda: prepare_map_bindings(progress, workspace, repository),
        "interaction_bindings": lambda: prepare_interaction_bindings(progress, workspace, repository),
        "generation_capacity": lambda: prepare_generation_capacity(
            progress,
            workspace,
            planned_original_source(progress.state)
            if progress.state.get("pipeline", {}).get("policy", 1) >= 2
            else apply_original_projection(progress.state["source"], native_original_projection(progress.state["source"], catalogue)),
        ),
    }
    for name, action in actions.items():
        run_round_action(progress, 2, name, action)
