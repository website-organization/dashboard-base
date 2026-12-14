from app.acceptance_contract import checks_for
from app.job_compact_review import generation_progress
from app.job_iteration_report import iteration_check_records
from app.planning_progress_files import read_planning_progress
from app.source_function_inventory import inventory_digest
from app.technical_cleanup_records import cleanup_is_live
from app.website_inspection_status import public_inspection_phase
from app.website_pipeline_phases import phase_order


def job_acceptance_summary(build, review, job=None):
    if build is None or not any(key in review for key in ("acceptance", "pipeline")):
        return None
    report, pipeline = review.get("acceptance", {}), review.get("pipeline", {})
    records = report.get("checks", {})
    independent = review.get("independent_website", False)
    single_run = independent and pipeline.get("policy", 1) >= 5
    if independent:
        records = iteration_check_records(review, pipeline.get("round", 1))
    definitions = {key: (entry["label"],) for key, entry in records.items()} if independent else checks_for(review)
    cleanup = review.get("technical_cleanup", {})
    running_cleanup = cleanup.get("nodes", {}).get("0:phase", {}).get("status") == "RUNNING"
    cleanup_live = cleanup_is_live(cleanup) if running_cleanup else False
    summaries = [
        {
            "id": key,
            "label": definition[0],
            "status": records.get(key, {}).get("status", "PENDING"),
            "findings": len(records.get(key, {}).get("findings", [])),
            "reused": bool(records.get(key, {}).get("reused")),
            "checked_at": records.get(key, {}).get("checked_at"),
        }
        for key, definition in definitions.items()
    ]
    rounds = []
    for entry in pipeline.get("rounds", []):
        if single_run and entry["number"] != pipeline.get("round"):
            continue
        phases = [
            public_inspection_phase(value, review, entry["number"]) if key == "4" else value
            for key, value in entry.get("phases", {}).items()
            if int(key) in phase_order(pipeline) and (not single_run or key != "8")
        ]
        states = {phase["status"] for phase in phases}
        status = (
            "BLOCKED"
            if "BLOCKED" in states
            else "RUNNING"
            if not entry.get("finished_at")
            else "PASSED"
            if states <= {"PASSED", "COMPLETED"}
            else "FAILED"
        )
        if independent and not single_run and entry.get("finished_at"):
            results = review.get("phase_results", {}).get(str(entry["number"]), {})
            status = "PASSED" if results.get("8", {}).get("required") is False else "FAILED"
        if entry["number"] == cleanup.get("outer_round") and running_cleanup and not cleanup_live:
            status = "BLOCKED"
        if entry["number"] == pipeline.get("round") and pipeline.get("status") == "COMPLETED":
            status = "COMPLETED"
        rounds.append({"number": entry["number"], "status": status, "started_at": entry.get("started_at"), "finished_at": entry.get("finished_at")})
    timestamps = [entry["checked_at"] for entry in summaries if entry["checked_at"]]
    if review.get("retry_updated_at"):
        timestamps.append(review["retry_updated_at"])
    if review.get("inspection_updated_at"):
        timestamps.append(review["inspection_updated_at"])
    timestamps.extend(stage["updated_at"] for stage in review.get("website_planning", {}).values() if stage.get("updated_at"))
    if review.get("technical_cleanup", {}).get("updated_at"):
        timestamps.append(review["technical_cleanup"]["updated_at"])
    if pipeline.get("rounds"):
        for phase in pipeline["rounds"][-1].get("phases", {}).values():
            timestamps.extend(
                action.get("finished_at") or action.get("started_at")
                for action in phase.get("actions", [])
                if action.get("finished_at") or action.get("started_at")
            )
    current = pipeline.get("round", report.get("round", 0))
    tracking = read_planning_progress(build.id, current) if current else {}
    test_tracking = read_planning_progress(build.id, current, 4) if current and not independent else {}
    runtime = f"{job.status}:{job.paused}:{job.run_sequence}:{job.finished_at}:{job.report_deleted_at}" if job else ""
    runtime += ":cleanup:" + str(cleanup_live)
    planning_version = f"{tracking.get('updated_at', '')}:{test_tracking.get('updated_at', '')}:{review.get('admin_change_updated_at', '')}"
    generation_version = inventory_digest(generation_progress(review)) + str(review.get("source_capture_progress", {}).get("revision", ""))
    return {
        "round": current,
        "single_run": single_run,
        "pipeline_status": pipeline.get("status", "RUNNING"),
        "blocked_reason": pipeline.get("blocked_reason"),
        "passed": sum(entry["status"] == "PASSED" for entry in summaries),
        "failed": sum(entry["status"] in {"FAILED", "BLOCKED"} for entry in summaries),
        "pending": sum(entry["status"] in {"PENDING", "RUNNING"} for entry in summaries),
        "checks": summaries,
        "rounds": rounds,
        "has_plan": review.get("acceptance_has_plan", bool(report.get("plan"))),
        "version": f"{current}:{build.commit_sha}:{max(timestamps, default='')}:{planning_version}:{runtime}:{generation_version}",
    }
