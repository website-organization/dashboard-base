from copy import deepcopy


def original_browser_round(state, review):
    number = review.get("pipeline", {}).get("round", 0)
    if state.get("pipeline_round") == number:
        return state
    unavailable = state.get("unavailable", {})
    failed = {url: row for url, row in state.get("pages", {}).items() if "failure" in row or unavailable and not original_view_complete(row)}
    if failed or unavailable:
        history = [
            *state.get("failed_rounds", []),
            {"round": state.get("pipeline_round"), "pages": deepcopy(failed), "unavailable": deepcopy(unavailable)},
        ]
        state = {
            **state,
            "failed_rounds": history,
            "pages": {url: row for url, row in state.get("pages", {}).items() if url not in failed},
            "unavailable": {},
        }
        state.pop("complete", None)
    return {**state, "pipeline_round": number}


def original_resource_round(state, review):
    number = review.get("pipeline", {}).get("round", 0)
    if state.get("pipeline_round") == number:
        return state
    resources = state.get("resources", {})
    failed = {url: row for url, row in resources.items() if row.get("status") == "UNAVAILABLE" and row.get("http_status") not in {404, 410}}
    if failed:
        history = [*state.get("failed_resource_rounds", []), {"round": state.get("pipeline_round"), "resources": deepcopy(failed)}]
        state = {**state, "failed_resource_rounds": history, "resources": {url: row for url, row in resources.items() if url not in failed}}
    return {**state, "pipeline_round": number}


def original_view_complete(row):
    if "navigation" in row:
        views = row["navigation"]
        return bool(views) and all(
            view["navigation_verified"] and view.get("zoom_verified") and all(action["verified"] for action in view["actions"]) for view in views
        )
    views = row.get("model_responses", [])
    return bool(views) and all(view["models_loaded"] and view["controls_confirmed"] for view in views)
