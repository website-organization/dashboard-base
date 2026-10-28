import hashlib
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, redirect, render_template, request, send_file, url_for
from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.customer_domain import check_domain, configure_domain, domain_details
from app.customer_offer import customer_details, load_customer
from app.customer_orders import billing_fields, confirm_order
from app.database import database
from app.models import CustomerOrder, Invoice, Target

customer_pages = Blueprint("customer_pages", __name__, url_prefix="/customer", static_folder="../static/customer", static_url_path="/assets")
status_labels = {
    "NOT_REQUESTED": "Noch keine Rechnung angefordert",
    "REQUESTED": "Rechnung angefordert",
    "OPEN": "Rechnung offen",
    "PARTIAL": "Teilzahlung eingegangen",
    "PAID": "Bezahlt",
    "OVERPAID": "Überzahlung eingegangen",
    "REVERSED": "Zahlung zurückgebucht",
}
domain_failure_labels = {
    "DNS_UNAVAILABLE": "Eine öffentliche DNS-Abfrage war nicht möglich. Bitte später erneut prüfen.",
    "IPV4_MISMATCH": "Der A-Eintrag zeigt noch nicht ausschließlich auf den angegebenen Server.",
    "IPV6_MISMATCH": "Ein AAAA-Eintrag zeigt auf ein anderes als das vorgesehene IPv6-Ziel.",
    "OWNERSHIP_MISSING": "Der bestätigende TXT-Eintrag fehlt oder enthält noch einen anderen Wert.",
}
domain_status_labels = {
    "NOT_REQUESTED": "Die Domain wurde noch nicht zugeordnet.",
    "WAITING_PAYMENT": "Die Freischaltung wartet auf die bestätigte Zahlung.",
    "WAITING_DNS": "Die erforderlichen DNS-Einträge sind noch nicht bestätigt.",
    "WAITING_PREVIEW": "Die Website-Vorschau muss noch freigegeben werden.",
    "WAITING_CAPACITY": "Die Veröffentlichung wartet auf geeignete Hosting-Kapazität. Eine bestehende Live-Website bleibt erreichbar.",
    "QUEUED": "Die Freischaltung wird vorbereitet.",
    "WAITING_DEPLOYMENT": "Die Domainzuordnung wird übernommen.",
    "VERIFYING": "HTTPS und die ausgelieferte Website werden geprüft.",
    "LIVE": "Ihre Domain ist mit geprüftem HTTPS freigeschaltet.",
    "FAILED": "Die Freischaltung konnte nicht abgeschlossen werden.",
}


def page(customer_id, error=None, status=200):
    view = customer_details(customer_id)
    checked = datetime.fromisoformat(view["payment_checked_at"]).astimezone(ZoneInfo("Europe/Berlin")) if view["payment_checked_at"] else None
    customer = load_customer(customer_id)
    ordered = database.session.scalar(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer.id)) is not None
    domain_view = domain_details(customer_id) if ordered else None
    domain_checked = (
        datetime.fromisoformat(domain_view["checked_at"]).astimezone(ZoneInfo("Europe/Berlin")) if domain_view and domain_view["checked_at"] else None
    )
    tls_checked = (
        datetime.fromisoformat(domain_view["tls_checked_at"]).astimezone(ZoneInfo("Europe/Berlin"))
        if domain_view and domain_view["tls_checked_at"]
        else None
    )
    customer = load_customer(customer_id)
    target = database.session.get(Target, customer.target_id)
    billing = view["billing"] or {field: request.form.get(field, "DE" if field == "country_code" else "") for field in billing_fields}
    if not billing["email"]:
        billing["email"] = target.email
    response = render_template(
        "customer.html",
        view=view,
        billing=billing,
        status_label=status_labels.get(view["status"], "Rechnungsstatus wird geprüft"),
        error=error,
        payment_checked_label=checked.strftime("%d.%m.%Y um %H:%M Uhr") if checked else None,
        domain_view=domain_view,
        domain_checked_label=domain_checked.strftime("%d.%m.%Y um %H:%M Uhr") if domain_checked else None,
        domain_failure_labels=domain_failure_labels,
        domain_status_labels=domain_status_labels,
        domain_tls_checked_label=tls_checked.strftime("%d.%m.%Y um %H:%M Uhr") if tls_checked else None,
    )
    return response, status


@customer_pages.get("/<customer_id>")
def show(customer_id):
    return page(customer_id)


@customer_pages.get("/<customer_id>/invoice.pdf")
def download_invoice(customer_id):
    customer = load_customer(customer_id)
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id))
    if not invoice or invoice.document is None:
        abort(404, "Rechnung noch nicht verfügbar")
    if invoice.document_sha256 != hashlib.sha256(invoice.document).hexdigest():
        abort(503, "Rechnung momentan nicht verfügbar")
    return send_file(BytesIO(invoice.document), mimetype="application/pdf", as_attachment=True, download_name=f"{invoice.reference}.pdf", etag=False)


@customer_pages.post("/<customer_id>/orders")
def order(customer_id):
    try:
        confirm_order(
            customer_id,
            {
                "confirmation_token": request.form.get("confirmation_token"),
                "confirmed": request.form.get("confirmed") == "yes",
                "billing": {field: request.form.get(field) for field in billing_fields},
            },
        )
    except HTTPException as error:
        database.session.rollback()
        return page(customer_id, error.description, error.code)
    return redirect(url_for("customer_pages.show", customer_id=customer_id), code=303)


def domain_action(customer_id, operation):
    try:
        try:
            version = int(request.form.get("version", ""))
        except ValueError:
            abort(400, "Domainstand ist ungültig; bitte neu laden")
        operation(
            customer_id,
            {
                "version": version,
                "confirmation_token": request.form.get("confirmation_token"),
                "hostname": request.form.get("hostname"),
                "confirmed": request.form.get("confirmed") == "yes",
            },
        )
    except HTTPException as error:
        database.session.rollback()
        return page(customer_id, error.description, error.code)
    return redirect(url_for("customer_pages.show", customer_id=customer_id), code=303)


@customer_pages.post("/<customer_id>/domain")
def configure_customer_domain(customer_id):
    return domain_action(customer_id, configure_domain)


@customer_pages.post("/<customer_id>/domain/check")
def check_customer_domain(customer_id):
    return domain_action(customer_id, check_domain)


@customer_pages.after_request
def protect_page(response):
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response
