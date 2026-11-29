from flask import jsonify

from app.access import require_role
from app.job_controls import control_jobs
from app.routes.jobs import detail_context, jobs


def control(job_id, action):
    control_jobs(detail_context(job_id)[2], action)
    return jsonify(status="ok")


@jobs.post("/jobs/<int:job_id>/pause")
@require_role("ADMIN")
def pause_job(job_id):
    return control(job_id, "pause")


@jobs.post("/jobs/<int:job_id>/resume")
@require_role("ADMIN")
def resume_job(job_id):
    return control(job_id, "resume")


@jobs.post("/jobs/<int:job_id>/cancel")
@require_role("ADMIN")
def cancel_job(job_id):
    return control(job_id, "cancel")
