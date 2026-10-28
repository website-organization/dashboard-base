from app.database import database
from app.domain_artifact import prepare_domain_artifact
from app.domain_completion import completed_domain, finish_domain, record_domain_problem
from app.domain_probe import probe_domain
from app.domain_progress import (
    DomainPublishError,
    DomainSuperseded,
    check_domain_deadline,
    domain_event,
    domain_lock,
    publication_context,
    publication_guard,
    wait_for_domain,
)
from app.domain_receipts import deployment_receipt
from app.domain_refresh import refresh_publication_dns
from app.domain_repository import domain_repository
from app.domain_requests import domain_owner, domain_record
from app.hosting_capacity import HostingCapacityUnavailable
from app.job_deferred import JobDeferred


def publish_domain(payload):
    if (
        not isinstance(payload, dict)
        or set(payload) != {"domain_id", "generation"}
        or type(payload["domain_id"]) is not int
        or not 1 <= payload["domain_id"] <= 2147483647
        or type(payload["generation"]) is not int
        or not 1 <= payload["generation"] <= 9223372036854775807
    ):
        raise DomainPublishError("Domainveröffentlichung benötigt einen eindeutigen Auftrag")
    try:
        customer, domain, intent = publication_context(payload)
        if completed_domain(customer, domain, intent):
            database.session.rollback()
            return
        check_domain_deadline(domain)
        database.session.rollback()
        with domain_lock(payload["domain_id"]):
            refresh_publication_dns(payload)
            prepare_domain_artifact(payload)
            customer, domain, intent = publication_context(payload)
            if completed_domain(customer, domain, intent):
                database.session.rollback()
                return
            owner = domain_owner(customer.id)
            record = domain_record(payload["generation"], intent, domain.publish_request.get("artifact"), domain.publish_request.get("capacity"))
            database.session.rollback()
            with domain_repository() as repository:
                commit = repository.write(owner, record, lambda: publication_guard(payload))
            with publication_guard(payload) as (_, domain, _):
                if domain.publish_commit != commit:
                    domain_event("COMMITTED:" + commit)
                domain.publish_commit, domain.publish_state = commit, "WAITING_DEPLOYMENT"
            receipt = deployment_receipt(owner, record)
            if receipt is None:
                wait_for_domain(payload, "DOMAIN_DEPLOYMENT_PENDING")
            if not intent["enabled"]:
                finish_domain(payload, receipt)
                return
            with publication_guard(payload) as (_, domain, _):
                domain.publish_state = "VERIFYING"
                domain_event("VERIFYING")
            customer, domain, _ = publication_context(payload)
            result = probe_domain(customer, domain)
            database.session.rollback()
            if result["status"] != "PASSED":
                with publication_guard(payload) as (_, domain, _):
                    domain.publish_error = "HTTPS_OR_ROUTE_PENDING"
                wait_for_domain(payload, "DOMAIN_TLS_PENDING")
            finish_domain(payload, receipt, result)
    except DomainSuperseded:
        database.session.rollback()
    except JobDeferred:
        raise
    except HostingCapacityUnavailable:
        database.session.rollback()
        _, domain, _ = publication_context(payload, locked=True, ready=False)
        domain.publish_state, domain.publish_error = "WAITING_CAPACITY", "HOSTING_CAPACITY_UNAVAILABLE"
        database.session.commit()
        raise JobDeferred("HOSTING_CAPACITY_PENDING", 30) from None
    except Exception as error:
        record_domain_problem(payload, error)
        raise
