from flask import Blueprint, g, jsonify

from app.access import require_role
from app.database import database
from app.job_context import job_query
from app.job_inventory import job_record
from app.models import Job
from app.preview_deletion import request_preview_deletion
from app.requests import json_body

preview_deletion = Blueprint("preview_deletion", __name__, url_prefix="/api")


@preview_deletion.post("/websites/<slug>/preview/delete")
@require_role("ADMIN")
def delete_preview(slug):
    body = json_body({"commit", "sequence", "confirmed"})
    job = request_preview_deletion(slug, body, g.user.id)
    row = database.session.execute(job_query().where(Job.id == job.id)).one()
    return jsonify(job_record(row)), 202
