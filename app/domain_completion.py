import hashlib
from datetime import UTC, datetime

from flask import g
from sqlalchemy.dialects.postgresql import insert

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.domain_progress import DomainSuperseded, domain_event, publication_context, publication_guard
from app.domain_publication import pinned_publication
from app.domain_requests import domain_owner, domain_record, domain_record_text
from app.job_action_required import JobActionRequired
from app.models import AuditLog, Job, WebsiteHealth


def completed_domain(customer, domain, intent):
    receipt = domain.publish_receipt
    artifact = domain.publish_request.get("artifact")
    if intent["enabled"] and not artifact:
        return False
    record = domain_record(domain.publish_generation, intent, artifact, domain.publish_request.get("capacity"))
    if (
        not isinstance(receipt, dict)
        or any(
            receipt.get(key) != value
            for key, value in {
                "owner": domain_owner(customer.id),
                "generation": domain.publish_generation,
                "hostname": domain.hostname,
                "status": "APPLIED",
                "record_sha256": hashlib.sha256(domain_record_text(record).encode()).hexdigest(),
            }.items()
        )
        or receipt.get("enabled") is not intent["enabled"]
    ):
        return False
    if intent["enabled"]:
        return bool(customer.live and domain.tls_ready and domain.publish_state == "LIVE" and domain.active_publication == intent["publication"])
    return bool(not customer.live and not domain.tls_ready and domain.publish_state == domain.publish_request["waiting_for"])


def finish_domain(payload, receipt, result=None):
    with publication_guard(payload) as (customer, domain, intent):
        domain.publish_receipt, domain.publish_error = receipt, None
        if not intent["enabled"]:
            domain.tls_ready, customer.live = False, False
            domain.publish_state = domain.publish_request["waiting_for"]
            domain_event("DISABLED")
            return
        publication = pinned_publication(intent["publication"])
        if result is None or result["status"] != "PASSED":
            raise ValueError("Erfolgreiche HTTPS- und Routing-Prüfung erforderlich")
        changed = domain.active_publication != publication or not customer.live or not domain.tls_ready
        domain.active_publication = publication
        domain.tls_checked_at = datetime.now(UTC)
        domain.publish_state, domain.tls_ready, customer.live = "LIVE", True, True
        values = {
            "slug": customer.slug,
            "mode": "production",
            "commit_sha": publication["commit"],
            "release_sequence": publication["sequence"],
            "url": "https://" + domain.hostname,
            "status": "PASSED",
            "checked_at": domain.tls_checked_at,
            "result": result,
        }
        statement = insert(WebsiteHealth).values(**values)
        database.session.execute(statement.on_conflict_do_update(index_elements=["slug", "mode"], set_=values))
        if changed:
            domain.live_published_at = domain.tls_checked_at
            domain_event("LIVE")
            database.session.add(AuditLog(action="CUSTOMER_DOMAIN_LIVE", entity=f"domain:{domain.id}:{domain.publish_generation}"))


def record_domain_problem(payload, error):
    database.session.rollback()
    try:
        _, domain, _ = publication_context(payload, locked=True, ready=False)
        envelope = g.get("job_envelope")
        job = database.session.get(Job, envelope["id"]) if envelope else None
        failed = isinstance(error, JobActionRequired) or job is not None and job.attempts >= 5
        domain.publish_state = "FAILED" if failed else "WAITING_DEPLOYMENT"
        domain.publish_error = type(error).__name__
        check_job_lease(lock=True)
        database.session.commit()
    except (DomainSuperseded, JobLeaseLost):
        database.session.rollback()
