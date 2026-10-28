from datetime import UTC, datetime, timedelta

from app.domain_publication import pinned_publication
from app.payment_coverage import domain_payment
from app.preview_approval_state import preview_ready
from app.website_publication import PublicationUnavailable, published_website


def current_domain_dns(domain):
    checked = domain.dns_checked_at
    return bool(
        domain.dns_ready
        and checked
        and datetime.now(UTC) - timedelta(hours=1) <= checked <= datetime.now(UTC) + timedelta(seconds=5)
        and isinstance(domain.dns_result, dict)
        and domain.dns_result.get("status") == "PASSED"
    )


def domain_candidate(customer, domain):
    try:
        publication = published_website(customer.slug)
        if publication and preview_ready(customer, publication):
            return publication
    except PublicationUnavailable:
        pass
    if domain.active_publication and domain.active_publication.get("slug") == customer.slug:
        try:
            return pinned_publication(domain.active_publication)
        except PublicationUnavailable:
            return None
    return None


def domain_requirements(customer, domain):
    if not domain_payment(customer):
        return "WAITING_PAYMENT", None
    if not domain.dns_ready or not domain.dns_checked_at or not isinstance(domain.dns_result, dict) or domain.dns_result.get("status") != "PASSED":
        return "WAITING_DNS", None
    publication = domain_candidate(customer, domain)
    return ("READY", publication) if publication else ("WAITING_PREVIEW", None)
