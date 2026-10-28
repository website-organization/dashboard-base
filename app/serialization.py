from app.models import Customer, Invoice, LeadAssignment
from app.preview_approval_state import preview_ready


def target_record(target, assignment=None, customer=None, invoice=None, include_customer_code=True):
    return {
        "id": target.id,
        "url": target.url,
        "contact_person": target.contact_person,
        "email": target.email,
        "phone_number": target.phone_number,
        "telephone_status": target.telephone_status,
        "email_approved": target.email_approved,
        "freelancer_id": assignment.freelancer_id if assignment else None,
        "customer_id": customer.access_code if customer and include_customer_code else None,
        "preview_status": "REVIEW_PENDING"
        if customer and customer.preview_status == "READY" and not preview_ready(customer)
        else customer.preview_status
        if customer
        else None,
        "invoice_status": invoice.status if invoice else None,
        "paid": bool(invoice and invoice.status == "PAID"),
        "live": bool(customer and customer.live),
        "media_consent": target.media_consent,
        "consent_at": target.consent_at.isoformat() if target.consent_at else None,
    }


def target_joins(query):
    return query.outerjoin(LeadAssignment).outerjoin(Customer).outerjoin(Invoice, Invoice.customer_id == Customer.id)
