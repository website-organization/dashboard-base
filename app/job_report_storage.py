from datetime import UTC, datetime

from flask import abort, g
from sqlalchemy import func, select

from app.database import database
from app.job_report_legacy import build_job_ids
from app.models import AuditLog, Job, JobLog, JobReport


def report_sizes(build_ids):
    identifiers = {value for value in build_ids if value is not None}
    if not identifiers:
        return {}
    size = func.pg_column_size(JobReport.summary) + func.pg_column_size(JobReport.report)
    return dict(database.session.execute(select(JobReport.build_id, size).where(JobReport.build_id.in_(identifiers))).all())


def report_deleted(row):
    return (row[5] if len(row) > 5 else row[0]).report_deleted_at is not None


def delete_job_reports(row, identifiers):
    build = row[4]
    if build is not None:
        identifiers = list(database.session.scalars(build_job_ids(build)))
    jobs = list(
        database.session.scalars(
            select(Job).where(Job.id.in_(identifiers)).order_by(Job.id).with_for_update().execution_options(populate_existing=True)
        )
    )
    if any(job.status in {"PENDING", "RUNNING"} for job in jobs):
        abort(409, "Berichte können nur bei beendeten Aufträgen gelöscht werden.")
    if any(
        job.status == "CANCELLED" and job.last_error == "MANUAL_CANCEL" and job.data_cleaned is False and job.wait_reason != "CLEANUP_FAILED"
        for job in jobs
    ):
        abort(409, "Die Arbeitsdaten werden noch bereinigt. Bitte anschließend die Berichte löschen.")
    if build is not None:
        archived = database.session.scalar(select(JobReport).where(JobReport.build_id == build.id).with_for_update())
        if archived:
            content = dict(archived.report)
            content.pop("_planning_plans", None)
            content.pop("_planning_documents", None)
            archived.report = without_plan_contents(content)
            archived.summary = {**archived.summary, "version": archived.summary["version"] + ":plans-deleted"}
    for job in jobs:
        job.report_deleted_at = datetime.now(UTC)
    root = min(identifiers)
    database.session.add(JobLog(job_id=root, event="PLAN_REPORTS_DELETED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="DELETE_PLAN_REPORTS", entity=str(root)))
    database.session.commit()


def without_plan_contents(report):
    if report:
        for entry in report.get("rounds", []):
            for field in ("planning", "test_planning"):
                for scope in (entry.get(field) or {}).get("scopes", []):
                    scope["plan_available"] = False
    return report
