from app.source_contact_groups import contact_text_groups
from app.source_download_pages import exported_html_page
from app.source_linked_text_groups import linked_text_groups
from app.source_text_structure_storage import source_text_groups


def source_text_options(state, page):
    policy, exported = state.get("text_section_policy"), exported_html_page(state, page)
    groups = [*source_text_groups(state, page), *linked_text_groups(page), *contact_text_groups(page)] if policy == 3 else []
    return {
        "constant_texts": state.get("text_constant_policy") == 1,
        "paragraph_markup": policy in {2, 3},
        "compact_wrappers": policy == 3 or exported,
        "maximum_text_lines": 60 if policy == 3 and not exported else 90,
        **({"keep_numbered_labels": True, "text_groups": groups} if policy == 3 else {}),
    }
