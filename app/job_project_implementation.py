def project_implementation_pages(state, phase):
    stages = state.get("website_planning", {})
    design = stages.get("DESIGN", {}).get("data", {})
    mapped = {page["id"]: page for page in stages.get("MAPPING", {}).get("data", {}).get("pages", [])}
    available = {entry["path"] for entry in state.get("response", {}).get("files", [])}
    generation = state.get("project_generation", {})
    active = set(generation.get("current_pages", []))
    completed = set(generation.get("completed", []))
    result = []
    findings = [*phase.get("findings", []), *state.get("round_findings", [])]
    issues = [issue for finding in findings if finding.get("phase") == 2 for issue in finding.get("feedback", {}).get("issues", [])]
    for page in design.get("pages", []):
        target = mapped.get(page["id"], {})
        own = [entry for entry in issues if entry.get("page_id") == page["id"] or entry.get("path") == page["path"]]
        goal = generation.get("goals", {}).get(page["id"], {})
        entry = "src/pages/" + page["id"] + "/main.tsx"
        ready = page["id"] in completed and (entry in available or page["path"] in available)
        status = "PENDING"
        if own:
            status = "FAILED"
        elif goal.get("status") == "PENDING":
            status = "PENDING"
        elif page["id"] in active:
            status = "RUNNING"
        elif page["id"] in completed:
            status = "COMPLETED" if ready else "FAILED"
        sources = target.get("source_pages", [])
        originals = state.get("source", {}).get("pages", [])
        url = originals[sources[0]]["url"] if len(sources) == 1 and sources[0] < len(originals) else None
        result.append(
            {
                "key": page["id"],
                "label": page["title"],
                "path": page["path"],
                "original_url": url,
                "status": status,
                "ready": ready,
                "details": [
                    {"label": "Zugeordnete Originalseiten", "value": str(len(sources))},
                    {"label": "Zugeordnete Funktionen", "value": str(len(target.get("functions", [])))},
                    {"label": "Prüfung", "value": "Technische Bereinigung und Prüfung folgen auf die Umsetzung"},
                    *goal_tool_details(goal),
                ],
                "files": sorted({name for name in [page["path"], *goal.get("files", [])] if name in available}),
                "findings": [str(entry.get("message") or entry.get("code") or "Offener Umsetzungsbefund") for entry in own],
            }
        )
    return result


def goal_tool_details(goal):
    result = []
    if validation := goal.get("validation_check"):
        result.append({"label": "Seitenvalidierung", "value": validation["status"]})
        if "wait_seconds" in validation:
            result.append({"label": "Prüfwarteschlange", "value": str(validation["wait_seconds"]) + " s"})
        if "seconds" in validation:
            result.append({"label": "Validierungsdauer inklusive Wartezeit", "value": str(validation["seconds"]) + " s"})
        if validation.get("error"):
            result.append({"label": "Validierungsfehler", "value": validation["error"]})
    if call := goal.get("tool_call"):
        result.append({"label": "Letzter Werkzeugaufruf", "value": f"{call['tool']} · {call['status']}"})
        arguments = ", ".join(f"{key}={value}" for key, value in call.get("arguments", {}).items())
        if arguments:
            result.append({"label": "Werkzeugparameter", "value": arguments})
        if "seconds" in call:
            result.append({"label": "Werkzeugdauer", "value": str(call["seconds"]) + " s"})
    if error := goal.get("tool_error"):
        result.append({"label": "Letzter Werkzeugfehler", "value": error["tool"] + ": " + error["error"]})
    return result
