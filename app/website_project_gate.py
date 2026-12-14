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
    if pipeline.get("policy", 1) >= 5:
        phases = next((entry.get("phases", {}) for entry in pipeline.get("rounds", []) if entry["number"] == number), {})
        if any(
            phases.get(str(phase), {}).get("status") != "PASSED"
            for phase in ((0, 5, 6, 9, 2, 7) if pipeline.get("policy", 1) >= 6 else (0, 5, 6, 2, 7))
        ):
            return "Die Erstellung konnte noch nicht vollständig ausgeführt werden."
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
