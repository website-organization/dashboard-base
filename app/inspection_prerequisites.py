from copy import deepcopy


class InspectionNotCheckable(ValueError):
    pass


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
