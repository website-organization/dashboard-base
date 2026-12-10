from copy import deepcopy

from app.source_function_inventory import inventory_digest
from app.source_page_groups import captured_goal_groups


def page_overview(page):
    result = {key: deepcopy(page[key]) for key in ("url", "title", "language", "aliases", "target_path") if key in page}
    result["_capture_counts"] = {key: len(page.get(key, [])) for key in ("text", "forms", "interactive_elements")}
    result.update(text=[], forms=[], interactive_elements=[])
    for key in ("links", "media", "scripts"):
        result[key] = [{"url": entry["url"]} for entry in page.get(key, []) if entry.get("url")]
    return result


def capture_overview(coordinator):
    pages, summaries = [], {}
    for index, group in enumerate(captured_goal_groups(coordinator.goals)):
        goal = group[0][1]
        state = goal["state"]
        source = state["source"]
        identity = state.get("original_snapshot", {}).get("source_sha256") or inventory_digest(source)
        if identity not in coordinator.overviews:
            coordinator.overviews[identity] = page_overview(source["pages"][0])
        page = {**coordinator.overviews[identity]}
        page["aliases"] = sorted({alias for _, entry in group for alias in entry["state"]["source"]["pages"][0].get("aliases", [])})
        pages.append(page)
        if summary := state.get("original_audit", {}).get("pages", {}).get("0"):
            summaries[str(index)] = deepcopy(summary)
    source = {"source_url": pages[0]["url"] if pages else coordinator.progress.brief["source_url"], "pages": pages, "capture_pending": []}
    return source, {"pages": summaries}
