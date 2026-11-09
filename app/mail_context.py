import hashlib

from sqlalchemy import select

from app.database import database
from app.mail_errors import MailContextUnavailable
from app.mail_message import email_address
from app.models import Customer, CustomerOrder, Invoice, Target
from app.offer_terms import terms
from app.preview_approval_state import preview_ready


def mail_identity(payload):
    if not isinstance(payload, dict):
        raise MailContextUnavailable("Eindeutiger Mailauftrag erforderlich")
    if set(payload) == {"template", "customer_id"} and payload["template"] == "PREVIEW" and isinstance(payload["customer_id"], str):
        customer = database.session.get(Customer, payload["customer_id"])
        if customer:
            return "preview:" + customer.id, customer
    if set(payload) == {"template", "invoice_id"} and payload["template"] == "INVOICE" and type(payload["invoice_id"]) is int:
        invoice = database.session.get(Invoice, payload["invoice_id"])
        if invoice:
            return "invoice:" + str(invoice.id), database.session.get(Customer, invoice.customer_id)
    raise MailContextUnavailable("Mailauftrag besitzt keine gültige Kunden- oder Rechnungszuordnung")


def preview_mail(customer):
    target = database.session.get(Target, customer.target_id)
    configured = terms()
    if not preview_ready(customer) or not target.email_approved or not target.consent_at or target.telephone_status != "EMAIL_APPROVED":
        raise MailContextUnavailable("Aktuelle Preview-Freigabe oder E-Mail-Einwilligung fehlt")
    if not configured:
        raise MailContextUnavailable("Vertragsbedingungen fehlen")
    recipient = email_address(target.email)
    context = {
        "recipient": recipient,
        "consent_at": target.consent_at.isoformat(),
        "terms_version": configured["version"],
        "terms_digest": configured["digest"],
        "access_identity": hashlib.sha256(customer.access_code.encode()).hexdigest(),
        "channel": "CUSTOMER_PORTAL_V1",
    }
    text = (
        "Guten Tag,\n\nIhre neue Website-Vorschau ist bereit. Öffnen Sie Ihr Kundenportal:\n"
        "https://kunden.bievjucs-websites.de/portal\n\nIhre Kundenkennung: " + customer.access_code + "\n"
        "Melden Sie sich mit dieser Kennung an; ein Benutzername ist nicht erforderlich. Bewahren Sie die Kennung vertraulich auf.\n\n"
        "Im Portal öffnen Sie Ihre geschützte Vorschau und beschreiben Änderungswünsche direkt im Eingabefeld. "
        "Sie können Bilder und PDFs mit den erforderlichen Nutzungsrechten hochladen und den Bearbeitungsstand verfolgen. "
        "Notwendige Rückfragen beantworten Sie ebenfalls dort. Änderungsaufträge per E-Mail werden nicht verarbeitet.\n\n"
        "Wenn die Vorschau passt, nehmen Sie genau diesen Stand im Portal an. Anschließend können Sie nach ausdrücklicher Bestätigung "
        "verbindlich beauftragen und eine Rechnung anfordern. Weitere Änderungen nach der Bestellung setzen ein bezahltes aktives Abo voraus.\n\n"
        "Angebot und Vertragsbedingungen (" + configured["version"] + "):\n" + configured["text"] + "\n\nIhr Team von bievjucs Websites"
    )
    return recipient, "Ihre Website-Vorschau ist bereit", text, None, context


def invoice_mail(customer, invoice_id):
    invoice = database.session.get(Invoice, invoice_id)
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == customer.id))
    if not order or not invoice.snapshot or not invoice.document or hashlib.sha256(invoice.document).hexdigest() != invoice.document_sha256:
        raise MailContextUnavailable("Bestätigter Auftrag oder unveränderte Rechnung fehlt")
    recipient = email_address(invoice.snapshot["buyer"]["email"])
    if recipient != email_address(order.billing["email"]):
        raise MailContextUnavailable("Rechnung und bestätigter Empfänger stimmen nicht überein")
    context = {
        "recipient": recipient,
        "invoice_id": invoice.id,
        "document_sha256": invoice.document_sha256,
        "reference": invoice.reference,
        "access_identity": hashlib.sha256(customer.access_code.encode()).hexdigest(),
        "channel": "CUSTOMER_PORTAL_V1",
    }
    text = (
        "Guten Tag,\n\nanbei erhalten Sie Ihre Rechnung " + invoice.reference + " über " + str(invoice.amount) + " EUR.\n\n"
        "Ihr Kundenportal mit Rechnungsdownload und Zahlungsstatus:\nhttps://kunden.bievjucs-websites.de/portal\n\n"
        "Ihre Kundenkennung: " + customer.access_code + "\nBewahren Sie diese Kennung vertraulich auf.\n\n"
        "Zahlungsreferenz: " + invoice.reference + "\nBitte verwenden Sie die Zahlungsangaben und Fristen auf der beigefügten Rechnung.\n\n"
        "Die Produktivschaltung erfolgt nach bestätigter Zahlung und erfolgreicher DNS- und HTTPS-Prüfung.\n\n"
        "Änderungswünsche, Bilder und PDFs übermitteln Sie direkt im Portal. Dafür benötigen Sie nach der Bestellung ein bezahltes aktives Abo. "
        "Änderungsaufträge per E-Mail werden nicht verarbeitet.\n\nIhr Team von bievjucs Websites"
    )
    return recipient, "Ihre Rechnung " + invoice.reference, text, (invoice.reference + ".pdf", invoice.document), context


def mail_context(payload, customer):
    return preview_mail(customer) if payload["template"] == "PREVIEW" else invoice_mail(customer, payload["invoice_id"])
