from app.website_correction_schema import inspection_areas


def project_workflow_error(review):
    pipeline = review.get("pipeline", {})
    number = pipeline.get("round")
    results = review.get("phase_results", {}).get(str(number), {})
    if not review.get("workflow_complete") or pipeline.get("status") != "PASSED":
        return "Die aktuelle Erstellungsschleife ist noch nicht erfolgreich abgeschlossen."
    areas = results.get("4", {}).get("areas", {})
    expected = set(inspection_areas)
    if results.get("4", {}).get("sampling_policy") != 1 and "overall_plan" in areas:
        expected.add("overall_plan")
    if set(areas) != expected or any(entry.get("status") != "PASSED" for entry in areas.values()):
        return "Die aktuelle Prüfung ist noch nicht in allen Teilbereichen bestanden."
    if any(finding.get("status", "OPEN") == "OPEN" for area in areas.values() for finding in area.get("findings", [])):
        return "Die aktuelle Prüfung enthält noch offene Befunde."
    cleanup = review.get("technical_cleanup", {})
    nodes = cleanup.get("nodes", {})
    if cleanup.get("outer_round") != number or nodes.get("0:phase", {}).get("status") != "PASSED":
        return "Die technische Bereinigung der aktuellen Schleife ist noch nicht bestanden."
    prefix = str(cleanup.get("run")) + ":check:"
    if any(nodes.get(prefix + tool, {}).get("status") != "PASSED" for tool in ("lint", "typescript", "formatting", "bounds")):
        return "Die technischen Werkzeugprüfungen der aktuellen Schleife sind noch unvollständig."
    if results.get("8", {}).get("required") is not False:
        return "Die aktuelle Korrekturplanung hat noch offene Korrekturen."
    return None


def require_project_workflow(progress):
    if reason := project_workflow_error(progress.state):
        raise ValueError(reason)
