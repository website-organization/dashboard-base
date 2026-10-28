import hashlib
from contextlib import contextmanager
from datetime import UTC, datetime

from flask import current_app, g
from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.domain_requests import request_domain_publish
from app.domain_state import current_domain_dns, domain_requirements
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.models import Customer, Domain, JobLog, Target


class DomainPublishError(JobActionRequired):
    pass


class DomainSuperseded(RuntimeError):
    pass


def domain_event(event):
    envelope = g.get("job_envelope")
    if envelope:
        database.session.add(JobLog(job_id=envelope["id"], event="PUBLISH:" + event))


@contextmanager
def domain_lock(identifier):
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805125, :identifier)"), {"identifier": identifier})
        connection.commit()
        if not acquired:
            raise JobDeferred("DOMAIN_BUSY", 15)
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805125, :identifier)"), {"identifier": identifier})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


def publication_context(payload, locked=False, ready=True):
    database.session.expire_all()
    check_job_lease()
    domain = database.session.get(Domain, payload["domain_id"])
    if not domain:
        raise DomainSuperseded()
    if locked:
        target_id = database.session.scalar(select(Customer.target_id).where(Customer.id == domain.customer_id))
        database.session.execute(select(Target).where(Target.id == target_id).with_for_update())
    query = select(Customer).where(Customer.id == domain.customer_id)
    customer = database.session.scalar(query.with_for_update().execution_options(populate_existing=True) if locked else query)
    query = select(Domain).where(Domain.id == domain.id)
    domain = database.session.scalar(query.with_for_update().execution_options(populate_existing=True) if locked else query)
    if domain.publish_generation != payload["generation"]:
        raise DomainSuperseded()
    request = domain.publish_request
    if not isinstance(request, dict) or not isinstance(request.get("intent"), dict):
        raise DomainPublishError("Persistente Domainvorgabe fehlt")
    intent = request["intent"]
    state, publication = domain_requirements(customer, domain)
    expected = {
        "hostname": domain.hostname,
        "verification_digest": hashlib.sha256(domain.verification_token.encode()).hexdigest(),
        "enabled": state == "READY",
        "publication": publication,
    }
    if ready and intent != expected:
        request_domain_publish(customer, domain)
        check_job_lease(lock=True)
        database.session.commit()
        raise DomainSuperseded()
    return customer, domain, intent


@contextmanager
def publication_guard(payload):
    try:
        customer, domain, intent = publication_context(payload, locked=True)
        if intent["enabled"] and not current_domain_dns(domain):
            raise JobDeferred("DOMAIN_DNS_PENDING", 15)
        check_job_lease(lock=True)
        yield customer, domain, intent
        check_job_lease(lock=True)
        database.session.commit()
    except BaseException:
        database.session.rollback()
        raise


def check_domain_deadline(domain):
    try:
        started = datetime.fromisoformat(domain.publish_request["started_at"])
        expired = not started.tzinfo or (datetime.now(UTC) - started).total_seconds() >= current_app.config["WEBSITE_PUBLISH_TIMEOUT"]
    except (ValueError, KeyError, TypeError):
        raise DomainPublishError("Domainvorgabe hat keinen gültigen Bearbeitungsbeginn") from None
    if expired:
        raise DomainPublishError("Domainübernahme oder HTTPS-Prüfung hat das Zeitlimit überschritten")


def wait_for_domain(payload, reason):
    _, domain, _ = publication_context(payload)
    check_domain_deadline(domain)
    database.session.rollback()
    raise JobDeferred(reason, 30)
