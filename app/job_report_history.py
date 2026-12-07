from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.database import database
from app.job_acceptance_report import job_acceptance_report
from app.job_acceptance_summary import job_acceptance_summary
from app.job_planning_plans import archive_planning_contents, pack_planning_contents
from app.job_report_errors import JobRoundNotFound
from app.job_report_legacy import build_job_ids, legacy_report
from app.models import Job, JobReport


def archive_build_report(build):
    deleted = database.session.scalar(select(Job.id).where(Job.id.in_(build_job_ids(build)), Job.report_deleted_at.is_not(None)).limit(1))
    if deleted:
        return
    with database.engine.connect() as connection:
        if connection.scalar(select(JobReport.build_id).where(JobReport.build_id == build.id)):
            return
    review = build.review or {}
    report = job_acceptance_report(build, review)
    if report is None:
        return
    for entry in report["rounds"]:
        keep = {"number", "started_at", "finished_at", "phases", "checks", "plan", "planning", "test_planning", "inspection_pages", "work_pages"}
        keep.add("website_planning")
        for key in set(entry) - keep:
            entry.pop(key)
        for phase in entry["phases"].values():
            keep_phase = {"label", "status", "started_at", "finished_at", "reused", "reason", "findings", "actions", "previous_windows"}
            for key in set(phase) - keep_phase - {"admin_change", "agent_instructions"}:
                phase.pop(key)
    report.update(pack_planning_contents(archive_planning_contents(build, review)))
    summary = job_acceptance_summary(build, review)
    for entry in report["rounds"]:
        if entry["number"] == summary["round"]:
            entry.update(checks=report["checks"], plan=report["plan"])
    terminal = database.session.scalar(
        select(Job).where(Job.id.in_(build_job_ids(build)), Job.status == "CANCELLED").order_by(Job.finished_at, Job.id).limit(1)
    )
    if terminal:
        ended = terminal.finished_at.isoformat() if terminal.finished_at else None
        reason = "Auftrag wurde abgebrochen. Arbeitsdateien wurden bereinigt; der technische Bericht bleibt erhalten."
        report.update(pipeline_status="BLOCKED", blocked_reason=reason)
        summary.update(pipeline_status="BLOCKED", blocked_reason=reason, version="archived:" + str(terminal.id) + ":" + str(ended))
        for entry in report["rounds"]:
            if not entry.get("finished_at") and ended:
                entry["finished_at"] = ended
                for phase in entry["phases"].values():
                    if phase["status"] == "RUNNING":
                        phase.update(status="BLOCKED", finished_at=ended, reason="Auftrag wurde abgebrochen.")
                    for action in phase["actions"]:
                        if action["status"] == "RUNNING":
                            action.update(status="BLOCKED", finished_at=ended, reason="Auftrag wurde abgebrochen.")
        for entry in summary["rounds"]:
            if entry["status"] == "RUNNING":
                entry.update(status="BLOCKED", finished_at=ended)
    with database.engine.begin() as connection:
        connection.execute(
            insert(JobReport).values(build_id=build.id, summary=summary, report=report).on_conflict_do_nothing(index_elements=["build_id"])
        )


def history_summary(build):
    if build is None:
        return None
    saved = database.session.scalar(select(JobReport.summary).where(JobReport.build_id == build.id))
    return saved if saved is not None else (legacy_report(build) or {}).get("summary")


def history_report(build, number=None, current_only=False):
    if build is None:
        return None
    saved = database.session.scalar(select(JobReport.report).where(JobReport.build_id == build.id))
    report = saved if saved is not None else (legacy_report(build) or {}).get("report")
    if report is None:
        return None
    report.pop("_planning_plans", None)
    report.pop("_planning_documents", None)
    if number is not None:
        selected = next((entry for entry in report["rounds"] if entry["number"] == number), None)
        if selected is None:
            raise JobRoundNotFound("Prüfschleife fehlt")
        report.update(
            rounds=[selected],
            checks=selected.get("checks", report["checks"]),
            plan=selected.get("plan", report["plan"]),
            inspection_pages=selected.get("inspection_pages", []),
        )
    elif current_only:
        report["rounds"] = []
    return report
