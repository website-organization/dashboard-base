from app.database import database
from app.models import CustomerSubscription, Target
from app.portal_access import portal_csrf, updates_available
from app.portal_records import customer_requests
from app.preview_approval_state import preview_ready
from app.website_publication import PublicationUnavailable, published_website


def customer_state(customer):
    target = database.session.get(Target, customer.target_id)
    subscription = database.session.get(CustomerSubscription, customer.id)
    records = customer_requests(customer)
    try:
        publication = published_website(customer.slug)
        ready = preview_ready(customer, publication) if publication else False
    except PublicationUnavailable:
        ready = False
    return {
        "customer_label": target.contact_person or customer.slug,
        "slug": customer.slug,
        "csrf_token": portal_csrf(),
        "updates_available": updates_available(customer),
        "subscription_until": subscription.paid_until.isoformat() if subscription else None,
        "preview_available": ready,
        "preview_url": "https://" + customer.slug + ".bievjucs-websites.de" if ready else None,
        "active_request": any(record["status"] in {"PENDING", "BUILDING"} or record["status"] == "PUSHED" and not ready for record in records),
        "requests": records,
    }
