from copy import deepcopy


class InspectionNotCheckable(ValueError):
    pass


def unexecuted_implementation_inspection(context, inherited):
    results = context.get("results", {})
    data = results.get("2", {}).get("data", {})
    state = data.get("state", {})
    mapping = results.get("6", {}).get("data", {}).get("state", {}).get("website_planning", {}).get("MAPPING", {})
    unstarted = not data.get("files") and not state.get("project_generation", {}).get("goals") and not state.get("response", {}).get("files")
    if data.get("execution_status") != "BLOCKED" and not (unstarted and mapping.get("status") == "FAILED"):
        return None
    reason = data.get("blocked_reason") or "Die Umsetzung wurde wegen des fehlenden abgeschlossenen Mappings nicht ausgeführt."
    result = uncheckable_inspection(InspectionNotCheckable(reason), inherited)
    return {**result, "not_executed": True, "evidence": "Nicht ausgeführt: " + reason.removeprefix("Nicht ausgeführt: ")}


def uncheckable_inspection(error, inherited, partial=None):
    partial = deepcopy(partial or {})
    findings = partial.get("findings", [])
    findings.extend({"status": "OPEN", **entry} for entry in partial.get("errors", []) if entry not in findings)
    notes = [*partial.get("notes", []), {"problem": "Nicht überprüfbar", "evidence": str(error)}]
    actual = [finding for finding in findings if finding.get("status") == "OPEN"]
    return {
        **partial,
        "status": "FAILED" if actual else "NOT_CHECKABLE",
        "findings": findings,
        "evidence": "Nicht überprüfbar: " + str(error),
        "notes": notes,
        "errors": actual,
        "execution_errors": partial.get("execution_errors", []),
        "evaluation_incomplete": False,
        "inherited_phase_errors": inherited,
    }
