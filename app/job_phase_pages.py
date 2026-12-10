from app.job_capture_findings import capture_finding_identity
from app.job_capture_page import capture_page, metric, page_findings
from app.job_capture_routes import capture_display_routes
from app.job_phase_page_state import phase_page_state
from app.job_project_implementation import project_implementation_pages
from app.source_brief import expanded_source
from app.source_intent_observations import capture_complete
from app.source_routes import page_routes


def implementation_page(page, index, path, state, phase, number):
    available = {entry["path"] for entry in state.get("response", {}).get("files", [])}
    stem = path.removesuffix(".html")
    owned = {name for name, entry in state.get("generated_page_ownership", {}).get("pages", {}).items() if index in entry.get("source_pages", [])}
    owned.update(name for name in available if name == path or name.startswith((stem + "-abschnitt-", stem + "-part-")))
    references = {entry.get("url") for field in ("media", "links") for entry in page.get(field, [])}
    media = {entry["path"] for entry in state.get("media_plan", []) if entry.get("url") in references}
    files = sorted((owned & available) | media)
    failure = state.get("generation_failed_pages", {}).get(page["url"], {})
    findings = page_findings(phase, index, path, page["url"])
    if failure.get("attempt_round") == number:
        findings.extend(str(issue.get("message") or issue.get("code")) for issue in failure.get("feedback", {}).get("issues", []))
    status = "FAILED" if findings else "COMPLETED" if path in available else "PENDING"
    generation = next((entry for entry in phase.get("actions", []) if entry["name"] == "generation"), {})
    if not findings and generation.get("status") == "RUNNING":
        issues = (state.get("feedback") or {}).get("issues", [])
        if not issues or any(issue.get("source_page") == index or issue.get("path") == path for issue in issues):
            status = "RUNNING"
    return (
        status,
        [
            metric("HTML-Dateien", len(owned & available)),
            metric("Zugeordnete Medien", len(media)),
            metric("Nachbauplan", "Vorhanden" if str(index) in state.get("rebuild_plan", {}).get("pages", {}) else "Nicht überliefert"),
            metric("Freigabe", "Dateistand; vollständige Prüfung erfolgt in Phase 5"),
        ],
        files,
        findings,
    )


def phase_pages(build, review, number, index, capture_summary=False, capture_index=None):
    state, phase = phase_page_state(build, review, number, index)
    if review.get("independent_website") and index == 2:
        return project_implementation_pages(state, phase)
    source = state.get("source", {})
    if not source.get("pages"):
        return []
    source = expanded_source(source)
    routes = capture_display_routes(source) if index == 0 else page_routes(source)
    result, assigned = [], set()
    identity = capture_finding_identity(state) if index == 0 else None
    for position, page in enumerate(source["pages"]):
        if index == 0 and capture_index is not None and position != capture_index:
            continue
        path = routes[page["url"]]
        values = (
            capture_page(page, position, path, state, phase, identity, capture_summary)
            if index == 0
            else implementation_page(page, position, path, state, phase, number)
        )
        status, details, files, findings = values
        assigned.update(files)
        result.append(
            {
                "key": str(position),
                "label": page.get("title") or path,
                "original_url": page["url"],
                "path": path,
                "status": status,
                "ready": capture_complete(state.get("original_audit", {}).get("pages", {}).get(str(position), {}))
                if index == 0
                else any(entry["path"] == path for entry in state.get("response", {}).get("files", [])),
                "details": details,
                "files": files,
                "findings": list(dict.fromkeys(findings)),
            }
        )
    if index == 2:
        files = sorted({entry["path"] for entry in state.get("response", {}).get("files", [])} - assigned)
        if files:
            result.append(
                {
                    "key": "shared",
                    "label": "Gemeinsame und weitere Dateien",
                    "original_url": None,
                    "path": None,
                    "status": "COMPLETED",
                    "ready": True,
                    "details": [
                        metric("Dateien", len(files)),
                        metric("Zuordnung", "Gemeinsam verwendet oder keiner einzelnen Unterseite eindeutig zugeordnet"),
                    ],
                    "files": files,
                    "findings": [],
                }
            )
    return result
