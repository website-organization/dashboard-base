from datetime import timedelta

from sqlalchemy import select

from app.database import database
from app.demo_publication import first_demo_publication
from app.models import Customer, MockRun, MockRunSite
from app.website_publication import publication_slugs, published_website


def schedule_demo_windows():
    slugs = publication_slugs()
    if not slugs:
        return 0
    query = (
        select(Customer)
        .where(
            Customer.demo_first_published_at.is_(None),
            Customer.slug.in_(slugs),
            ~select(MockRunSite.id).join(MockRun).where(MockRunSite.customer_id == Customer.id, MockRun.status == "RESETTING").exists(),
        )
        .order_by(Customer.id)
        .limit(100)
        .with_for_update(skip_locked=True)
    )
    recorded = 0
    for customer in database.session.scalars(query):
        first = first_demo_publication(customer.slug, published_website(customer.slug))
        if first:
            customer.demo_first_published_at = first
            customer.demo_expires_at = first + timedelta(days=14)
            recorded += 1
    database.session.commit()
    return recorded
