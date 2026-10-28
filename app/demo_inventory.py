from datetime import UTC, datetime

from app.demo_access import demo_window
from app.payment_coverage import domain_payment


def demo_inventory_fields(customer, publication):
    first, expires = demo_window(customer, publication) if customer else (None, None)
    retired = customer.demo_retired_at if customer else None
    if not customer:
        status = "UNASSIGNED"
    elif retired and not publication:
        status = "RETIRED"
    elif not first:
        status = "NOT_PUBLISHED"
    elif expires <= datetime.now(UTC):
        status = "PAID_PENDING_LIVE" if domain_payment(customer) else "EXPIRED"
    else:
        status = "ACTIVE"
    return {
        "demo_first_published_at": first.isoformat() if first else None,
        "demo_expires_at": expires.isoformat() if expires else None,
        "demo_retired_at": retired.isoformat() if retired else None,
        "demo_lifecycle_status": status,
    }
