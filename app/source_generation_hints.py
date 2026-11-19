from app.source_download_pages import exported_html_page
from app.source_text_references import source_text_hints


def generation_text_hints(state, page, index):
    return source_text_hints(page, index, paragraph_markup=state.get("text_section_policy") == 2, compact_wrappers=exported_html_page(state, page))
