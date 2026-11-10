from flask import Blueprint, g, jsonify

from app.access import require_role
from app.preview_deletion import request_preview_deletion
from app.requests import json_body
from app.routes.jobs import job_record

preview_deletion = Blueprint("preview_deletion", __name__, url_prefix="/api")


@preview_deletion.post("/websites/<slug>/preview/delete")
@require_role("ADMIN")
def delete_preview(slug):
    body = json_body({"commit", "sequence", "confirmed"})
    return jsonify(job_record(request_preview_deletion(slug, body, g.user.id))), 202
