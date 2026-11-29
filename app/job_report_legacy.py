from sqlalchemy import or_, select

from app.database import database
from app.models import Job, JobLog
from app.website_pipeline_state import phases


def build_job_ids(build):
    condition = Job.kind.in_(["BUILD", "PREVIEW"]) & (Job.payload["build_id"].astext == str(build.id))
    if build.update_request_id:
        condition = or_(condition, (Job.kind == "UPDATE") & (Job.payload["update_request_id"].astext == str(build.update_request_id)))
    return select(Job.id).where(condition)


def legacy_report(build):
    starts = list(
        database.session.scalars(
            select(JobLog)
            .where(JobLog.job_id.in_(build_job_ids(build)), JobLog.event == "BUILD:PIPELINE_ROUND_STARTED")
            .order_by(JobLog.created_at, JobLog.id)
        )
    )
    if not starts:
        return None
    reason = (
        "Aus protokollierten Schleifenstarts rekonstruiert; Nummerierung nach Protokollreihenfolge. "
        "Die Arbeitsdaten wurden bereits bereinigt. Genaue Phasenzeiten und Detailbefunde sind nicht mehr überliefert."
    )
    rounds = [
        {
            "number": number,
            "started_at": entry.created_at.isoformat(),
            "phases": {
                str(index): {
                    "label": label,
                    "status": "UNKNOWN",
                    "started_at": None,
                    "finished_at": None,
                    "reused": False,
                    "reason": "Phasendaten wurden vor der Verlaufsarchivierung bereinigt.",
                    "actions": [],
                }
                for index, label in enumerate(phases)
            },
        }
        for number, entry in enumerate(starts, 1)
    ]
    report = {
        "status": "PENDING",
        "round": len(rounds),
        "commit": None,
        "checks": [],
        "pipeline_status": "BLOCKED",
        "blocked_reason": reason,
        "rounds": rounds,
        "plan": None,
    }
    summary = {
        "round": len(rounds),
        "pipeline_status": "BLOCKED",
        "blocked_reason": reason,
        "passed": 0,
        "failed": 0,
        "pending": 0,
        "checks": [],
        "has_plan": False,
        "rounds": [{"number": entry["number"], "status": "UNKNOWN", "finished_at": None} for entry in rounds],
        "version": "legacy:" + str(starts[-1].id),
    }
    return {"report": report, "summary": summary}
