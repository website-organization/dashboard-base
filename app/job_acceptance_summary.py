from app.acceptance_contract import checks
from app.planning_progress_files import read_planning_progress


def job_acceptance_summary(build, review, job=None):
    if build is None or not any(key in review for key in ("acceptance", "pipeline")):
        return None
    report, pipeline = review.get("acceptance", {}), review.get("pipeline", {})
    records = report.get("checks", {})
    summaries = [
        {
            "id": key,
            "label": definition[0],
            "status": records.get(key, {}).get("status", "PENDING"),
            "findings": len(records.get(key, {}).get("findings", [])),
            "reused": bool(records.get(key, {}).get("reused")),
            "checked_at": records.get(key, {}).get("checked_at"),
        }
        for key, definition in checks.items()
    ]
    rounds = []
    for entry in pipeline.get("rounds", []):
        phases = entry.get("phases", {}).values()
        states = {phase["status"] for phase in phases}
        status = "BLOCKED" if "BLOCKED" in states else "RUNNING" if not entry.get("finished_at") else "PASSED" if states == {"PASSED"} else "FAILED"
        rounds.append({"number": entry["number"], "status": status, "started_at": entry.get("started_at"), "finished_at": entry.get("finished_at")})
    timestamps = [entry["checked_at"] for entry in summaries if entry["checked_at"]]
    if pipeline.get("rounds"):
        for phase in pipeline["rounds"][-1].get("phases", {}).values():
            timestamps.extend(action.get("finished_at") or action["started_at"] for action in phase.get("actions", []))
    current = pipeline.get("round", report.get("round", 0))
    tracking = read_planning_progress(build.id, current) if current else {}
    test_tracking = read_planning_progress(build.id, current, 4) if current else {}
    runtime = f"{job.status}:{job.paused}:{job.run_sequence}:{job.finished_at}:{job.report_deleted_at}" if job else ""
    planning_version = f"{tracking.get('updated_at', '')}:{test_tracking.get('updated_at', '')}"
    return {
        "round": current,
        "pipeline_status": pipeline.get("status", "RUNNING"),
        "blocked_reason": pipeline.get("blocked_reason"),
        "passed": sum(entry["status"] == "PASSED" for entry in summaries),
        "failed": sum(entry["status"] in {"FAILED", "BLOCKED"} for entry in summaries),
        "pending": sum(entry["status"] in {"PENDING", "RUNNING"} for entry in summaries),
        "checks": summaries,
        "rounds": rounds,
        "has_plan": bool(report.get("plan")),
        "version": f"{current}:{build.commit_sha}:{max(timestamps, default='')}:{planning_version}:{runtime}",
    }
