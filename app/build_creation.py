import secrets

from sqlalchemy import select

from app.database import database
from app.lead_jobs import initial_build, resume_lead_build
from app.mock_identity import mock_customer_slug
from app.models import Customer, WebsiteBuild
from app.queue import enqueue


def request_build(target):
    customer = database.session.scalar(select(Customer).where(Customer.target_id == target.id))
    if customer is None:
        while True:
            customer_id = secrets.token_urlsafe(6)
            if database.session.get(Customer, customer_id) is None:
                break
        customer = Customer(id=customer_id, target_id=target.id, slug=mock_customer_slug(target))
        database.session.add(customer)
        database.session.flush()
    build = initial_build(customer)
    if build is None:
        build = WebsiteBuild(customer_id=customer.id)
        database.session.add(build)
        database.session.flush()
    build = resume_lead_build(customer, build)
    enqueue("BUILD", f"initial-build:{customer.id}", {"build_id": build.id})
