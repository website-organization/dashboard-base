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
from app.source_function_execution import run_source_function_checks
from app.source_function_review import source_function_review_error
from app.update_context import UpdateAuthorizationError
from app.website_health import HealthAlreadyRunning, health_record, perform_health
from app.website_publication import PublicationUnavailable, published_website


class PreviewUnavailable(RuntimeError):
    pass


def preview_state(build, customer, values):
    check_job_lease(lock=True)
    review = dict(build.review or {})
    function_error = None
    try:
        publication = published_website(customer.slug)
        function_error = source_function_review_error(build, publication)
        approved = values.get("health_status") == "PASSED" and function_error is None and matches_approval(build, publication)
    except PublicationUnavailable:
        approved = False
        function_error = source_function_review_error(build, None)
    if approved:
        values = {**values, "status": "APPROVED", "manual_review": "PASSED"}
    elif function_error and values.get("health_status") == "PASSED":
        values = {**values, "status": "FUNCTIONS_PENDING", "manual_review": "PENDING", "function_error": function_error}
    review["preview"] = {**review.get("preview", {}), **values}
    if function_error is None:
        review["preview"].pop("function_error", None)
    build.review = review
    eligible = values.get("health_status") == "PASSED" and function_error is None
    customer.preview_status = "READY" if approved else "REVIEW_PENDING" if eligible else "PENDING"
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
            run_source_function_checks(build, customer, publication)
        except JobDeferred:
            preview_state(build, customer, {"status": "FUNCTIONS_PENDING", "started_at": started, "manual_review": "PENDING"})
            raise
        except (ValueError, KeyError, TypeError, OSError) as error:
            preview_state(build, customer, {"status": "FUNCTIONS_FAILED", "function_error": str(error)[:2000], "manual_review": "PENDING"})
            raise PreviewUnavailable(str(error)) from error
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
        if reason := source_function_review_error(build, current):
            raise PreviewUnavailable(reason)
