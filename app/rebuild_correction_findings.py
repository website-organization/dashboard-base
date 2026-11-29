import json
from urllib.parse import urldefrag

from app.source_routes import page_routes

capture_codes = {"capture-failed", "source-incomplete", "source-unavailable", "original-incomplete"}
planning_codes = {"rebuild-plan-invalid", "planning-failed", "plan-incomplete", "rebuild-plan-incomplete"}
implementation_codes = {
    "browser-incomplete",
    "check-not-executable",
    "file-limit",
    "generation-batch-failed",
    "test-plan-incomplete",
    "unsupported-function",
    "panorama-media-invalid",
}


def correction_stage(issue):
    code = str(issue.get("code", ""))
    if str(issue.get("message", "")).startswith(("Originalpositionsbestand benötigt", "Gesicherter Originalpositionsbestand")):
        return "CAPTURE"
    if code in planning_codes or code.startswith("rebuild-plan-"):
        return "PLANNING"
    if code in capture_codes or issue.get("check") == "original_interactions":
        return "CAPTURE"
    if code in implementation_codes or code.startswith(("FUNCTION_", "media-", "visual-", "built-")):
        return "IMPLEMENTATION"
    return "REVIEW"


def scoped_corrections(review, page_index, path):
    selected = []
    pages = review.get("source", {}).get("pages", [])
    source_url = pages[page_index].get("url") if type(page_index) is int and page_index < len(pages) else None
    for issue in (review.get("feedback") or {}).get("issues", []):
        location = str(issue.get("path", "Website"))
        source_page = issue.get("source_page")
        if type(source_page) is int:
            matches = source_page == page_index
        elif location.isdigit():
            matches = int(location) == page_index
        elif location in {"Website", "global", "None", ""}:
            matches = page_index is None
        else:
            candidate = urldefrag(location)[0].split("?", 1)[0]
            matches = bool(path and (candidate in {path, source_url} or candidate.startswith(path.removesuffix(".html") + "-abschnitt-")))
        if matches:
            selected.append({"stage": correction_stage(issue), "finding": issue})
    return selected


def planning_corrections(review):
    source = review.get("source", {})
    routes = page_routes(source)
    scopes = [(index, routes[page["url"]]) for index, page in enumerate(source.get("pages", []))]
    scopes.append((None, None))
    result = {}
    assigned = set()
    for index, path in scopes:
        entries = scoped_corrections(review, index, path)
        assigned.update(id(entry["finding"]) for entry in entries)
        issues = [entry["finding"] for entry in entries if entry["stage"] in {"PLANNING", "REVIEW"}]
        if issues:
            result[str(index)] = issues
    for issue in (review.get("feedback") or {}).get("issues", []):
        if id(issue) not in assigned and correction_stage(issue) in {"PLANNING", "REVIEW"}:
            result.setdefault("None", []).append(issue)
    return {key: list({json.dumps(issue, sort_keys=True): issue for issue in issues}.values()) for key, issues in result.items()}
