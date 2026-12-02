from app.agent_files import maximum_file_lines, maximum_line_characters
from app.source_text_options import source_text_options
from app.source_text_references import source_text_sections


def rebuild_text_delivery(review, source, page_index):
    if review.get("text_section_policy") != 3:
        return []
    selected = range(len(source["pages"])) if page_index is None else [page_index]
    result = []
    for index in selected:
        page = source["pages"][index]
        if any(binding["source_page"] == index for binding in review.get("catalog_bindings", [])):
            continue
        options = source_text_options(review, page)
        sections = source_text_sections(page, index, **options)
        if len(sections) > 1 or review.get("text_constant_policy") == 1:
            result.append(
                {
                    "source_page": index,
                    "policy": 3,
                    "text_constant_policy": review.get("text_constant_policy"),
                    "public_pages": "Eine kanonische URL; Textkonstanten werden beim Build eingesetzt",
                    "maximum_file_lines": maximum_file_lines,
                    "maximum_line_characters": maximum_line_characters,
                    "content_lines": options["maximum_text_lines"],
                    "layout_lines": maximum_file_lines - options["maximum_text_lines"],
                    "sections": sections,
                    **({"original_structure": record} if (record := review.get("source_text_structure", {}).get(page["url"])) else {}),
                }
            )
    return result
