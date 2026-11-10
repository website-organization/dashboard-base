from sqlalchemy import select

from app.database import database
from app.models import Customer, Job


def mail_record(delivery):
    payload = None
    if delivery.template == "PREVIEW":
        payload = {"template": "PREVIEW", "customer_id": delivery.customer_id}
    elif delivery.template == "INVOICE" and delivery.context.get("invoice_id") is not None:
        payload = {"template": "INVOICE", "invoice_id": delivery.context["invoice_id"]}
    job = database.session.scalar(select(Job).where(Job.kind == "MAIL", Job.payload == payload).order_by(Job.id).limit(1)) if payload else None
    customer = database.session.get(Customer, delivery.customer_id)
    return {
        "id": delivery.id,
        "customer_id": customer.access_code,
        "template": delivery.template if delivery.template in {"PREVIEW", "INVOICE"} else "OTHER",
        "recipient": delivery.recipient,
        "status": delivery.status,
        "message_id": delivery.message_id,
        "created_at": delivery.created_at.isoformat(),
        "sent_at": delivery.sent_at.isoformat() if delivery.sent_at else None,
        "last_error": delivery.last_error,
        "job_id": job.id if job else None,
        "job_status": job.status if job else None,
    }
