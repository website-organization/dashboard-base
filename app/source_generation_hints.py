from app.source_download_pages import exported_html_page
from app.source_maps import original_maps
from app.source_missing_images import missing_image_urls
from app.source_text_references import source_text_hints


def generation_text_hints(state, page, index):
    maps = original_maps(page)
    if maps:
        page = {**page, "map_replacements": maps}
    unavailable = {entry["url"] for entry in page.get("media", [])} & set(state.get("source_image_unavailable", {}))
    if unavailable:
        missing_image_urls(state)
        page = {
            **page,
            "media": [entry for entry in page["media"] if entry["url"] not in unavailable],
            "unavailable_media": [state["source_image_unavailable"][url] for url in sorted(unavailable)],
        }
    return source_text_hints(page, index, paragraph_markup=state.get("text_section_policy") == 2, compact_wrappers=exported_html_page(state, page))
