from app.database import database
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_downloads import prepare_source_downloads
from app.source_errors import SourceUnavailable
from app.source_media_preparation import prepare_source_media
from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_preparation import prepare_panorama_bindings
from app.source_preservation import SourceFunctionUnavailable
from app.source_resource_preparation import prepare_source_resources


def prepare_initial_media(progress, workspace):
    try:
        prepare_source_resources(progress, workspace.root)
    except (SourceUnavailable, ValueError) as error:
        database.session.rollback()
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="original_resources")
        raise SourceFunctionUnavailable("Originaldateisicherung benötigt eine Klärung: " + str(error)) from error
    prepare_source_media(progress, workspace)
    prepare_source_downloads(progress, workspace)
    prepare_panorama_media(progress, workspace)
    prepare_panorama_bindings(progress, workspace)
    prepare_catalog_bindings(progress, workspace)
