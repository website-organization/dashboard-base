from urllib.parse import urlsplit

from app.job_capture_findings import capture_page_findings
from app.source_intent_observations import capture_complete


def metric(label, value):
    return {"label": label, "value": str(value)}


def page_findings(phase, index, path, url):
    result = []
    for entry in phase.get("findings", []):
        for issue in entry.get("feedback", {}).get("issues", []):
            if issue.get("source_page") == index or str(issue.get("path")) in {str(index), path, url}:
                result.append(str(issue.get("message") or issue.get("code") or "Offener Befund"))
    return result


def capture_page(page, index, path, state, phase, identity=None, summary_only=False):
    audit = state.get("original_audit", {})
    summary = audit.get("pages", {}).get(str(index), {})
    failure = audit.get("failures", {}).get(str(index), {})
    findings, blocking = capture_page_findings(state, index, identity)
    phase_findings = page_findings(phase, index, path, page["url"])
    findings.extend(phase_findings)
    blocking = blocking or bool(phase_findings)
    if failure:
        findings.append(str(failure.get("reason") or "Originalbrowser-Erfassung fehlgeschlagen"))
    complete = capture_complete(summary)
    status = "FAILED" if blocking or failure else "COMPLETED" if complete else "PENDING"
    goal = next((goal for goal in state.get("source_page_goals", {}).values() if goal.get("url") in {page["url"], *page.get("aliases", [])}), {})
    if goal.get("status") == "FAILED":
        findings.append(goal.get("error") or "Unterseitenerfassung fehlgeschlagen")
        status = "FAILED"
    elif not complete and not blocking and not failure and goal.get("status") in {"RUNNING", "DEFERRED"}:
        status = "RUNNING"
    pending = [audit.get("current"), *audit.get("currents", {}).values()]
    if not blocking and not failure and any(current and current.get("page_index") == index for current in pending):
        status = "RUNNING"
    if summary_only:
        codes = findings if findings and all(value.replace("_", "").isalpha() and value.isupper() for value in findings) else []
        return status, [], [], codes
    files = [entry["url"] for name in ("media", "scripts") for entry in page.get(name, []) if entry.get("url")]
    files.extend(entry["url"] for entry in page.get("links", []) if entry.get("url") and urlsplit(entry["url"]).path.lower().endswith(".pdf"))
    steps = ("HTML einlesen", "Dateien sichern", "Broschüren erfassen", "Browsererfassung", "Abgeschlossen")
    return (
        status,
        [
            metric("Textbausteine", page.get("_capture_counts", {}).get("text", len(page.get("text", [])))),
            metric("Links", len(page.get("links", []))),
            metric("Medienverweise", len(page.get("media", []))),
            metric("Formulare", page.get("_capture_counts", {}).get("forms", len(page.get("forms", [])))),
            metric("Bedienelemente", page.get("_capture_counts", {}).get("interactive_elements", len(page.get("interactive_elements", [])))),
            metric("Browseransichten", ", ".join(str(width) + "px" for width in summary.get("widths", [])) or "Noch nicht überliefert"),
            metric(
                "Funktionsabsichten" if summary.get("capture_scope") == "FUNCTION_INTENT" else "Originalzustände",
                "Erfasst; Originalausführung nicht geprüft"
                if complete and summary.get("capture_scope") == "FUNCTION_INTENT"
                else "Erfasst"
                if complete
                else "Noch nicht vollständig erfasst",
            ),
            *([metric("Arbeitsschritt", steps[goal["step"]])] if goal else []),
        ],
        sorted(set(files)),
        findings,
    )
