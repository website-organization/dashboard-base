from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_downloads import prepare_source_downloads
from app.source_media_preparation import prepare_source_media
from app.source_panorama_media import prepare_panorama_media
from app.source_panorama_preparation import prepare_panorama_bindings


def prepare_initial_media(progress, workspace):
    prepare_source_media(progress, workspace)
    prepare_source_downloads(progress, workspace)
    prepare_panorama_media(progress, workspace)
    prepare_panorama_bindings(progress, workspace)
    prepare_catalog_bindings(progress, workspace)
