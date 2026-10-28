import hashlib
import json
from datetime import UTC, datetime

from flask import current_app, g

from app.agent_context import AgentRequestError, build_context
from app.build_progress import build_lock, check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Customer, JobLog, WebsiteBuild
from app.preview_approval_state import matches_approval
from app.preview_requirements import matches_publication, required_build_checks
from app.update_context import UpdateAuthorizationError
from app.website_health import HealthAlreadyRunning, health_record, perform_health
from app.website_publication import PublicationUnavailable, published_website


class PreviewUnavailable(RuntimeError):
    pass


def preview_state(build, customer, values):
    check_job_lease(lock=True)
    review = dict(build.review or {})
    try:
        approved = values.get("health_status") == "PASSED" and matches_approval(build, published_website(customer.slug))
    except PublicationUnavailable:
        approved = False
    if approved:
        values = {**values, "status": "APPROVED", "manual_review": "PASSED"}
    review["preview"] = {**review.get("preview", {}), **values}
    build.review = review
    customer.preview_status = "READY" if approved else "REVIEW_PENDING" if values.get("health_status") == "PASSED" else "PENDING"
    envelope = g.get("job_envelope")
    if envelope:
        database.session.add(JobLog(job_id=envelope["id"], event="PREVIEW:" + values["status"]))
    database.session.commit()


def check_preview(payload):
    build_id, brief = build_context(payload)
    with build_lock(build_id):
        check_job_lease()
        build = database.session.get(WebsiteBuild, build_id)
        customer = database.session.get(Customer, build.customer_id)
        if build.status != "PUSHED" or not build.commit_sha:
            raise PreviewUnavailable("Website-Build wurde noch nicht erfolgreich gepusht")
        review = dict(build.review or {})
        identity = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        if review.get("request") != identity:
            preview_state(build, customer, {"status": "APPROVAL_CHANGED", "manual_review": "PENDING"})
            raise PreviewUnavailable("Website-Erstellungsfreigabe wurde seit dem Build geändert")
        checks = review.get("checks", {})
        if any(checks.get(name) != "PASSED" for name in required_build_checks(build)):
            raise PreviewUnavailable("Verbindliche Build-Prüfungen sind nicht vollständig bestanden")
        started = review.get("preview", {}).get("started_at") or datetime.now(UTC).isoformat()
        publication = published_website(brief["slug"])
        matches = matches_publication(build, publication)
        if not matches:
            limit = current_app.config.get("WEBSITE_PUBLISH_TIMEOUT", 1800)
            expired = (datetime.now(UTC) - datetime.fromisoformat(started)).total_seconds() >= limit
            preview_state(build, customer, {"status": "PUBLICATION_TIMEOUT" if expired else "PUBLICATION_PENDING", "started_at": started})
            if expired:
                raise PreviewUnavailable("Website-Veröffentlichung wurde nicht rechtzeitig bestätigt")
            raise JobDeferred("PUBLICATION_PENDING")
        try:
            health = perform_health(brief["slug"])
        except HealthAlreadyRunning:
            expired = (datetime.now(UTC) - datetime.fromisoformat(started)).total_seconds() >= current_app.config.get("WEBSITE_PUBLISH_TIMEOUT", 1800)
            preview_state(build, customer, {"status": "HEALTH_TIMEOUT" if expired else "HEALTH_PENDING", "started_at": started})
            if expired:
                raise PreviewUnavailable("Website-Prüfung blieb zu lange durch eine andere Prüfung belegt") from None
            raise JobDeferred("HEALTH_BUSY", 10) from None
        check_job_lease(lock=True)
        build = database.session.get(WebsiteBuild, build_id)
        customer = database.session.get(Customer, build.customer_id)
        try:
            unchanged = build_context(payload)[1] == brief
        except (AgentRequestError, UpdateAuthorizationError):
            unchanged = False
        if not unchanged:
            preview_state(build, customer, {"status": "APPROVAL_CHANGED", "manual_review": "PENDING"})
            raise PreviewUnavailable("Website-Erstellungsfreigabe wurde während der Prüfung geändert")
        current = published_website(brief["slug"])
        result = health_record(health, current)
        passed = result["status"] == "PASSED" and not result["stale"] and matches_publication(build, current)
        preview_state(
            build,
            customer,
            {
                "status": "REVIEW_REQUIRED" if passed else "HEALTH_FAILED",
                "started_at": started,
                "health_status": result["status"],
                "checked_at": result["checked_at"],
                "publication_commit": result["commit"],
                "publication_sequence": result["sequence"],
                "manual_review": "PENDING",
            },
        )
        if not passed:
            raise PreviewUnavailable("Website-Erreichbarkeit oder Preview-Schutz ist nicht bestätigt")
