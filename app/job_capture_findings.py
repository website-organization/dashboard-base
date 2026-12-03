from app.source_function_inventory import inventory_digest


def capture_page_findings(state, index):
    source = state.get("source", {})
    identity = {"source_sha256": inventory_digest(source), "audit_sha256": inventory_digest(state.get("original_audit", {}))}
    reconciled = state.get("original_capture_reconciliation", {})
    classified = state.get("original_failure_classification", {})
    resolved = reconciled.get("resolutions", {}) if all(reconciled.get(key) == value for key, value in identity.items()) else {}
    documented = (
        {finding["id"]: finding for finding in classified.get("findings", []) if finding.get("status") == "DOCUMENTED"}
        if all(classified.get(key) == value for key, value in identity.items())
        else {}
    )
    path = "original_audit/pages/" + str(index)
    notes, blocking = [], False
    for entry in state.get("original_audit", {}).get("pages", {}).get(str(index), {}).get("findings", []):
        identifier = "capture-" + inventory_digest({"path": path, "finding": entry})
        label = str(entry.get("message") or entry.get("kind") or entry)
        resolution = resolved.get(identifier, {})
        note = documented.get(identifier)
        if resolution.get("status") == "RESOLVED":
            notes.append("Erledigt · " + label + " · " + resolution["resolution_evidence"])
        elif note:
            notes.append("Funktion erkannt · Befund dokumentiert · " + label + " · " + note["intended_behavior"])
        else:
            notes.append(label)
            blocking = True
    return notes, blocking
