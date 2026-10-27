import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import current_app
from werkzeug.exceptions import HTTPException

from app.customer_orders import billing_details, billing_fields


class BillingConfigurationError(RuntimeError):
    pass


def billing_profile():
    profile = current_app.config.get("BILLING_PROFILE")
    if profile is None:
        location = current_app.config.get("BILLING_PROFILE_FILE")
        if not location:
            raise BillingConfigurationError("Rechnungssteller nicht eingerichtet")
        path = Path(location)
        if path.stat().st_size > 65536:
            raise BillingConfigurationError("Rechnungskonfiguration ist zu groß")
        profile = json.loads(path.read_text())
    if not isinstance(profile, dict):
        raise BillingConfigurationError("Rechnungskonfiguration muss ein Objekt sein")
    try:
        cleaned = billing_details({field: profile.get(field) for field in billing_fields})
    except HTTPException as error:
        raise BillingConfigurationError("Rechnungssteller ist unvollständig") from error
    for field, maximum in {"tax_id": 60, "payment_terms": 500, "iban": 34}.items():
        value = profile.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(character) < 32 for character in value):
            raise BillingConfigurationError("Erforderliche Rechnungsangaben fehlen")
        cleaned[field] = value.strip()
    iban = cleaned["iban"].upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", iban):
        raise BillingConfigurationError("IBAN-Format ist ungültig")
    rearranged = iban[4:] + iban[:4]
    if int("".join(str(ord(character) - 55) if character.isalpha() else character for character in rearranged)) % 97 != 1:
        raise BillingConfigurationError("IBAN-Prüfsumme ist ungültig")
    cleaned["iban"] = iban
    cleaned["bic"] = profile.get("bic", "")
    if not isinstance(cleaned["bic"], str) or cleaned["bic"] and not re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?", cleaned["bic"]):
        raise BillingConfigurationError("BIC-Format ist ungültig")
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
