from app.acceptance_report import acceptance_report, invalidate_checks


def invalidate_prepared_generation(progress):
    if "pipeline" in progress.state:
        report = acceptance_report(progress.state)
        for name in ("media", "content"):
            invalidate_checks(report, name)
        progress.state["acceptance"] = report
        for name in ("validated_release", "validated_artifact", "source_functions"):
            progress.state.pop(name, None)
        if "response" in progress.state and not progress.state.get("feedback"):
            progress.state["feedback"] = {
                "step": "media",
                "issues": [
                    {
                        "path": "Website",
                        "code": "prepared-media-changed",
                        "message": "Übernimm die aktuell vorbereiteten Medien "
                        "und ihre Pfade in die vorhandene Website. Erhalte alle übrigen gültigen Dateien und Besucherfunktionen.",
                    }
                ],
            }
        return
    for key in ["response", "feedback", "validation_error", "source_functions", "validated_release", "function_execution", "function_planning"]:
        progress.state.pop(key, None)
    progress.state.update(generation_next_page=0, generation_repair_round=0, repair_round=0)
