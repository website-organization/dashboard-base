from app.website_inspection_status import public_inspection_phase


def selected(value, fields):
    return {key: value[key] for key in fields if key in value}


def retry_windows(windows):
    return [selected(window, ("started_at", "finished_at", "activities")) for window in windows if window.get("activities") == []]


def generation_progress(state):
    generation = state.get("project_generation", {})
    return {
        **selected(generation, ("round", "completed", "current_pages")),
        "goals": {key: selected(value, ("status", "error")) for key, value in generation.get("goals", {}).items()},
    }


def compact_job_review(state):
    if not state.get("independent_website") or not state.get("pipeline"):
        return None
    result = selected(
        state, ("stage", "independent_website", "retry_updated_at", "inspection_updated_at", "admin_change_updated_at", "source_capture_progress")
    )
    result["project_generation"] = generation_progress(state)
    pipeline = state["pipeline"]
    result["pipeline"] = selected(pipeline, ("policy", "technical_cleanup_policy", "round", "phase", "status", "blocked_reason"))
    rounds = []
    for iteration in pipeline.get("rounds", []):
        entry = selected(iteration, ("number", "started_at", "finished_at"))
        entry["phases"] = {}
        for key, phase in iteration.get("phases", {}).items():
            if key == "4":
                phase = public_inspection_phase(phase, state, iteration["number"])
            record = selected(phase, ("label", "status", "started_at", "finished_at", "reason", "reused", "retry_generation"))
            record["actions"] = [selected(action, ("name", "status", "started_at", "finished_at", "reused")) for action in phase.get("actions", [])]
            record["previous_windows"] = retry_windows(phase.get("previous_windows", []))
            entry["phases"][key] = record
        rounds.append(entry)
    result["pipeline"]["rounds"] = rounds
    result["website_planning"] = {key: selected(value, ("updated_at",)) for key, value in state.get("website_planning", {}).items()}
    result["phase_results"] = {}
    for number, phases in state.get("phase_results", {}).items():
        result["phase_results"][number] = {
            "4": {
                "areas": {
                    area: {
                        **selected(value, ("status", "evaluation_incomplete")),
                        "execution_errors": bool(value.get("execution_errors")),
                        "findings": [selected(finding, ("id", "status")) for finding in value.get("findings", [])],
                    }
                    for area, value in phases.get("4", {}).get("areas", {}).items()
                }
            },
            "8": selected(phases.get("8", {}), ("required",)),
        }
    result["acceptance"] = {"checks": {key: selected(value, ("status",)) for key, value in state.get("acceptance", {}).get("checks", {}).items()}}
    result["acceptance_has_plan"] = bool(state.get("acceptance", {}).get("plan"))
    cleanup = state.get("technical_cleanup", {})
    result["technical_cleanup"] = selected(
        cleanup, ("outer_round", "run", "reason", "owner", "owner_job_id", "lease_token", "observed_at", "updated_at")
    )
    result["technical_cleanup"]["nodes"] = {
        key: {
            **selected(value, ("status", "started_at", "finished_at", "activities")),
            "reason": "Nicht erforderlich" if value.get("reason") == "Nicht erforderlich" else None,
        }
        for key, value in cleanup.get("nodes", {}).items()
    }
    if cleanup.get("previous_findings"):
        result["technical_cleanup"]["previous_findings"] = [selected(value, ("phase", "action")) for value in cleanup["previous_findings"]]
    result["phase_time_history"] = {key: retry_windows(windows) for key, windows in state.get("phase_time_history", {}).items()}
    return result


def job_review(build):
    if build is None:
        return {}
    summary = build.review_summary or {}
    cached = summary.get("job_view")
    if isinstance(cached, dict):
        phases = cached.get("phase_results", {}).values()
        areas = [area for phase in phases for area in phase.get("4", {}).get("areas", {}).values()]
        if any("execution_errors" not in area for area in areas):
            return compact_job_review(build.review or {}) or cached
        return cached
    return build.review or {}
