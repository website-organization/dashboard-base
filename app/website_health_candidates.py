from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.demo_access import demo_accessible
from app.domain_publication import live_publication
from app.models import Customer, CustomerSubscription, Domain, Invoice, Target
from app.website_health import production_url
from app.website_publication import PublicationUnavailable, published_website


def website_health_candidates():
    query = (
        select(Customer)
        .join(Target)
        .where(Target.email_approved.is_(True), Target.consent_at.is_not(None), Target.telephone_status == "EMAIL_APPROVED")
    )
    candidates = []
    for customer in database.session.scalars(query.order_by(Customer.id)):
        try:
            preview = published_website(customer.slug)
            if not customer.demo_retired_at and demo_accessible(customer, preview):
                candidates.append((customer.slug, "preview", preview))
        except PublicationUnavailable:
            pass
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
        invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id))
        subscription = database.session.get(CustomerSubscription, customer.id)
        if not subscription or subscription.paid_until <= datetime.now(UTC) or not production_url(customer, domain, invoice):
            continue
        try:
            production = live_publication(customer.slug)
            if production:
                candidates.append((customer.slug, "production", production))
        except PublicationUnavailable:
            pass
    return candidates
