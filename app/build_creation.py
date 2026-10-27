import secrets

from sqlalchemy import select

from app.database import database
from app.models import Customer, WebsiteBuild
from app.queue import enqueue


def request_build(target):
    customer = database.session.scalar(select(Customer).where(Customer.target_id == target.id))
    if customer is None:
        while True:
            customer_id = secrets.token_urlsafe(6)
            if database.session.get(Customer, customer_id) is None:
                break
        customer = Customer(id=customer_id, target_id=target.id, slug=f"site-{target.id}")
        database.session.add(customer)
        database.session.flush()
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
    if build is None:
        build = WebsiteBuild(customer_id=customer.id)
        database.session.add(build)
        database.session.flush()
    enqueue("BUILD", f"initial-build:{customer.id}", {"build_id": build.id})
