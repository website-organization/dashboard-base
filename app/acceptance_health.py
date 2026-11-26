from sqlalchemy import select

from app.acceptance_preview import record_preview_check
from app.database import database
from app.job_action_required import JobActionRequired
from app.models import WebsiteHealth
from app.website_health import health_record, perform_health


def check_acceptance_health(build, customer, publication):
    health = database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == customer.slug, WebsiteHealth.mode == "preview"))
    current = health_record(health, publication)
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    observed = health.result.get("responses", {}).get("https", {}).get("release") if health else None
    if current["status"] != "PASSED" or current["stale"] or observed != release:
        health = perform_health(customer.slug)
        current = health_record(health, publication)
    failures = health.result.get("failures", [])
    responses = health.result.get("responses", {})
    reachable = not current["stale"] and (health.result.get("status") == "PASSED" or set(failures) == {"PREVIEW_AUTH_FAILED"})
    reachable = reachable and responses.get("https", {}).get("status") == 200 and responses.get("https", {}).get("html") is True
    protected = not current["stale"] and responses.get("https_anonymous", {}).get("status") == 401
    protected = protected and responses.get("https", {}).get("status") == 200
    wrong_version = reachable and responses.get("https", {}).get("release") != release
    if wrong_version:
        record_preview_check(build, "publication", publication, "FAILED", {"expected_release": release, "responses": responses})
    record_preview_check(build, "reachability", publication, "PENDING" if wrong_version else "PASSED" if reachable else "FAILED", health.result)
    record_preview_check(build, "preview_protection", publication, "PENDING" if wrong_version else "PASSED" if protected else "FAILED", health.result)
    if not reachable or not protected or wrong_version:
        reason = "; ".join(current["failures"]) or "Erreichbarkeit oder Vorschau-Schutz besitzt keinen gültigen Nachweis."
        if wrong_version:
            reason = "Der HTTP-Prüfbeleg gehört zu einer anderen veröffentlichten Website-Version."
        pipeline = {**build.review.get("pipeline", {}), "status": "BLOCKED", "blocked_reason": reason}
        build.review = {**build.review, "pipeline": pipeline}
        database.session.commit()
        raise JobActionRequired(reason)
    return health
