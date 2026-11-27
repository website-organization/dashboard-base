import json
from collections import Counter, defaultdict


def content_control(element):
    tag = element.get("tag", "").casefold()
    attributes = element.get("attributes", {})
    controls = {"button", "input", "select", "textarea", "details", "dialog", "canvas", "video", "audio", "output", "iframe", "object", "embed"}
    roles = {"button", "tab", "switch", "slider", "combobox", "textbox", "listbox", "tree"}
    if tag not in controls and attributes.get("role") not in roles:
        return None
    retained = {name: value for name, value in attributes.items() if name not in {"class", "style", "aria-current"}}
    return json.dumps({"tag": tag, "attributes": retained, "id": element.get("id"), "text": element.get("text", "")}, sort_keys=True)


def describe_source_content(source):
    groups = defaultdict(list)
    original_pages = [{key: value for key, value in page.items() if key != "content_state"} for page in source["pages"]]
    for page in original_pages:
        if not page["text"]:
            page["content_state"] = "SPARSE"
        groups[page.get("language", "").casefold()].append(page)
    for pages in groups.values():
        if len(pages) < 4:
            continue
        frequency = Counter(value for page in pages for value in set(page["text"]))
        shared = {value for value, count in frequency.items() if count >= len(pages) * 0.8}
        media_frequency = Counter(address for page in pages for address in {item["url"] for item in page["media"]})
        functions = Counter(value for page in pages for value in {content_control(item) for item in page.get("interactive_elements", [])} if value)
        link_frequency = Counter(address for page in pages for address in {item["url"] for item in page["links"]})
        for page in pages:
            distinct = [value for value in page["text"] if value not in shared]
            unique_media = any(media_frequency[entry["url"]] < len(pages) * 0.8 for entry in page["media"])
            extensions = (".pdf", ".zip", ".doc", ".docx", ".xls", ".xlsx")
            downloads = any(
                link["url"].split("?", 1)[0].lower().endswith(extensions) and link_frequency[link["url"]] < len(pages) * 0.8 for link in page["links"]
            )
            own_link = any(link.get("text", "").strip() and link_frequency[link["url"]] == 1 for link in page["links"])
            interactive = any(
                value and functions[value] < len(pages) * 0.8 for item in page.get("interactive_elements", []) if (value := content_control(item))
            )
            if (
                page["forms"]
                or page.get("panoramas")
                or page.get("embedded_maps")
                or page.get("catalog_states")
                or unique_media
                or downloads
                or own_link
                or interactive
                or sum(map(len, distinct)) >= 40
            ):
                continue
            page["content_state"] = "SPARSE" if distinct else "NAVIGATION_ONLY"
    return {**source, "pages": original_pages}
