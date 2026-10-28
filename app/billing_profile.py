from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from werkzeug.exceptions import HTTPException

from app.customer_orders import billing_details, billing_fields
from app.database import database
from app.models import BillingSettings


class BillingConfigurationError(RuntimeError):
    pass


def billing_profile(confirmed_terms=None):
    settings = database.session.scalar(select(BillingSettings).where(BillingSettings.id == 1).with_for_update())
    if settings is None:
        raise BillingConfigurationError("Rechnungssteller nicht eingerichtet")
    profile = {
        **settings.profile,
        "street": settings.profile["street_name"] + " " + settings.profile["house_number"],
        "due_days": 14,
        "payment_terms": "Bitte geben Sie die Rechnungsnummer als Verwendungszweck an.",
    }
    if confirmed_terms and "tax_rate" in confirmed_terms:
        profile.update(tax_rate=confirmed_terms["tax_rate"], tax_exemption=confirmed_terms["tax_exemption"])
    try:
        cleaned = billing_details({field: profile.get(field) for field in billing_fields})
    except HTTPException as error:
        raise BillingConfigurationError("Rechnungssteller ist unvollständig") from error
    for field, maximum in {"tax_id": 60, "payment_terms": 500, "iban": 34}.items():
        value = profile.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(character) < 32 for character in value):
            raise BillingConfigurationError("Erforderliche Rechnungsangaben fehlen")
        cleaned[field] = value.strip()
    cleaned["bic"] = profile.get("bic", "")
    if not isinstance(cleaned["bic"], str) or len(cleaned["bic"]) > 11:
        raise BillingConfigurationError("BIC-Angabe ist ungültig")
    try:
        rate = Decimal(str(profile["tax_rate"]))
    except (KeyError, InvalidOperation):
        raise BillingConfigurationError("Umsatzsteuersatz fehlt oder ist ungültig") from None
    if not rate.is_finite() or not 0 <= rate <= 100 or rate.as_tuple().exponent < -2:
        raise BillingConfigurationError("Umsatzsteuersatz ist ungültig")
    cleaned["tax_rate"] = str(rate)
    cleaned["tax_exemption"] = profile.get("tax_exemption", "")
    if not isinstance(cleaned["tax_exemption"], str) or len(cleaned["tax_exemption"]) > 500 or rate == 0 and not cleaned["tax_exemption"].strip():
        raise BillingConfigurationError("Steuerbefreiung muss ausdrücklich angegeben werden")
    due_days = profile.get("due_days")
    if type(due_days) is not int or not 1 <= due_days <= 90:
        raise BillingConfigurationError("Zahlungsfrist muss ausdrücklich angegeben werden")
    cleaned["due_days"] = due_days
    return cleaned
