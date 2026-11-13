from sqlalchemy import select

from app.database import database
from app.demo_preparation import active_demo_jobs
from app.models import CustomerOrder, CustomerSubscription, Target
from app.portal_acceptance_state import latest_acceptance, preview_closed, valid_acceptance
from app.portal_access import portal_csrf, updates_available
from app.portal_candidate import candidate_token, preview_candidate
from app.portal_progress import preview_message
from app.portal_records import customer_requests
from app.preview_undo_state import undo_token
from app.website_publication import PublicationUnavailable, published_website


def customer_state(customer):
    target = database.session.get(Target, customer.target_id)
    subscription = database.session.get(CustomerSubscription, customer.id)
    ordered = database.session.scalar(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer.id))
    records = customer_requests(customer)
    candidate = preview_candidate(customer)
    ready = candidate is not None
    accepted = latest_acceptance(customer)
    accepted_version = None
    if valid_acceptance(accepted):
        accepted_version = f"{accepted.build_id}:{accepted.publication['commit']}:{accepted.publication['sequence']}"
    try:
        publication = published_website(customer.slug)
        closed = bool(valid_acceptance(accepted) and (not publication or preview_closed(customer, publication)))
    except PublicationUnavailable:
        closed = valid_acceptance(accepted)
    active = bool(active_demo_jobs(customer))
    return {
        "preview_message": preview_message(customer, ready, closed, active),
        "ordering_url": None if ordered is not None else f"/customer/{customer.access_code}#order-title",
        "customer_label": target.contact_person or customer.slug,
        "slug": customer.slug,
        "csrf_token": portal_csrf(),
        "updates_available": updates_available(customer),
        "subscription_until": subscription.paid_until.isoformat() if subscription else None,
        "preview_available": ready,
        "preview_url": "/portal/preview" if ready else None,
        "preview_version": f"{candidate['build_id']}:{candidate['publication']['commit']}:{candidate['publication']['sequence']}" if ready else None,
        "acceptance_token": candidate_token(candidate),
        "undo_token": undo_token(candidate),
        "preview_accepted": bool(closed),
        "accepted_at": accepted.accepted_at.isoformat() if valid_acceptance(accepted) else None,
        "accepted_version": accepted_version,
        "active_request": bool(active),
        "requests": records,
    }
