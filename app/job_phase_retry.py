import secrets
from datetime import UTC, datetime, timedelta

from flask import abort, g
from sqlalchemy import select

from app.admin_change_identity import admin_change_job_id
from app.database import database
from app.job_history import cancel_job, requeue_job
from app.job_phase_retry_allowed import phase_retry_allowed
from app.models import AuditLog, Job, JobLog, JobReport, UpdateRequest, WebsiteBuild
from app.website_phase_retry_state import reset_phase_results
from app.website_pipeline_phases import phase_order


def retry_job_phase(build_id, number, phase, generation):
    change_job = admin_change_job_id(build_id)
    job = database.session.scalar(
        select(Job)
        .where(Job.id == change_job if change_job else (Job.kind == "BUILD") & (Job.payload["build_id"].astext == str(build_id)))
        .order_by(Job.id.desc())
        .limit(1)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if job is not None and job.wait_reason in {"DELETE_REQUESTED", "DELETE_FAILED"}:
        abort(409, "Der Website-Auftrag ist zum Löschen vorgesehen")
    if job is None:
        abort(409, "Website-Auftrag fehlt")
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.id == build_id).with_for_update())
    if build is None:
        abort(409, "Website-Kontext fehlt")
    review = build.review or {}
    if not phase_retry_allowed(build, review):
        abort(409, "Nur unveröffentlichte oder noch nicht für Kunden freigegebene Website-Erstellungsphasen können erneut versucht werden")
    if job.data_cleaned or job.report_deleted_at or job.status == "CANCELLED":
        abort(409, "Die Arbeitsdaten dieses Auftrags sind nicht mehr verfügbar")
    if review.get("phase_retry_cleanup"):
        abort(409, "Ein erneuter Versuch ist bereits eingeplant")
    iteration = next((entry for entry in review.get("pipeline", {}).get("rounds", []) if entry["number"] == number), {})
    record = iteration.get("phases", {}).get(str(phase), {})
    if phase not in phase_order(review.get("pipeline", {})) or not record.get("started_at"):
        abort(409, "Diese Phase wurde noch nicht begonnen")
    if record.get("retry_generation", 0) != generation:
        abort(409, "Die Phase wurde inzwischen erneut gestartet. Bitte die Ansicht aktualisieren")
    checkpoint = review.get("lead_git", {}).get("before", {}).get(f"{number}:{phase}")
    if not checkpoint:
        abort(409, "Für diese Phase existiert noch kein vollständiger Git-Ausgangsstand. Frühere Stände können nicht rückwirkend gesichert werden.")
    now = datetime.now(UTC)
    state = reset_phase_results(review, number, phase, now.isoformat())
    if build.commit_sha:
        state["token"] = secrets.token_hex(16)
        build.commit_sha = None
        previews = database.session.scalars(
            select(Job).where(Job.kind == "PREVIEW", Job.payload["build_id"].astext == str(build.id), Job.status.in_(["PENDING", "RUNNING"]))
        )
        for preview in previews:
            cancel_job(preview, "PHASE_RETRY_REQUESTED")
    state["phase_retry_cleanup"]["git_commit"] = checkpoint
    if job.paused:
        database.session.add(JobLog(job_id=job.id, event="MANUAL_RESUME"))
    requeue_job(job, now)
    job.paused = False
    job.available_at = now + timedelta(seconds=2)
    job.data_cleaned = False
    if change_job:
        request = database.session.get(UpdateRequest, build.update_request_id)
        request.status, request.last_error = "PENDING", None
    build.status = "REPAIR_PENDING"
    build.review = state
    archived = database.session.get(JobReport, build.id)
    if archived:
        database.session.delete(archived)
    database.session.add(JobLog(job_id=job.id, event=f"PHASE_RETRY_REQUESTED:{number}:{phase}"))
    database.session.add(AuditLog(actor_id=g.user.id, action="RETRY_JOB_PHASE", entity=f"{job.id}:{number}:{phase}"))
    database.session.commit()
