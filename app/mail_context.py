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
    if not target.media_consent or not configured:
        raise MailContextUnavailable("Medieneinwilligung oder Vertragsbedingungen fehlen")
    recipient = email_address(target.email)
    context = {
        "recipient": recipient,
        "consent_at": target.consent_at.isoformat(),
        "media_consent": target.media_consent,
        "terms_version": configured["version"],
        "terms_digest": configured["digest"],
        "access_identity": hashlib.sha256(customer.access_code.encode()).hexdigest(),
    }
    text = (
        "Guten Tag,\n\nIhre neue Website-Vorschau ist bereit:\nhttps://" + customer.slug + ".bievjucs-websites.de\n\n"
        "Ihre Kunden-ID und zugleich das einzige Passwort für die Vorschau: " + customer.access_code + "\n"
        "Geben Sie diese ID im Passwortfeld der Vorschau ein. Ein Benutzername ist nicht erforderlich.\n\n"
        "Ihre persönliche Kundenseite:\nhttps://kunden.bievjucs-websites.de/customer/" + customer.access_code + "\n\n"
        "Auf der Kundenseite können Sie nach ausdrücklicher Bestätigung verbindlich beauftragen und eine Rechnung anfordern.\n\n"
        "Änderungswünsche senden Sie als Antwort auf diese E-Mail. Geben Sie Ihre Kunden-ID an und beschreiben Sie die gewünschten Änderungen.\n"
        "Bilder können Sie anhängen, wenn Sie die erforderlichen Nutzungsrechte besitzen. Bewahren Sie Ihre Kunden-ID vertraulich auf.\n\n"
        "Angebot und Vertragsbedingungen (" + configured["version"] + "):\n" + configured["text"] + "\n\nIhr Team von Secret Webdesign"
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
    }
    text = (
        "Guten Tag,\n\nanbei erhalten Sie Ihre Rechnung " + invoice.reference + " über " + str(invoice.amount) + " EUR.\n\n"
        "Ihre persönliche Kundenseite und der Rechnungsdownload:\nhttps://kunden.bievjucs-websites.de/customer/" + customer.access_code + "\n\n"
        "Zahlungsreferenz: " + invoice.reference + "\nBitte verwenden Sie die Zahlungsangaben und Fristen auf der beigefügten Rechnung.\n\n"
        "Die Produktivschaltung erfolgt nach bestätigter Zahlung und erfolgreicher DNS- und HTTPS-Prüfung.\n\nIhr Team von Secret Webdesign"
        "\n\nÄnderungswünsche senden Sie als Antwort auf diese E-Mail unter Angabe Ihrer Kunden-ID. "
        "Beschreiben Sie die gewünschte Änderung und hängen Sie bei Bedarf Bilder mit den erforderlichen Nutzungsrechten an."
    )
    return recipient, "Ihre Rechnung " + invoice.reference, text, (invoice.reference + ".pdf", invoice.document), context


def mail_context(payload, customer):
    return preview_mail(customer) if payload["template"] == "PREVIEW" else invoice_mail(customer, payload["invoice_id"])
