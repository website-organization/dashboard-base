import hashlib

from flask import Response
from sqlalchemy import select

from app.database import database
from app.domain_probe import valid_domain_probe
from app.domain_publication import pinned_publication
from app.models import Customer, Domain
from app.payment_coverage import domain_payment
from app.website_publication import PublicationUnavailable
from app.website_release_access import release_access


def authorize_domain(hostname, slug, authorization):
    domain = database.session.scalar(select(Domain).where(Domain.hostname == hostname))
    customer = database.session.get(Customer, domain.customer_id) if domain else None
    if not customer or slug and slug != customer.slug:
        return Response(status=403)
    try:
        probe = valid_domain_probe(customer, domain, authorization)
        if probe:
            return release_access(probe, production=True)
        intent = (domain.publish_request or {}).get("intent", {})
        if not (
            customer.live
            and domain.tls_ready
            and domain.dns_ready
            and intent.get("enabled")
            and intent.get("hostname") == domain.hostname
            and intent.get("verification_digest") == hashlib.sha256(domain.verification_token.encode()).hexdigest()
            and domain_payment(customer)
        ):
            return Response(status=403)
        publication = pinned_publication(domain.active_publication)
        if publication["slug"] != customer.slug:
            return Response(status=403)
        return release_access(publication, production=True)
    except PublicationUnavailable:
        return Response(status=403)
