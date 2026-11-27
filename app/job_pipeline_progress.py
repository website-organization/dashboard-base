from app.job_descriptions import failure_description
from app.website_pipeline_state import phases


def pipeline_build_progress(job, review):
    pipeline = review["pipeline"]
    rounds = pipeline.get("rounds", [])
    current = rounds[-1] if rounds else {}
    records = current.get("phases", {})
    result = []
    for index, label in enumerate(phases):
        record = records.get(str(index), {})
        actions = record.get("actions", [])
        status = record.get("status", "PENDING")
        reason = record.get("reason")
        if status == "RUNNING" and job.status in {"FAILED", "CANCELLED"}:
            status = "FAILED" if job.status == "FAILED" else "BLOCKED"
            reason = failure_description(job.last_error) if job.last_error else "Auftrag wurde beendet."
        if pipeline.get("status") == "BLOCKED" and pipeline.get("phase") == index:
            status, reason = "BLOCKED", pipeline.get("blocked_reason")
        completed = sum(action["status"] in {"COMPLETED", "REUSED"} for action in actions)
        failed = sum(action["status"] == "FAILED" for action in actions)
        reused = sum(bool(action.get("reused")) for action in actions)
        detail = f"Runde {pipeline['round']} · {completed}/{len(actions)} Aktionen abgeschlossen · {failed} fehlgeschlagen · {reused} wiederverwendet"
        if index == 4:
            checks = review.get("acceptance", {}).get("checks", {})
            if checks:
                completed = sum(check["status"] == "PASSED" for check in checks.values())
                total = len(checks)
                detail += f" · {completed}/{total} Prüfungen bestanden"
            else:
                total = None
        else:
            total = len(actions) or None
        updated = [action.get("finished_at") or action["started_at"] for action in actions]
        attempts = sum(bool(entry.get("phases", {}).get(str(index), {}).get("started_at")) for entry in rounds)
        result.append(
            {
                "id": "pipeline_phase_" + str(index),
                "label": label,
                "status": status,
                "started_at": record.get("started_at"),
                "updated_at": record.get("finished_at") or max(updated, default=None),
                "finished_at": record.get("finished_at"),
                "attempts": attempts,
                "completed": completed if total is not None else None,
                "total": total,
                "count_label": detail,
                "reason": reason,
            }
        )
    return {"steps": result, "has_recorded_history": bool(rounds)}
