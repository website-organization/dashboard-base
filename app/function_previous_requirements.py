from flask import g

from app.function_inventory import function_inventory
from app.function_rebuild_plan import function_rebuild_plan
from app.function_reuse_history import previous_function_review
from app.function_reuse_requirements import planning_requirements
from app.function_shared_requirements import shared_page_requirements
from app.rebuild_source_projection import planned_original_source


def planning_requirement_matches(progress, key, current, saved):
    previous = saved.get("requirement_inputs", {}).get(key)
    if previous is None:
        previous = previous_planning_requirements(progress.build_id, progress.state, int(key))
    return previous == current and not progress.state.get("function_planning_corrections", {}).get(key)


def previous_planning_requirements(build_id, review, page_index):
    previous = previous_function_review(build_id, review)
    if not previous.get("source") or not previous.get("rebuild_plan"):
        return None
    key = build_id, review.get("pipeline", {}).get("round"), page_index
    cache = g.setdefault("previous_planning_requirements", {})
    if key in cache:
        return cache[key]
    try:
        pages = function_inventory(previous)["pages"]
        page = next(entry for entry in pages if entry["source_page"] == page_index)
        original = planned_original_source(previous)["pages"][page_index]
        urls = {entry["url"] for entry in original.get("media", [])}
        facts = [
            {key: entry[key] for key in ["url", "source_urls", "source_information"] if key in entry}
            for entry in previous.get("media_library", [])
            if entry.get("source_information") and urls & {entry["url"], *entry.get("source_urls", [])}
        ]
        from app.source_download_urls import source_download_urls

        download_urls = set(source_download_urls({"pages": [original]}))
        downloads = [entry for entry in previous.get("source_downloads", []) if entry["url"] in download_urls]
        cache[key] = planning_requirements(
            page, original, facts, downloads, function_rebuild_plan(previous, page_index), shared_page_requirements(previous)
        )
    except (ValueError, KeyError, TypeError, OSError, StopIteration):
        cache[key] = None
    return cache[key]
