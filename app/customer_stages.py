from sqlalchemy import and_, case, select

from app.models import Customer, CustomerOrder, Domain, Invoice, MailDelivery

customer_categories = ("DEMO_REVIEW", "MAIL_SENT", "INVOICE_REQUESTED", "PAID_DNS_PENDING", "LIVE_PREPARING", "LIVE")


def customer_stage(paid):
    sent = (
        select(MailDelivery.id)
        .where(MailDelivery.customer_id == Customer.id, MailDelivery.template == "PREVIEW", MailDelivery.status == "SENT")
        .exists()
    )
    return case(
        (and_(paid, Customer.live.is_(True), Domain.dns_ready.is_(True), Domain.tls_ready.is_(True), Domain.publish_state == "LIVE"), "LIVE"),
        (and_(paid, Domain.dns_ready.is_(True)), "LIVE_PREPARING"),
        (paid, "PAID_DNS_PENDING"),
        (CustomerOrder.id.is_not(None) | Invoice.id.is_not(None), "INVOICE_REQUESTED"),
        (sent, "MAIL_SENT"),
        else_="DEMO_REVIEW",
    ).label("category")
