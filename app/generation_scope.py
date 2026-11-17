from app.probe_protocol import source_result
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_pages
from app.source_routes import page_routes

generation_batch_size = 12


def pending_generation(state):
    source = state.get("source")
    pages = source.get("pages") if isinstance(source, dict) else None
    start = state.get("generation_next_page")
    start = 0 if start is None else start
    return isinstance(pages, list) and generation_batch_size < len(pages) <= maximum_source_pages and type(start) is int and 0 <= start < len(pages)


def batch_context(state):
    if not pending_generation(state):
        raise ValueError("Offener Website-Abschnitt erforderlich")
    source = state["source"]
    start = state.get("generation_next_page") or 0
    end = min(start + generation_batch_size, len(source["pages"]))
    routes = page_routes(source)
    return {"start": start, "end": end, "total": len(source["pages"]), "paths": [routes[page["url"]] for page in source["pages"][start:end]]}


def retryable_generation_failure(state):
    feedback = state.get("validation_error")
    if not pending_generation(state) or not isinstance(feedback, dict):
        return False
    try:
        context = batch_context(state)
        if "generation_batch" in feedback:
            return feedback["generation_batch"] == context
        return context["start"] == 0 and "response" not in state and feedback.get("step") == "agent-output" and source_result(state["source"])
    except (KeyError, TypeError, ValueError, SourceUnavailable):
        return False
