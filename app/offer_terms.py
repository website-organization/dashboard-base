import hashlib

from sqlalchemy import select

from app.database import database
from app.models import BillingSettings, OfferSettings
from app.offer_pricing import offer_pricing

text_fields = ("service_scope", "duration", "payment_terms", "cancellation")
price_fields = ("setup_amount", "annual_amount")


def offer_settings(locked=False):
    query = select(OfferSettings).where(OfferSettings.id == 1)
    return database.session.scalar(query.with_for_update() if locked else query)


def settings_values(settings):
    return {**{field: f"{getattr(settings, field):.2f}" for field in price_fields}, **{field: getattr(settings, field) for field in text_fields}}


def terms(locked=False):
    settings = offer_settings(locked)
    query = select(BillingSettings).where(BillingSettings.id == 1)
    billing = database.session.scalar(query.with_for_update() if locked else query)
    if settings is None or billing is None:
        return None
    prices = offer_pricing(settings, billing.profile)
    if prices is None:
        return None
    values = settings_values(settings)
    total = prices["invoice_amount"]
    price_kind = "Endpreise inklusive Umsatzsteuer" if prices["tax_included"] else "Nettopreise zuzüglich Umsatzsteuer"
    content = (
        "Dieses Angebot richtet sich ausschließlich an Unternehmer.\n\nPreise\n"
        f"Einrichtung einmalig: {values['setup_amount'].replace('.', ',')} EUR. "
        f"Hosting und Betrieb pro Jahr: {values['annual_amount'].replace('.', ',')} EUR. "
        f"Gesamtbetrag im ersten Jahr: {total.replace('.', ',')} EUR. "
        f"Die Einrichtung und der Jahrespreis sind {price_kind}. "
        f"Umsatzsteuer ({prices['tax_rate'].replace('.', ',')} %): {prices['tax_amount'].replace('.', ',')} EUR; "
        f"Nettogesamtbetrag: {prices['net_amount'].replace('.', ',')} EUR.\n\n"
    )
    for title, field in zip(("Leistungsumfang", "Laufzeit", "Zahlungsbedingungen", "Kündigung"), text_fields, strict=True):
        content += title + "\n" + values[field] + "\n\n"
    content += (
        "Der verbindliche Auftrag kommt durch die ausdrückliche Bestätigung auf Ihrer persönlichen Kundenseite zustande. "
        "Vorschau und Änderungswünsche allein lösen keine Bestellung aus. "
        "Die Produktivschaltung erfolgt nach bestätigter Zahlung und erfolgreicher DNS- und HTTPS-Prüfung. "
        "Die Kunden-ID ist vertraulich zu behandeln. Für gelieferte Inhalte müssen die erforderlichen Nutzungsrechte vorliegen. "
        "Gesetzliche Rechte bleiben unberührt. Kontakt: " + billing.profile.get("email", "") + "."
    )
    return {
        **values,
        **prices,
        "version": f"offer-{settings.version}-{billing.version}",
        "text": content,
        "digest": hashlib.sha256(content.encode()).hexdigest(),
    }
