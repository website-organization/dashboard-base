from app.source_catalog_observations import refresh_catalog_observation_pages
from app.source_lightbox_observations import refresh_lightbox_observation_pages
from app.source_panorama_observations import refresh_panorama_observation_pages
from app.source_slider_observations import refresh_slider_observation_pages


def refresh_original_observation_pages(progress, state, source):
    if state.get("capture_scope") == "FUNCTION_INTENT":
        return []
    outdated = [
        *refresh_panorama_observation_pages(state, source),
        *refresh_slider_observation_pages(state, source),
        *refresh_lightbox_observation_pages(state, source),
        *refresh_catalog_observation_pages(state, source),
    ]
    if outdated and progress.state.get("original_catalogue"):
        progress.save("SOURCE_AUDIT", original_audit=state, original_catalogue=None, source_media_version=None)
    return outdated
