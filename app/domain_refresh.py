from datetime import UTC, datetime

from flask import current_app

from app.build_progress import check_job_lease
from app.database import database
from app.domain_dns import inspect_domain_dns
from app.domain_progress import DomainSuperseded, publication_context
from app.domain_requests import request_domain_publish
from app.domain_state import current_domain_dns
from app.hosting_allocation import customer_hosting_addresses
from app.models import Customer


def refresh_publication_dns(payload):
    _, domain, intent = publication_context(payload, locked=True, ready=False)
    if not intent["enabled"] or current_domain_dns(domain):
        database.session.rollback()
        return
    hostname, token = domain.hostname, domain.verification_token
    version = domain.version
    ipv4, ipv6 = customer_hosting_addresses(database.session.get(Customer, domain.customer_id))
    database.session.rollback()
    result = inspect_domain_dns(
        hostname,
        token,
        ipv4,
        ipv6,
        current_app.config["WEBSITE_DNS_RESOLVERS"],
        current_app.config.get("WEBSITE_DNS_PORT", 53),
    )
    customer, domain, _ = publication_context(payload, locked=True, ready=False)
    if (domain.hostname, domain.verification_token, domain.version) != (hostname, token, version):
        database.session.rollback()
        raise DomainSuperseded()
    domain.dns_result, domain.dns_checked_at = result, datetime.now(UTC)
    domain.dns_ready = result["status"] == "PASSED"
    domain.version += 1
    request_domain_publish(customer, domain)
    check_job_lease(lock=True)
    database.session.commit()
