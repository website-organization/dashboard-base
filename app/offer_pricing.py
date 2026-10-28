from decimal import ROUND_HALF_UP, Decimal


def offer_pricing(settings, profile):
    if not profile.get("tax_rate") or not isinstance(profile.get("tax_included"), bool):
        return None
    rate = Decimal(profile["tax_rate"])
    if rate == 0 and not profile.get("tax_exemption"):
        return None
    included = profile["tax_included"]
    factor = 1 + rate / 100
    cent = Decimal("0.01")
    setup = settings.setup_amount if included else (settings.setup_amount * factor).quantize(cent, rounding=ROUND_HALF_UP)
    annual = settings.annual_amount if included else (settings.annual_amount * factor).quantize(cent, rounding=ROUND_HALF_UP)
    gross = setup + annual
    net = (gross / factor).quantize(cent, rounding=ROUND_HALF_UP) if included else settings.setup_amount + settings.annual_amount
    return {
        "setup_amount": f"{setup:.2f}",
        "annual_amount": f"{annual:.2f}",
        "invoice_amount": f"{gross:.2f}",
        "entered_setup_amount": f"{settings.setup_amount:.2f}",
        "entered_annual_amount": f"{settings.annual_amount:.2f}",
        "net_amount": f"{net:.2f}",
        "tax_amount": f"{gross - net:.2f}",
        "tax_rate": f"{rate:.2f}",
        "tax_included": included,
        "tax_exemption": profile.get("tax_exemption", ""),
    }
