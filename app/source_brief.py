import json
from collections import Counter

from app.rebuild_static_aliases import planned_alias_entries
from app.source_page_scope import original_page_path
from app.source_routes import page_routes

shared_fields = ("links", "media", "forms", "interactive_elements", "scripts")


def expanded_source(source):
    shared = source.get("shared_values", {})
    pages = []
    for page in source["pages"]:
        expanded = dict(page)
        for field in shared_fields:
            expanded[field] = [shared[entry["source_ref"]] if set(entry) == {"source_ref"} else entry for entry in page.get(field, [])]
        pages.append(expanded)
    return {**{key: value for key, value in source.items() if key != "shared_values"}, "pages": pages}


def compact_source(source):
    records = [entry for page in source["pages"] for field in shared_fields for entry in page.get(field, [])]
    keys = [json.dumps(entry, sort_keys=True, ensure_ascii=True) for entry in records]
    counts = Counter(keys)
    shared = {key: str(index) for index, key in enumerate(dict.fromkeys(key for key in keys if counts[key] > 1 and len(key) > 64))}
    if not shared:
        return source
    pages = []
    for page in source["pages"]:
        compact = dict(page)
        for field in shared_fields:
            compact[field] = []
            for entry in page.get(field, []):
                key = json.dumps(entry, sort_keys=True, ensure_ascii=True)
                compact[field].append({"source_ref": shared[key]} if key in shared else entry)
        pages.append(compact)
    return {**source, "pages": pages, "shared_values": {identifier: json.loads(key) for key, identifier in shared.items()}}


def repair_source(source, feedback, media_plan=(), review=None):
    if len(source["pages"]) <= 12:
        return compact_source(source)
    routes = page_routes(source)
    paths = {issue["path"] for issue in feedback.get("issues", []) if isinstance(issue.get("path"), str)}
    page_paths = {original_page_path(path) for path in paths}
    indices = {issue["source_page"] for issue in feedback.get("issues", []) if type(issue.get("source_page")) is int}
    indices.update(index for index, page in enumerate(source["pages"]) if routes[page["url"]] in page_paths)
    aliases = planned_alias_entries(review, source, routes)
    indices.update(index for index, plan in aliases.items() if any(entry["file"] in paths for entry in plan["entries"]))
    media = {entry["url"] for entry in media_plan if entry["path"] in paths}
    related = [
        index
        for index, page in enumerate(source["pages"])
        if any(entry.get("url") in media for field in ("media", "links") for entry in page.get(field, []))
    ]
    indices.update(related[:12])
    if not indices:
        indices.update(range(min(12, len(source["pages"]))))
    selected = [{**page, "source_page_index": index} for index, page in enumerate(source["pages"]) if index in indices]
    return compact_source({**source, "pages": selected})
