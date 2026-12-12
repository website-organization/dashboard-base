import json
from datetime import datetime, timedelta


def historical_selection(phase, review, number):
    browser = review.get("iteration_browser") or {}
    if browser.get("round") != number or browser.get("planning_policy") != 4 or "selection" in browser or not browser.get("pages"):
        return phase
    actions = phase.get("actions", [])
    action = next((entry for entry in actions if entry["name"] == "inspection:implementation"), None)
    if not action or not action.get("reason"):
        return phase
    try:
        detail = json.loads(action["reason"])
        view = detail["view_inspection"]
        if "selection" in view or view["started_at"] != browser["started_at"] or not view["pages"]:
            return phase
        phases = review["phase_results"][str(number)]
        candidates = phases["5"]["data"]["design"]["pages"]
        identifiers = {page["id"]: index for index, page in enumerate(candidates, 1)}
        selected = [identifiers[page["id"]] for page in view["pages"]]
        templates = review["inspection_model_calls"]["progress"]["implementation"]["prompt_templates"]
        instructions = next(item["prompt"] for item in templates if item["stage"] == "PLAN")
        issued = min(datetime.fromisoformat(item["expires_at"]) for page in browser["pages"] for item in page["views"]) - timedelta(minutes=15)
        if issued < datetime.fromisoformat(view["started_at"]):
            return phase
        titles = [{"number": index, "title": page["title"]} for index, page in enumerate(candidates, 1)]
        selection = {
            "reconstructed": True,
            "started_at": view["started_at"],
            "finished_at": issued.isoformat(),
            "request": json.dumps({"instructions": instructions, "pages": titles}, ensure_ascii=False),
            "output": json.dumps({"numbers": selected}),
        }
    except (ValueError, KeyError, TypeError, StopIteration):
        return phase
    detail["view_inspection"] = {**view, "selection": selection, "checking_started_at": selection["finished_at"]}
    enriched = {**action, "reason": json.dumps(detail, ensure_ascii=False)}
    return {**phase, "actions": [enriched if entry is action else entry for entry in actions]}
