import json
from collections import Counter, defaultdict


def describe_source_content(source):
    groups = defaultdict(list)
    for page in source["pages"]:
        groups[page.get("language", "").casefold()].append(page)
    descriptions = {}
    for pages in groups.values():
        if len(pages) < 4:
            continue
        frequency = Counter(value for page in pages for value in set(page["text"]))
        shared = {value for value, count in frequency.items() if count >= len(pages) * 0.8}
        media_frequency = Counter(address for page in pages for address in {item["url"] for item in page["media"]})
        functions = Counter(
            (field, value)
            for page in pages
            for field in ("interactive_elements", "scripts")
            for value in {json.dumps(item, sort_keys=True) for item in page.get(field, [])}
        )
        for page in pages:
            distinct = [value for value in page["text"] if value not in shared]
            unique_media = any(media_frequency[entry["url"]] < len(pages) * 0.8 for entry in page["media"])
            extensions = (".pdf", ".zip", ".doc", ".docx", ".xls", ".xlsx")
            downloads = any(link["url"].split("?", 1)[0].lower().endswith(extensions) for link in page["links"])
            interactive = any(
                functions[field, json.dumps(item, sort_keys=True)] < len(pages) * 0.8
                for field in ("interactive_elements", "scripts")
                for item in page.get(field, [])
            )
            if page["forms"] or unique_media or downloads or interactive or sum(map(len, distinct)) >= 40:
                continue
            descriptions[page["url"]] = "SPARSE" if distinct else "NAVIGATION_ONLY"
    return {
        **source,
        "pages": [{**page, **({"content_state": descriptions[page["url"]]} if page["url"] in descriptions else {})} for page in source["pages"]],
    }
