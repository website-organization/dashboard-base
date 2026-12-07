from flask import abort, jsonify

from app.access import require_role
from app.job_cleanup_request import request_job_cleanup
from app.job_controls import control_jobs
from app.job_deletion_request import request_job_deletion
from app.job_phase_retry import retry_job_phase
from app.requests import json_body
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


@jobs.post("/jobs/<int:job_id>/cleanup")
@require_role("ADMIN")
def cleanup_job(job_id):
    request_job_cleanup(detail_context(job_id)[2])
    return jsonify(status="ok")


@jobs.post("/jobs/<int:job_id>/rounds/<int:number>/phases/<int:phase>/retry")
@require_role("ADMIN")
def retry_phase(job_id, number, phase):
    body = json_body({"retry_generation"})
    generation = body.get("retry_generation")
    if type(generation) is not int or generation < 0 or number > 2147483647:
        abort(400, "Ungültiger Phasenversuch")
    build = detail_context(job_id)[0][4]
    if build is None:
        abort(409, "Website-Kontext fehlt")
    retry_job_phase(build.id, number, phase, generation)
    return jsonify(status="ok")


@jobs.delete("/jobs/<int:job_id>")
@require_role("ADMIN")
def delete_generation_job(job_id):
    row, _, identifiers = detail_context(job_id)
    request_job_deletion(row, identifiers)
    return jsonify(status="ok"), 202
