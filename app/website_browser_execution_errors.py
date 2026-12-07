import json


def browser_case_execution_problem(view, result):
    error = result.get("error")
    if error in {"FUNCTION_GESTURE_UNAVAILABLE", "FUNCTION_GESTURE_UNSTABLE"}:
        return "Gestenprüfung nicht vollständig ausgeführt: sichtbare Bildfläche fehlt, ist nicht geladen oder bleibt instabil"
    if error in {"FUNCTION_ROUTE_SAMPLE_MISSING", "FUNCTION_ROUTE_SAMPLE_WARM", "FUNCTION_ROUTE_SAMPLE_INVALID", "FUNCTION_ROUTE_SAMPLE_TIMEOUT"}:
        return "Kalter interner Seitenwechsel nicht vollständig geprüft; Prüffall oder Auswahl muss korrigiert werden"
    if error in {"FUNCTION_TARGET_AMBIGUOUS", "FUNCTION_SELECTOR_INVALID", "FUNCTION_PLAN_SELECTOR"}:
        return "Ungültiger oder mehrdeutiger Testselektor; der Inhalt ist damit nicht geprüft"
    if error not in {"FUNCTION_DOWNLOAD_FAILED", "FUNCTION_DOWNLOAD_STREAM", "FUNCTION_EXECUTION_FAILED"}:
        return None
    for diagnostic in view.get("diagnostics", []):
        if not diagnostic.get("code", "").startswith("FUNCTION_DOWNLOAD_"):
            continue
        try:
            details = json.loads(diagnostic.get("message", ""))
        except (ValueError, TypeError):
            continue
        if not isinstance(details, dict) or details.get("case_id") != result["id"]:
            continue
        unavailable = any(entry.get("url") == diagnostic.get("url") and entry.get("status", 0) >= 400 for entry in view.get("diagnostics", []))
        if unavailable:
            return None
        return "Download nicht vollständig geprüft: Abbruchursache ungeklärt; kein belegter Websitefehler"
    return None
