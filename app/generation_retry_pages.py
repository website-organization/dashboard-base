from app.source_routes import page_routes
from app.website_validation import SiteValidationError


def retry_page_indices(state):
    records = state.get("generation_failed_pages", {})
    round_number = state.get("pipeline", {}).get("round", 0)
    return [
        index
        for index, page in enumerate(state.get("source", {}).get("pages", []))
        if page["url"] in records and records[page["url"]]["attempt_round"] != round_number
    ]


def batch_failure(progress, source, context, error):
    records = dict(progress.state.get("generation_failed_pages", {}))
    feedback = error.feedback if isinstance(error, SiteValidationError) else {"issues": [{"code": "generation-failed", "message": str(error)[:4000]}]}
    issues = []
    routes = page_routes(source)
    for index in range(context["start"], context["end"]):
        records[source["pages"][index]["url"]] = {"attempt_round": progress.state.get("pipeline", {}).get("round", 0), "feedback": feedback}
        issues.append(
            {"path": routes[source["pages"][index]["url"]], "source_page": index, "code": "generation-batch-failed", "message": str(error)[:4000]}
        )
    progress.save("GENERATING", generation_failed_pages=records)
    return SiteValidationError({"step": "generation", "generation_batch": context, "issues": issues, "cause": feedback})


def completed_batch(progress, source, context):
    resolved = {page["url"] for page in source["pages"][context["start"] : context["end"]]}
    return {url: entry for url, entry in progress.state.get("generation_failed_pages", {}).items() if url not in resolved}


def retry_batch_feedback(state, source, context):
    records = state.get("generation_failed_pages", {})
    issues = [
        issue
        for page in source["pages"][context["start"] : context["end"]]
        for issue in records.get(page["url"], {}).get("feedback", {}).get("issues", [])
    ]
    return {"step": "generation", "generation_batch": context, "issues": issues} if issues else None
