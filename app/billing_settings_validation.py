import re
from decimal import Decimal, InvalidOperation
from email.errors import HeaderParseError
from email.headerregistry import Address

from flask import abort

billing_limits = {
    "company_name": 200,
    "street_name": 180,
    "house_number": 19,
    "postal_code": 20,
    "city": 120,
    "country_code": 2,
    "country_name": 100,
    "email": 254,
    "tax_id": 60,
    "iban": 34,
    "bic": 11,
    "tax_rate": 6,
    "tax_exemption": 500,
}


def validate_profile(body):
    if not isinstance(body, dict) or set(body) != {"version", "tax_included", *billing_limits}:
        abort(400, "Vollständige Rechnungsstellerfelder und gültige Fassung erforderlich")
    if type(body["version"]) is not int or body["version"] < 1 or type(body["tax_included"]) is not bool:
        abort(400, "Fassung und Umsatzsteuerschalter sind ungültig")
    profile = {"tax_included": body["tax_included"]}
    for field, maximum in billing_limits.items():
        value = body[field]
        if not isinstance(value, str) or len(value) > maximum or any(ord(character) < 32 or ord(character) == 127 for character in value):
            abort(400, "Rechnungsstellerangaben enthalten ungültige Zeichen oder sind zu lang")
        try:
            value.encode("utf-8")
        except UnicodeError:
            abort(400, "Rechnungsstellerangaben enthalten ungültige Zeichen")
        profile[field] = value.strip()
    required_operator = ("company_name", "street_name", "house_number", "postal_code", "city", "country_code", "country_name", "email")
    if any(not profile[field] for field in required_operator):
        abort(400, "Name, vollständige Anschrift, Land und Kontakt-E-Mail sind erforderlich")
    if profile["country_code"] and not re.fullmatch(r"[A-Z]{2}", profile["country_code"]):
        abort(400, "Ländercode muss aus zwei Großbuchstaben bestehen")
    if profile["email"]:
        try:
            address = Address(addr_spec=profile["email"])
            if not address.username or not address.domain or address.addr_spec != profile["email"]:
                raise ValueError()
        except (ValueError, HeaderParseError):
            abort(400, "E-Mail-Adresse ist ungültig")
    if profile["tax_rate"]:
        try:
            rate = Decimal(profile["tax_rate"])
        except InvalidOperation:
            abort(400, "Umsatzsteuersatz ist ungültig")
        if not rate.is_finite() or not 0 <= rate <= 100 or rate.as_tuple().exponent < -2:
            abort(400, "Umsatzsteuersatz muss zwischen 0 und 100 liegen und höchstens zwei Nachkommastellen haben")
        profile["tax_rate"] = f"{rate:.2f}"
    return profile


def missing_fields(profile):
    required = set(billing_limits) - {"bic", "tax_exemption"}
    missing = sorted(field for field in required if not profile.get(field))
    if profile.get("tax_rate") and Decimal(profile["tax_rate"]) == 0 and not profile.get("tax_exemption"):
        missing.append("tax_exemption")
    return missing
