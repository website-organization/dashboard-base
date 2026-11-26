from copy import deepcopy


def previous_function_plan(review, page):
    saved = review.get("function_planning_previous", {}).get(page)
    if saved is not None:
        return deepcopy(saved)
    for entry in reversed(review.get("acceptance", {}).get("history", [])):
        saved = (entry.get("plan") or {}).get("function_plans", {}).get(page)
        if saved is not None:
            return deepcopy(saved)
    return None
