from app.database import database
from app.models import Target


def customer_consent(customer):
    if customer is None:
        return False
    target = database.session.get(Target, customer.target_id)
    return bool(target and target.email_approved and target.consent_at and target.telephone_status == "EMAIL_APPROVED")


def customer_access_allowed(customer):
    if not customer_consent(customer):
        return False
    from app.preview_approval_state import previously_approved

    return previously_approved(customer)
