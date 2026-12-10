from app.source_capture_policy import capture_observation_kind, collects_function_intent, comparison_finding_kinds
from app.source_function_inventory import inventory_digest


def capture_finding_identity(state):
    if collects_function_intent(state) or not state.get("original_capture_reconciliation") and not state.get("original_failure_classification"):
        return {}
    source = state.get("source", {})
    return {"source_sha256": inventory_digest(source), "audit_sha256": inventory_digest(state.get("original_audit", {}))}


def capture_page_findings(state, index, identity=None):
    collection_only = collects_function_intent(state)
    identity = {} if collection_only else capture_finding_identity(state) if identity is None else identity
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
        kind = entry.get("kind", "")
        if collection_only and kind in comparison_finding_kinds:
            continue
        if collection_only and capture_observation_kind(kind):
            notes.append("Dokumentiert · " + str(entry.get("message") or kind))
            continue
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
