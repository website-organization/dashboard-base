import re
import secrets
from datetime import UTC, datetime

from flask import Blueprint, abort, g, jsonify
from sqlalchemy import select

from app.access import require_role
from app.database import database
from app.demo_cleanup_schedule import cancel_expired_demo_jobs
from app.models import AuditLog, Customer, Job, Target
from app.preview_version_lock import preview_version_lock
from app.queue import enqueue
from app.requests import json_body
from app.routes.jobs import job_record
from app.website_publication import PublicationUnavailable, published_website

preview_deletion = Blueprint("preview_deletion", __name__, url_prefix="/api")


@preview_deletion.post("/websites/<slug>/preview/delete")
@require_role("ADMIN")
def delete_preview(slug):
    body = json_body({"commit", "sequence", "confirmed"})
    if (
        set(body) != {"commit", "sequence", "confirmed"}
        or body["confirmed"] is not True
        or type(body["sequence"]) is not int
        or not 0 <= body["sequence"] <= 999999999999
        or not isinstance(body["commit"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", body["commit"])
    ):
        abort(400, "Die konkrete Vorschau-Löschung muss ausdrücklich bestätigt werden.")
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    if customer is None:
        abort(404, "Website nicht gefunden")
    database.session.execute(select(Target).where(Target.id == customer.target_id).with_for_update())
    database.session.execute(select(Customer).where(Customer.id == customer.id).with_for_update())
    try:
        with preview_version_lock(slug):
            publication = published_website(slug)
            if not publication:
                abort(404, "Vorschau ist nicht mehr vorhanden")
            if (publication["commit"], publication["sequence"]) != (body["commit"], body["sequence"]):
                abort(409, "Die Vorschau wurde geändert. Bitte die aktuellen Details erneut öffnen.")
            key = f"demo-manual-cleanup:{customer.id}:{publication['sequence']}:{publication['commit']}"
            job = database.session.scalar(select(Job).where(Job.deduplication_key == key).with_for_update())
            if job is None or job.status not in {"PENDING", "RUNNING"}:
                cancel_expired_demo_jobs(customer, "PREVIEW_REMOVED")
                payload = {
                    "customer_id": customer.id,
                    "publication": publication,
                    "reason": "ADMIN",
                    "operation": secrets.token_hex(16),
                    "state": {"requested_by": g.user.id},
                }
                if job is None:
                    identifier = enqueue("DEMO_CLEANUP", key, payload)
                    job = database.session.get(Job, identifier)
                else:
                    job.payload, job.status, job.attempts, job.last_error = payload, "PENDING", 0, None
                    job.lease_token, job.lease_until, job.available_at = None, None, datetime.now(UTC)
                database.session.add(AuditLog(actor_id=g.user.id, action="DELETE_PREVIEW_REQUESTED", entity=slug))
            database.session.commit()
            return jsonify(job_record(job)), 202
    except PublicationUnavailable as error:
        abort(503, str(error))
