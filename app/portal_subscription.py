import calendar
from datetime import UTC, datetime

from app.database import database
from app.models import CustomerSubscription


def ensure_subscription(invoice):
    subscription = database.session.get(CustomerSubscription, invoice.customer_id)
    if invoice.status == "PAID" and subscription is None:
        started = datetime.now(UTC)
        year = started.year + 1
        day = min(started.day, calendar.monthrange(year, started.month)[1])
        subscription = CustomerSubscription(
            customer_id=invoice.customer_id, invoice_id=invoice.id, started_at=started, paid_until=started.replace(year=year, day=day)
        )
        database.session.add(subscription)
    return subscription
