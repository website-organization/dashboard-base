from copy import deepcopy
from datetime import UTC, datetime

from app.job_action_required import JobActionRequired
from app.mock_browser_files import browser_directories
from app.source_function_cleanup import remove_function_request


class WebsiteInspectionFailed(JobActionRequired):
    pass


def remove_final_inspection(progress):
    pipeline = deepcopy(progress.state["pipeline"])
    if pipeline.get("phase") != 4:
        return
    pipeline.update(phase=7, status="RUNNING", blocked_reason=None)
    current = pipeline["rounds"][-1]
    current["phases"].pop("4", None)
    current.pop("finished_at", None)
    browser = deepcopy(progress.state.get("iteration_browser", {}))
    identifiers = [*browser.get("active", {})]
    if browser.get("current"):
        identifiers.append(browser["current"]["id"])
    if identifiers:
        for directory in browser_directories():
            for identifier in identifiers:
                remove_function_request(directory, identifier)
    browser.update(active={}, current=None)
    progress.save("PIPELINE_PHASE", pipeline=pipeline, run_finished=False, workflow_complete=False, iteration_browser=browser)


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
    phases = current.get("phases", {})
    passed = all(phases.get(str(phase), {}).get("status") == "PASSED" for phase in (0, 5, 6, 9, 2, 7))
    current["finished_at"] = datetime.now(UTC).isoformat()
    pipeline.update(status="PASSED" if passed else "FAILED", phase=7, blocked_reason=None)
    checks = {key: value for key, value in progress.state.get("checks", {}).items() if key != "iteration_inspection"}
    progress.save("WEBSITE_READY" if passed else "VALIDATION_FAILED", pipeline=pipeline, workflow_complete=passed, run_finished=True, checks=checks)
    if not passed:
        raise WebsiteInspectionFailed("Der Durchlauf ist beendet. Offene Fehler stehen in den Phasenergebnissen.")
