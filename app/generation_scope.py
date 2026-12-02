import json

from app.generation_retry_pages import retry_page_indices
from app.probe_protocol import source_result
from app.rebuild_source_projection import planned_original_source
from app.rebuild_static_aliases import planned_alias_entries
from app.source_brief import compact_source
from app.source_generation_hints import generation_text_hints, source_text_options
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_pages
from app.source_routes import page_routes
from app.source_text_references import source_text_sections
from app.website_planning_routes import designed_generation_paths

generation_batch_size = 12
generation_batch_bytes = 128 * 1024


def pending_generation(state):
    source = state.get("source")
    pages = source.get("pages") if isinstance(source, dict) else None
    start = state.get("generation_next_page")
    start = 0 if start is None else start
    minimum = 0 if state.get("generation_strategy") == "SOURCE_REFERENCES" else generation_batch_size
    if state.get("pipeline", {}).get("policy", 1) >= 2:
        minimum = 0
    return (
        isinstance(pages, list)
        and minimum < len(pages) <= maximum_source_pages
        and type(start) is int
        and 0 <= start <= len(pages)
        and (start < len(pages) or bool(retry_page_indices(state)))
    )


def batch_context(state, source=None):
    if not pending_generation(state):
        raise ValueError("Offener Website-Abschnitt erforderlich")
    source = planned_original_source(state) if source is None else source
    start = state.get("generation_next_page") or 0
    retries = set(retry_page_indices(state)) if start >= len(source["pages"]) else None
    if retries is not None:
        start = min(retries)
    limit = state.get("generation_batch_limit", generation_batch_size)
    if type(limit) is not int or not 1 <= limit <= generation_batch_size:
        raise ValueError("Gültige Website-Abschnittsgröße erforderlich")
    policy = state.get("generation_batch_policy")
    if policy is not None and (type(policy) is not int or policy != 2):
        raise ValueError("Unbekannte Website-Abschnittsplanung")
    end, size = start, 0
    for page in source["pages"][start : start + limit]:
        if retries is not None and end not in retries:
            break
        multiple_files = policy == 2 and len(generation_paths(state, end, end + 1, source)) > 1
        if end > start and multiple_files:
            break
        weight = size + len(json.dumps(page, ensure_ascii=True).encode())
        if policy == 2:
            selected = [generation_text_hints(state, item, index) for index, item in enumerate(source["pages"][start : end + 1], start)]
            weight = len(json.dumps(compact_source({**source, "pages": selected}), ensure_ascii=True).encode())
        if end > start and weight > generation_batch_bytes:
            break
        end, size = end + 1, weight
        if multiple_files:
            break
    return {"start": start, "end": end, "total": len(source["pages"]), "paths": generation_paths(state, start, end, source)}


def generation_paths(state, start, end, source=None):
    source = planned_original_source(state) if source is None else source
    aliases = planned_alias_entries(state, source)
    content = generation_content_paths(state, start, end, source)
    for index in range(start, end):
        content.extend(dict.fromkeys(entry["file"] for entry in aliases.get(index, {}).get("entries", [])))
    return list(dict.fromkeys(content))


def generation_content_paths(state, start, end, source):
    if (paths := designed_generation_paths(state, start, end)) is not None:
        return paths
    policy = state.get("text_section_policy")
    if policy is None:
        routes = page_routes(source)
        return [routes[page["url"]] for page in source["pages"][start:end]]
    if type(policy) is not int or policy not in {1, 2, 3}:
        raise ValueError("Unbekannte Abschnittsversion für Originaltexte")
    catalog = {binding["source_page"]: binding["page"] for binding in state.get("catalog_bindings", [])}
    return [
        section["path"]
        for index, page in enumerate(source["pages"][start:end], start)
        for section in ([{"path": catalog[index]}] if index in catalog else source_text_sections(page, index, **source_text_options(state, page)))
    ]


def retryable_generation_failure(state):
    feedback = state.get("validation_error")
    if not pending_generation(state) or not isinstance(feedback, dict) or not source_result(state["source"]):
        return False
    try:
        context = batch_context(state)
        if "generation_batch" in feedback:
            previous = feedback["generation_batch"]
            if not isinstance(previous, dict) or any(type(previous.get(key)) is not int for key in ["start", "end", "total"]):
                return False
            end = previous["end"]
            if not context["start"] < end <= min(context["start"] + generation_batch_size, context["total"]):
                return False
            paths = generation_paths(state, context["start"], end)
            return previous == {**context, "end": end, "paths": paths}
        return context["start"] == 0 and "response" not in state and feedback.get("step") == "agent-output" and source_result(state["source"])
    except (KeyError, TypeError, ValueError, SourceUnavailable):
        return False
