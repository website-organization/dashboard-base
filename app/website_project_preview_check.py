from datetime import UTC, datetime

from flask import current_app

from app.acceptance_gate import acceptance_gate_error
from app.build_progress import check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Customer, WebsiteBuild
from app.preview_requirements import matches_publication
from app.website_health import HealthAlreadyRunning, health_record, perform_health
from app.website_preview_state import preview_state
from app.website_project_gate import project_workflow_error
from app.website_publication import published_website


def check_project_preview(build, customer):
    if reason := project_workflow_error(build.review or {}):
        raise ValueError(reason)
    started = (build.review or {}).get("preview", {}).get("started_at") or datetime.now(UTC).isoformat()
    publication = published_website(customer.slug)
    if not matches_publication(build, publication):
        expired = (datetime.now(UTC) - datetime.fromisoformat(started)).total_seconds() >= current_app.config.get("WEBSITE_PUBLISH_TIMEOUT", 1800)
        preview_state(build, customer, {"status": "PUBLICATION_TIMEOUT" if expired else "PUBLICATION_PENDING", "started_at": started})
        if expired:
            raise ValueError("Website-Veröffentlichung wurde nicht rechtzeitig bestätigt")
        raise JobDeferred("PUBLICATION_PENDING")
    try:
        health = perform_health(customer.slug)
    except HealthAlreadyRunning:
        raise JobDeferred("HEALTH_BUSY", 10) from None
    check_job_lease(lock=True)
    build = database.session.get(WebsiteBuild, build.id)
    customer = database.session.get(Customer, build.customer_id)
    publication = published_website(customer.slug)
    result = health_record(health, publication)
    reason = acceptance_gate_error(build, publication)
    passed = result["status"] == "PASSED" and not result["stale"] and not reason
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
        raise ValueError(reason or "Website-Erreichbarkeit oder Vorschau-Schutz ist nicht bestätigt")
