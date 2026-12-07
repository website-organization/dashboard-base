from copy import deepcopy
from datetime import UTC, datetime

from app.job_action_required import JobActionRequired
from app.job_completed import JobCompletedWithFindings
from app.website_correction_schema import inspection_areas
from app.website_inspection_status import inspection_execution_status


class WebsiteInspectionFailed(JobActionRequired):
    pass


def single_run_pipeline(progress):
    pipeline = deepcopy(progress.state["pipeline"])
    if pipeline.get("policy", 1) >= 6:
        return
    pipeline["policy"] = 6
    current = pipeline["rounds"][-1] if pipeline.get("rounds") else None
    if current:
        records = current.setdefault("phases", {})
        records.pop("8", None)
        records.setdefault(
            "9", {"label": "Medienaufbereitung", "status": "PENDING", "started_at": None, "finished_at": None, "reused": False, "actions": []}
        )
    if pipeline["phase"] == 8:
        pipeline["phase"] = 4
    progress.save(progress.state["stage"], pipeline=pipeline)


def finish_project_run(progress):
    pipeline = deepcopy(progress.state["pipeline"])
    current = pipeline["rounds"][-1]
    results = progress.state.get("phase_results", {}).get(str(pipeline["round"]), {})
    areas = results.get("4", {}).get("areas", {})
    phases = current.get("phases", {})
    completed = inspection_execution_status(areas) == "COMPLETED"
    completed = completed and all(phases.get(str(phase), {}).get("status") == "PASSED" for phase in (0, 5, 6, 9, 2, 7))
    completed = completed and phases.get("4", {}).get("status") in {"PASSED", "COMPLETED"}
    passed = completed and set(areas) == set(inspection_areas) and all(area.get("status") == "PASSED" for area in areas.values())
    passed = passed and all(phases.get(str(phase), {}).get("status") == "PASSED" for phase in (0, 5, 6, 9, 2, 7))
    passed = passed and phases.get("4", {}).get("status") in {"PASSED", "COMPLETED"}
    passed = passed and not any(finding.get("status", "OPEN") == "OPEN" for area in areas.values() for finding in area.get("findings", []))
    current["finished_at"] = datetime.now(UTC).isoformat()
    pipeline.update(status="PASSED" if passed else "COMPLETED" if completed else "FAILED", phase=4, blocked_reason=None)
    checks = {**progress.state.get("checks", {}), "iteration_inspection": "PASSED" if passed else "FAILED"}
    progress.save("WEBSITE_READY" if passed else "VALIDATION_FAILED", pipeline=pipeline, workflow_complete=passed, run_finished=True, checks=checks)
    if completed and not passed:
        raise JobCompletedWithFindings("Die Erstellung ist abgeschlossen. Gefundene Websitefehler stehen separat im Prüfbericht.")
    if not passed:
        raise WebsiteInspectionFailed(
            "Der Durchlauf ist beendet. Offene Fehler stehen in den Phasenergebnissen; einzelne Phasen können erneut versucht werden."
        )
