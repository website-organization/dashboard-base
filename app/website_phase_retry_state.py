from copy import deepcopy

from app.website_project_results import project_phases

retained_fields = {
    "version",
    "request",
    "token",
    "independent_website",
    "project_initialized",
    "working_preview",
    "form_backend_id",
    "form_backend_source_build",
    "source_function_policy",
    "rebuild_plan_policy",
    "round_instructions",
    "phase_time_history",
    "lead_git",
}


def paused_phase_windows(record, now):
    windows = [
        {"started_at": entry["started_at"], "finished_at": entry["finished_at"], "activities": []} for entry in record.get("previous_windows", [])
    ]
    if record.get("started_at"):
        windows.append({"started_at": record["started_at"], "finished_at": record.get("finished_at") or now, "activities": []})
    return windows


def reset_phase_results(review, number, phase, now):
    old = deepcopy(review)
    position = project_phases[phase]
    pipeline = old["pipeline"]
    current_round = pipeline["round"]
    selected = next(entry for entry in pipeline["rounds"] if entry["number"] == number)
    if pipeline.get("policy") == 7:
        selected["phases"].setdefault("7", {"label": "Technische Bereinigung", "status": "PENDING"})
    history = {}
    for key, windows in old.get("phase_time_history", {}).items():
        previous_round, logical = map(int, key.split(":"))
        if previous_round < number or previous_round == number and project_phases[logical] < position:
            history[key] = deepcopy(windows)
        else:
            history[key] = paused_phase_windows({"previous_windows": windows}, now)
    for iteration in pipeline["rounds"]:
        if iteration["number"] > number:
            for key, record in iteration["phases"].items():
                history[f"{iteration['number']}:{key}"] = paused_phase_windows(record, now)
    for key, record in selected["phases"].items():
        if project_phases[int(key)] < position:
            continue
        selected["phases"][key] = {
            "label": record["label"],
            "status": "PENDING",
            "started_at": None,
            "finished_at": None,
            "reused": False,
            "actions": [],
            "previous_windows": paused_phase_windows(record, now),
            "retry_generation": record.get("retry_generation", 0) + 1,
        }
    pipeline.update(round=number, phase=phase, status="RUNNING", blocked_reason=None, findings=[])
    pipeline["rounds"] = [entry for entry in pipeline["rounds"] if entry["number"] <= number]
    for key in ("finished_at", "checks", "plan", "inspection_pages", "findings"):
        selected.pop(key, None)
    results = {key: value for key, value in old.get("phase_results", {}).items() if int(key) < number}
    results[str(number)] = {
        key: value for key, value in old.get("phase_results", {}).get(str(number), {}).items() if project_phases[int(key)] < position
    }
    state = {key: deepcopy(old[key]) for key in retained_fields if key in old}
    if state.get("lead_git"):
        for field in ("before", "after"):
            state["lead_git"][field] = {
                key: value
                for key, value in state["lead_git"].get(field, {}).items()
                if (int(key.split(":")[0]), project_phases[int(key.split(":")[1])]) < (number, position + (1 if field == "before" else 0))
            }
    state.update(
        pipeline=pipeline,
        phase_results=results,
        workflow_complete=False,
        active_phase_data=None,
        phase_time_history=history,
        phase_retry_cleanup={"round": number, "phase": phase},
        stage="REPAIR_PENDING",
        retry_updated_at=now,
    )
    requests = [old.get("iteration_browser", {}).get("current")]
    if position == 1:
        requests.append(old.get("original_audit", {}).get("current"))
        requests.extend(old.get("original_audit", {}).get("currents", {}).values())
    state["phase_retry_cleanup"]["requests"] = [entry["id"] for entry in requests if entry and position <= project_phases[4]]
    if number > 1:
        state["round_instructions"] = deepcopy(results.get(str(number - 1), {}).get("8", {}))
    for logical in project_phases:
        if project_phases[logical] >= position:
            break
        data = results[str(number)].get(str(logical), {}).get("data", {})
        values = deepcopy(data.get("state", {}))
        stages = {**state.get("website_planning", {}), **values.pop("website_planning", {})}
        state.update(values)
        if stages:
            state["website_planning"] = stages
    if position > project_phases[7]:
        state["technical_cleanup"] = deepcopy(results[str(number)].get("7", {}).get("data", {}).get("technical_cleanup", {}))
    if position > project_phases[4] and old.get("iteration_browser", {}).get("round") == number:
        state["iteration_browser"] = deepcopy(old.get("iteration_browser", {}))
    owners = {"DESIGN": 2, "MAPPING": 3, "IMPLEMENTATION": 5, "PAGE_PLANS": 5}
    state["website_planning_findings"] = [
        entry
        for entry in old.get("website_planning_findings", [])
        if entry["round"] < number or entry["round"] == number and owners[entry["reported_by"]] < position
    ]
    findings = old.get("round_findings", []) if current_round == number else []
    state["round_findings"] = [entry for entry in findings if project_phases[entry["phase"]] < position]
    if pipeline.get("policy") == 7:
        prior = old.get("admin_change", {})
        calls = {key: value for key, value in prior.get("calls", {}).items() if project_phases[int(key)] < position}
        state["admin_change"] = {"calls": calls}
        if phase != 0:
            state["admin_change"]["plan"] = deepcopy(prior["plan"])
        if phase in {7, 4}:
            state["admin_change"]["goals"] = deepcopy(prior.get("goals", {}))
    return state
