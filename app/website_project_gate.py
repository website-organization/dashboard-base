from app.website_correction_schema import inspection_areas
from app.website_inspection_status import inspection_execution_status


def project_workflow_error(review):
    pipeline = review.get("pipeline", {})
    if pipeline.get("policy") in {7, 8}:
        from app.admin_change_workflow import admin_workflow_error

        return admin_workflow_error(review)
    number = pipeline.get("round")
    results = review.get("phase_results", {}).get(str(number), {})
    completed = pipeline.get("policy", 1) >= 6 and pipeline.get("status") == "COMPLETED"
    if not completed and (not review.get("workflow_complete") or pipeline.get("status") != "PASSED"):
        return "Die aktuelle Erstellung ist noch nicht erfolgreich abgeschlossen."
    if completed:
        phases = next((entry.get("phases", {}) for entry in pipeline.get("rounds", []) if entry["number"] == number), {})
        if any(phases.get(str(phase), {}).get("status") != "PASSED" for phase in (0, 5, 6, 9, 2, 7)):
            return "Die Erstellung konnte noch nicht vollständig ausgeführt werden."
    areas = results.get("4", {}).get("areas", {})
    expected = set(inspection_areas)
    if results.get("4", {}).get("sampling_policy") != 1 and "overall_plan" in areas:
        expected.add("overall_plan")
    if completed and inspection_execution_status(areas) != "COMPLETED":
        return "Die aktuelle Prüfung konnte noch nicht vollständig ausgeführt werden."
    if set(areas) != expected or not completed and any(entry.get("status") != "PASSED" for entry in areas.values()):
        return "Die aktuelle Prüfung ist noch nicht in allen Teilbereichen bestanden."
    if not completed and any(finding.get("status", "OPEN") == "OPEN" for area in areas.values() for finding in area.get("findings", [])):
        return "Die aktuelle Prüfung enthält noch offene Befunde."
    cleanup = review.get("technical_cleanup", {})
    nodes = cleanup.get("nodes", {})
    if cleanup.get("outer_round") != number or nodes.get("0:phase", {}).get("status") != "PASSED":
        return "Die technische Bereinigung des aktuellen Durchlaufs ist noch nicht bestanden."
    prefix = str(cleanup.get("run")) + ":check:"
    if any(nodes.get(prefix + tool, {}).get("status") != "PASSED" for tool in ("lint", "typescript", "formatting", "bounds")):
        return "Die technischen Werkzeugprüfungen des aktuellen Durchlaufs sind noch unvollständig."
    if pipeline.get("policy", 1) < 5 and results.get("8", {}).get("required") is not False:
        return "Die aktuelle Korrekturplanung hat noch offene Korrekturen."
    return None


def require_project_workflow(progress):
    if reason := project_workflow_error(progress.state):
        raise ValueError(reason)
