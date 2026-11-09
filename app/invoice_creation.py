import hashlib
import secrets
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from app.billing_profile import billing_profile
from app.database import database
from app.invoice_pdf import render_invoice
from app.mock_run_mail import capture_mock_invoice
from app.models import AuditLog, CustomerOrder, Invoice
from app.queue import enqueue


def create_invoice(payload):
    if not isinstance(payload, dict) or set(payload) != {"order_id"} or type(payload["order_id"]) is not int:
        raise ValueError("Eindeutiger bestätigter Auftrag erforderlich")
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.id == payload["order_id"]).with_for_update())
    if order is None:
        raise ValueError("Bestätigter Auftrag fehlt")
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == order.customer_id))
    if invoice is None:
        invoice = Invoice(customer_id=order.customer_id, reference="pending-" + secrets.token_hex(12), amount=order.invoice_amount)
        database.session.add(invoice)
        database.session.flush()
        invoice.reference = f"SW-{invoice.created_at.year}-{invoice.id:07d}"
    if invoice.amount != order.invoice_amount:
        raise ValueError("Rechnungsbetrag und bestätigter Auftrag stimmen nicht überein")
    if invoice.document is None:
        gross = order.invoice_amount
        if order.setup_amount < 0 or order.annual_amount < 0 or order.invoice_amount <= 0 or order.setup_amount + order.annual_amount != gross:
            raise ValueError("Auftragsbetrag entspricht nicht dem vereinbarten Angebot")
        seller = billing_profile(order.offer_settings)
        if order.offer_settings and "payment_terms" in order.offer_settings:
            seller["payment_terms"] = order.offer_settings["payment_terms"]
        net = (gross / (1 + Decimal(seller["tax_rate"]) / 100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if order.offer_settings and "net_amount" in order.offer_settings:
            net = Decimal(order.offer_settings["net_amount"])
        issued = invoice.created_at.date()
        invoice.snapshot = {
            "reference": invoice.reference,
            "issued_on": issued.isoformat(),
            "due_on": None
            if order.offer_settings and "payment_terms" in order.offer_settings
            else (issued + timedelta(days=seller["due_days"])).isoformat(),
            "seller": seller,
            "buyer": order.billing,
            "setup_amount": str(order.setup_amount),
            "annual_amount": str(order.annual_amount),
            "gross_amount": str(gross),
            "net_amount": str(net),
            "tax_amount": str(gross - net),
            "tax_rate": seller["tax_rate"],
            "terms_version": order.terms_version,
            "terms_text": order.terms_text,
            "offer_settings": order.offer_settings,
        }
        invoice.document = render_invoice(invoice.snapshot)
        invoice.document_sha256 = hashlib.sha256(invoice.document).hexdigest()
        database.session.add(AuditLog(action="INVOICE_CREATED", entity=f"invoice:{invoice.id}"))
    elif invoice.document_sha256 != hashlib.sha256(invoice.document).hexdigest():
        raise ValueError("Gespeicherte Rechnung ist inkonsistent")
    mocked = capture_mock_invoice(invoice)
    enqueue("MAIL", f"invoice-mail:{invoice.id}", {"template": "INVOICE", "invoice_id": invoice.id})
    if not mocked:
        enqueue("PAYMENT_MATCH", f"invoice-payments:{invoice.id}", {"invoice_id": invoice.id})
    database.session.commit()
