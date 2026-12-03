from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.domain_retry import prepare_domain_retry
from app.job_acceptance_report import job_acceptance_report
from app.job_acceptance_summary import job_acceptance_summary
from app.job_activity import activity_records, log_records
from app.job_build_progress import job_build_progress
from app.job_compact_review import job_review
from app.job_context import job_query, related_jobs
from app.job_history import requeue_job
from app.job_inventory import job_record, list_job_inventory, retry_blocked_reason, workflow_record
from app.job_report_errors import JobRoundNotFound
from app.job_report_history import history_report, history_summary
from app.job_report_storage import report_deleted, report_sizes, without_plan_contents
from app.job_retry import prepare_build_retry
from app.job_timing import job_timing
from app.job_workflow_query import workflow_query, workflow_root
from app.models import AuditLog, Job, JobLog

jobs = Blueprint("jobs", __name__, url_prefix="/api")


@jobs.get("/jobs")
@require_role("ADMIN")
def list_jobs():
    return jsonify(list_job_inventory())


@jobs.get("/jobs/<int:job_id>")
@require_role("ADMIN")
def job_details(job_id):
    row, workflow, identifiers = detail_context(job_id)
    job, _, _, _, build = row[:5]
    compact = request.args.get("compact", "false")
    if compact not in {"true", "false"}:
        abort(400, "Ungültige Detailansicht")
    deleted = report_deleted(row)
    review = job_review(build) if compact == "true" else (build.review or {}) if build else {}
    activity = {"attempts": [], "logs": []} if compact == "true" else activity_records(identifiers)
    return jsonify(
        job=workflow_record(row, review) if len(row) > 5 else job_record(row, review, report_sizes([build.id]).get(build.id, 0) if build else 0),
        **activity,
        workflow=[job_record(item, review) for item in workflow],
        build_progress=job_build_progress(job, build, review),
        acceptance_report=None
        if compact == "true"
        else (
            without_plan_contents(job_acceptance_report(build, review) or history_report(build))
            if deleted
            else job_acceptance_report(build, review) or history_report(build)
        ),
        acceptance_summary=(job_acceptance_summary(build, review, job) or history_summary(build)) if compact == "true" else None,
    )


@jobs.get("/jobs/<int:job_id>/acceptance-report")
@require_role("ADMIN")
def job_report(job_id):
    row = detail_context(job_id)[0]
    number = request.args.get("round")
    if number is not None and (not number.isascii() or not number.isdigit() or not 1 <= int(number) <= 2147483647):
        abort(400, "Ungültige Schleife")
    try:
        selected = int(number) if number is not None else None
        report = job_acceptance_report(row[4], round_number=selected, current_only=True)
        report = report or history_report(row[4], selected, current_only=True)
        return jsonify(without_plan_contents(report) if report_deleted(row) else report)
    except JobRoundNotFound:
        abort(404, "Prüfschleife fehlt")


@jobs.get("/jobs/<int:job_id>/timing")
@require_role("ADMIN")
def job_runtime(job_id):
    row, _, identifiers = detail_context(job_id)
    return jsonify(job_timing(identifiers, row[4]))


@jobs.get("/jobs/<int:job_id>/activity")
@require_role("ADMIN")
def job_activity(job_id):
    return jsonify(activity_records(detail_context(job_id)[2]))


@jobs.get("/jobs/<int:job_id>/logs")
@require_role("ADMIN")
def job_logs(job_id):
    return jsonify(log_records(detail_context(job_id)[2]))


def detail_context(job_id):
    if job_id > 2147483647:
        abort(404, "Auftrag fehlt")
    row = database.session.execute(workflow_query().where(workflow_root.id == job_id)).one_or_none()
    if row is None:
        row = database.session.execute(job_query().where(Job.id == job_id)).one_or_none()
    if row is None:
        abort(404, "Auftrag fehlt")
    job, customer, _, _, build = row[:5]
    workflow = list(database.session.execute(related_jobs(job, customer, build)))
    identifiers = [item[0].id for item in workflow] if len(row) > 5 and build else [job.id]
    return row, workflow, identifiers


@jobs.post("/jobs/<int:job_id>/retry")
@require_role("ADMIN")
def retry_job(job_id):
    row = detail_context(job_id)[0]
    job = database.session.scalar(select(Job).where(Job.id == row[0].id).with_for_update())
    if job is None:
        abort(404, "Auftrag fehlt")
    blocked = retry_blocked_reason(job)
    if blocked:
        abort(409, blocked)
    prepare_build_retry(job)
    prepare_domain_retry(job)
    requeue_job(job)
    database.session.add(JobLog(job_id=job.id, event="RETRY_REQUESTED"))
    database.session.add(AuditLog(actor_id=g.user.id, action="RETRY_JOB", entity=str(job_id)))
    database.session.commit()
    result = database.session.execute(workflow_query().where(workflow_root.id == job_id)).one_or_none() if len(row) > 5 else None
    return jsonify(workflow_record(result) if result else job_record(database.session.execute(job_query().where(Job.id == job.id)).one()))
