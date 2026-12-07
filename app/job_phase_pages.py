from urllib.parse import urlsplit

from app.job_capture_findings import capture_page_findings
from app.job_phase_page_state import phase_page_state
from app.job_project_implementation import project_implementation_pages
from app.source_brief import expanded_source
from app.source_routes import page_routes


def metric(label, value):
    return {"label": label, "value": str(value)}


def page_findings(phase, index, path, url):
    result = []
    for entry in phase.get("findings", []):
        for issue in entry.get("feedback", {}).get("issues", []):
            if issue.get("source_page") == index or str(issue.get("path")) in {str(index), path, url}:
                result.append(str(issue.get("message") or issue.get("code") or "Offener Befund"))
    return result


def capture_page(page, index, path, state, phase):
    audit = state.get("original_audit", {})
    summary = audit.get("pages", {}).get(str(index), {})
    failure = audit.get("failures", {}).get(str(index), {})
    findings, blocking = capture_page_findings(state, index)
    phase_findings = page_findings(phase, index, path, page["url"])
    findings.extend(phase_findings)
    blocking = blocking or bool(phase_findings)
    if failure:
        findings.append(str(failure.get("reason") or "Originalbrowser-Erfassung fehlgeschlagen"))
    complete = summary.get("interaction_complete") is True
    status = "FAILED" if blocking or failure else "COMPLETED" if complete else "PENDING"
    pending = [audit.get("current"), *audit.get("currents", {}).values()]
    if not blocking and not failure and any(current and current.get("page_index") == index for current in pending):
        status = "RUNNING"
    files = [entry["url"] for name in ("media", "scripts") for entry in page.get(name, []) if entry.get("url")]
    files.extend(entry["url"] for entry in page.get("links", []) if entry.get("url") and urlsplit(entry["url"]).path.lower().endswith(".pdf"))
    return (
        status,
        [
            metric("Textbausteine", len(page.get("text", []))),
            metric("Links", len(page.get("links", []))),
            metric("Medienverweise", len(page.get("media", []))),
            metric("Formulare", len(page.get("forms", []))),
            metric("Bedienelemente", len(page.get("interactive_elements", []))),
            metric("Browseransichten", ", ".join(str(width) + "px" for width in summary.get("widths", [])) or "Noch nicht überliefert"),
            metric("Originalzustände", "Erfasst" if complete else "Noch nicht vollständig erfasst"),
        ],
        sorted(set(files)),
        findings,
    )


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


def phase_pages(build, review, number, index):
    state, phase = phase_page_state(build, review, number, index)
    if review.get("independent_website") and index == 2:
        return project_implementation_pages(state, phase)
    source = state.get("source", {})
    if not source.get("pages"):
        return []
    source = expanded_source(source)
    routes = page_routes(source)
    result, assigned = [], set()
    for position, page in enumerate(source["pages"]):
        path = routes[page["url"]]
        values = capture_page(page, position, path, state, phase) if index == 0 else implementation_page(page, position, path, state, phase, number)
        status, details, files, findings = values
        assigned.update(files)
        result.append(
            {
                "key": str(position),
                "label": page.get("title") or path,
                "original_url": page["url"],
                "path": path,
                "status": status,
                "ready": state.get("original_audit", {}).get("pages", {}).get(str(position), {}).get("interaction_complete") is True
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
