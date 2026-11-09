import re
import secrets
from decimal import Decimal

from flask import abort, current_app, session
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import select

from app.customer_identity import valid_customer_code
from app.database import database
from app.models import Customer, CustomerOrder, Domain, Invoice
from app.offer_terms import terms
from app.portal_acceptance_state import latest_acceptance, ordering_ready
from app.portal_candidate import preview_candidate
from app.preview_approval_state import preview_ready, previously_approved


def load_customer(customer_id, locked=False):
    if not valid_customer_code(customer_id):
        abort(404, "Kundenseite nicht verfügbar")
    query = select(Customer).where(Customer.access_code == customer_id)
    customer = database.session.scalar(query.with_for_update() if locked else query)
    if not customer or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", customer.slug):
        abort(404, "Kundenseite nicht verfügbar")
    if (
        not preview_ready(customer)
        and not previously_approved(customer)
        and latest_acceptance(customer) is None
        and not database.session.scalar(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer.id))
        and not database.session.scalar(select(Invoice.id).where(Invoice.customer_id == customer.id))
    ):
        abort(404, "Kundenseite nicht verfügbar")
    return customer


def serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="customer-order-v1")


def confirmation(customer_id, configured):
    nonce = session.setdefault("customer_order_nonce", secrets.token_urlsafe(32))
    return serializer().dumps({"customer_id": customer_id, "nonce": nonce, "version": configured["version"], "digest": configured["digest"]})


def verify_confirmation(customer_id, token):
    if not isinstance(token, str) or not token or len(token) > 2000:
        abort(403, "Bestellbestätigung fehlt")
    try:
        confirmed = serializer().loads(token, max_age=1800)
    except BadSignature:
        abort(403, "Bestellbestätigung abgelaufen oder ungültig; bitte die Seite neu öffnen")
    if not isinstance(confirmed, dict) or confirmed.get("customer_id") != customer_id:
        abort(403, "Bestellbestätigung gehört nicht zu dieser Kundenseite")
    if not session.get("customer_order_nonce") or confirmed.get("nonce") != session["customer_order_nonce"]:
        abort(403, "Bestellbestätigung gehört nicht zu dieser Sitzung")
    return confirmed


def customer_details(customer_id):
    customer = load_customer(customer_id)
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == customer.id))
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id))
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
    configured = terms()
    setup = order.setup_amount if order else Decimal(configured["setup_amount"]) if configured else Decimal("50.00")
    annual = order.annual_amount if order else Decimal(configured["annual_amount"]) if configured else Decimal("100.00")
    total = order.invoice_amount if order else setup + annual
    quote = (order.offer_settings or {}) if order else configured or {}
    preview_available = preview_candidate(customer) is not None
    can_order = ordering_ready(customer)
    return {
        "customer_id": customer.access_code,
        "preview_url": "https://kunden.bievjucs-websites.de/portal/preview",
        "preview_available": preview_available,
        "setup_amount": f"{setup:.2f}",
        "annual_amount": f"{annual:.2f}",
        "invoice_amount": f"{total:.2f}",
        "tax_rate": quote.get("tax_rate"),
        "tax_amount": quote.get("tax_amount"),
        "net_amount": quote.get("net_amount"),
        "received_amount": f"{invoice.received_amount:.2f}" if invoice else "0.00",
        "outstanding_amount": f"{max(invoice.amount - max(invoice.received_amount, Decimal('0')), Decimal('0')):.2f}" if invoice else f"{total:.2f}",
        "overpaid_amount": f"{max(invoice.received_amount - invoice.amount, Decimal('0')):.2f}" if invoice else "0.00",
        "payment_checked_at": invoice.payment_checked_at.isoformat() if invoice and invoice.payment_checked_at else None,
        "status": invoice.status if invoice else "REQUESTED" if order else "NOT_REQUESTED",
        "reference": invoice.reference if invoice else None,
        "invoice_download_url": f"/customer/{customer.access_code}/invoice.pdf" if invoice and invoice.document is not None else None,
        "terms_version": order.terms_version if order else configured["version"] if configured else None,
        "terms_text": order.terms_text if order else configured["text"] if configured else "",
        "confirmation_token": confirmation(customer.access_code, configured) if configured and not order and can_order else None,
        "ordering_available": bool(configured and not order and can_order),
        "billing": order.billing if order else None,
        "domain": domain.hostname if domain else None,
        "dns_ready": bool(domain and domain.dns_ready),
        "tls_ready": bool(domain and domain.tls_ready),
        "live": customer.live,
    }
