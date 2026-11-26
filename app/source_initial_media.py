from app.database import database
from app.generation_capacity import prepare_generation_capacity
from app.media_process import MediaUnavailable
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_audit_execution import prepare_original_audit
from app.source_booklet_archive import prepare_linked_booklets
from app.source_booklet_browser import prepare_booklet_browser
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_downloads import prepare_source_downloads
from app.source_errors import SourceUnavailable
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
from app.source_panorama_quality import prepare_panorama_quality
from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.source_resource_preparation import prepare_source_resources
from app.website_form_transfer import transferred_source


def prepare_original_inputs(progress, workspace):
    try:
        prepare_source_resources(progress, workspace.root)
        resume_stage = progress.state.get("stage", "SOURCE_FILES_READY")
        prepare_linked_booklets(progress, workspace.root)
        prepare_booklet_browser(progress, workspace.root)
        prepare_model_viewer_documents(progress, workspace.root)
        prepare_model_assets(progress)
        prepare_model_labels(progress)
        prepare_model_browser(progress, workspace.root)
        if progress.state.get("stage") == "SOURCE_RESOURCES" and resume_stage != "SOURCE_RESOURCES":
            progress.save("SOURCE_FILES_READY")
            if resume_stage != "SOURCE_FILES_READY":
                progress.save(resume_stage)
    except (SourceUnavailable, ValueError) as error:
        database.session.rollback()
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_resources")
        raise SourceFunctionUnavailable("Originaldateisicherung benötigt eine Klärung: " + str(error)) from error
    prepare_original_audit(progress)
    try:
        prepare_map_menu_browser(progress, workspace.root)
    except (OSError, SourceUnavailable, ValueError) as error:
        reason = "Bedienprüfung der ursprünglichen Kartenmenüs benötigt eine Klärung: " + str(error)
        progress.save("SOURCE_REVIEW", source_review=reason[:2000], source_review_step="original_maps")
        raise SourceFunctionUnavailable(reason) from error
    prepare_original_catalogue(progress)
    try:
        prepare_original_information(progress)
    except ImageInformationConflict as error:
        raise information_correction(progress, error) from error
    except MediaUnavailable as error:
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_information")
        raise SourceFunctionUnavailable(str(error)) from error
    try:
        prepare_original_downloads(progress)
    except (MediaUnavailable, ValueError) as error:
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_downloads")
        raise SourceFunctionUnavailable(str(error)) from error
    try:
        check_source_functions(transferred_source(progress))
    except SourceFunctionUnavailable as error:
        progress.save("SOURCE_REVIEW", source_review=str(error), source_review_step="original_functions")
        raise


def prepare_initial_media(progress, workspace, repository=None):
    catalogue = prepare_original_catalogue(progress)
    prepare_source_media(progress, workspace)
    prepare_source_downloads(progress, workspace)
    prepare_panorama_media(progress, workspace)
    prepare_panorama_quality(progress, workspace)
    prepare_panorama_bindings(progress, workspace, repository)
    prepare_catalog_bindings(progress, workspace, repository, catalogue)
    prepare_map_bindings(progress, workspace, repository)
    prepare_interaction_bindings(progress, workspace, repository)
    source = progress.state["source"]
    prepare_generation_capacity(progress, workspace, apply_original_projection(source, native_original_projection(source, catalogue)))
