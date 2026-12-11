from copy import deepcopy

from app.website_planning_findings import blocks_planning_phase


def reconcile_generation_errors(progress, state):
    progress = getattr(progress, "progress", progress)
    goals = state.get("goals", {})
    completed = {key for key, goal in goals.items() if goal.get("status") == "COMPLETED"}
    all_complete = bool(goals) and set(goals) <= completed
    findings = []
    for entry in progress.state.get("round_findings", []):
        if entry.get("phase") == 2 and entry.get("action") in {"generation", "phase_execution"}:
            issues = [issue for issue in entry["feedback"].get("issues", []) if not all_complete and issue.get("page_id") not in completed]
            if not issues:
                continue
            entry = {**entry, "feedback": {**entry["feedback"], "issues": issues}}
        findings.append(entry)
    results = deepcopy(progress.state.get("phase_results", {}))
    number = str(progress.state["pipeline"]["round"])
    result = results.get(number, {}).get("2", {})
    if result:
        result["findings"] = [
            issue
            for issue in result.get("findings", [])
            if issue.get("code") not in {"implementation-failed", "phase_execution-failed"}
            or not all_complete
            and issue.get("page_id") not in completed
        ]
        if all_complete:
            data = result.setdefault("data", {})
            data.setdefault("state", {})["project_generation"] = deepcopy(state)
    values = {"round_findings": findings, "phase_results": results}
    if all_complete and result and not any(blocks_planning_phase(issue, 2) for issue in result.get("findings", [])):
        pipeline = deepcopy(progress.state["pipeline"])
        pipeline["rounds"][-1]["phases"]["2"]["status"] = "PASSED"
        values["pipeline"] = pipeline
    if any(progress.state.get(key) != value for key, value in values.items()):
        progress.save(progress.state["stage"], **values)
