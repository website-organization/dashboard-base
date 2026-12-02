import hashlib
import json
from datetime import UTC, datetime

from flask import current_app

from app.acceptance_browser_execution import check_busy_health_browser, run_browser_acceptance
from app.acceptance_browser_gate import require_browser_prerequisites
from app.acceptance_gate import acceptance_gate_error
from app.acceptance_health import check_acceptance_health
from app.acceptance_preview import finish_acceptance, record_preview_check
from app.acceptance_wait import await_acceptance_build
from app.agent_context import AgentRequestError, build_context
from app.build_progress import BuildProgress, build_lock, check_job_lease
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Customer, WebsiteBuild
from app.pipeline_round_actions import record_round_finding, round_failures
from app.preview_check_failure import defer_preview_correction
from app.preview_requirements import matches_publication, required_artifact_checks
from app.source_function_review import source_function_review_error
from app.update_context import UpdateAuthorizationError
from app.website_health import HealthAlreadyRunning, health_record, perform_health
from app.website_preview_state import preview_state
from app.website_publication import published_website


class PreviewUnavailable(RuntimeError):
    pass


def check_preview(payload):
    build_id, brief = build_context(payload)
    with build_lock(build_id):
        check_job_lease()
        build = database.session.get(WebsiteBuild, build_id)
        customer = database.session.get(Customer, build.customer_id)
        if build.status != "PUSHED" or not build.commit_sha:
            if "pipeline" in (build.review or {}):
                await_acceptance_build(build)
            raise PreviewUnavailable("Website-Build wurde noch nicht erfolgreich gepusht")
        review = dict(build.review or {})
        identity = hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        if review.get("request") != identity:
            preview_state(build, customer, {"status": "APPROVAL_CHANGED", "manual_review": "PENDING"})
            raise PreviewUnavailable("Website-Erstellungsfreigabe wurde seit dem Build geändert")
        if review.get("independent_website"):
            from app.website_project_preview_check import check_project_preview

            check_project_preview(build, customer)
            return
        checks = review.get("checks", {})
        if any(checks.get(name) != "PASSED" for name in required_artifact_checks(build)):
            defer_preview_correction(payload, build, "selective_build", "Verbindlicher Build-Nachweis fehlt")
        started = review.get("preview", {}).get("started_at") or datetime.now(UTC).isoformat()
        try:
            publication = published_website(brief["slug"])
        except round_failures as error:
            record_round_finding(BuildProgress(payload), 4, "publication", error)
            defer_preview_correction(payload, build, "publication", str(error))
        matches = matches_publication(build, publication)
        if not matches:
            limit = current_app.config.get("WEBSITE_PUBLISH_TIMEOUT", 1800)
            expired = (datetime.now(UTC) - datetime.fromisoformat(started)).total_seconds() >= limit
            preview_state(build, customer, {"status": "PUBLICATION_TIMEOUT" if expired else "PUBLICATION_PENDING", "started_at": started})
            if expired:
                defer_preview_correction(payload, build, "publication", "Website-Veröffentlichung wurde nicht rechtzeitig bestätigt")
            raise JobDeferred("PUBLICATION_PENDING")
        record_preview_check(build, "publication", publication, "PASSED", publication)
        if "pipeline" not in review:
            run_browser_acceptance(payload, build, customer, publication, started)
        try:
            health = check_acceptance_health(build, customer, publication) if "pipeline" in review else perform_health(brief["slug"])
        except HealthAlreadyRunning:
            check_busy_health_browser(payload, build, customer, publication, started)
            expired = (datetime.now(UTC) - datetime.fromisoformat(started)).total_seconds() >= current_app.config.get("WEBSITE_PUBLISH_TIMEOUT", 1800)
            preview_state(build, customer, {"status": "HEALTH_TIMEOUT" if expired else "HEALTH_PENDING", "started_at": started})
            if expired:
                defer_preview_correction(payload, build, "reachability", "Website-Prüfung blieb zu lange durch eine andere Prüfung belegt")
            raise JobDeferred("HEALTH_BUSY", 10) from None
        except round_failures as error:
            progress = BuildProgress(payload)
            record_round_finding(progress, 4, "health", error)
            for name in ("reachability", "preview_protection"):
                record_preview_check(build, name, publication, "FAILED", str(error))
            health = None
        require_browser_prerequisites(payload, build)
        if "pipeline" in review:
            run_browser_acceptance(payload, build, customer, publication, started)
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
        try:
            current = published_website(brief["slug"])
        except round_failures as error:
            record_round_finding(BuildProgress(payload), 4, "publication", error)
            defer_preview_correction(payload, build, "publication", str(error))
        result = health_record(health, current)
        passed = result["status"] == "PASSED" and not result["stale"] and matches_publication(build, current)
        if not passed:
            defer_preview_correction(payload, build, "reachability", "Website-Erreichbarkeit oder Vorschau-Schutz ist nicht bestätigt")
        if not finish_acceptance(build, current):
            reason = acceptance_gate_error(build, current) or source_function_review_error(build, current) or "Automatische Abnahme unvollständig"
            defer_preview_correction(payload, build, "test_plan", reason)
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
