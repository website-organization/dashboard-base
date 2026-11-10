from app.test_cases.billing import BillingCases
from app.test_cases.websites import WebsiteCases

unit_tests = {
    "tax-exclusive": ("Umsatzsteuer auf Nettopreise aufschlagen", BillingCases, "test_tax_exclusive"),
    "tax-inclusive": ("Enthaltene Umsatzsteuer aus Bruttopreisen berechnen", BillingCases, "test_tax_inclusive"),
    "tax-exemption": ("Steuerbefreiung ohne Umsatzsteuer berechnen", BillingCases, "test_tax_exemption"),
    "tax-exemption-required": ("Nullsteuersatz ohne Befreiungsgrund ablehnen", BillingCases, "test_missing_tax_exemption"),
    "billing-characters": ("Steuerzeichen in Rechnungsstellerdaten abweisen", BillingCases, "test_billing_control_characters"),
    "tax-rate-limits": ("Grenzen und Genauigkeit des Umsatzsteuersatzes prüfen", BillingCases, "test_tax_rate_limits"),
    "customer-code": ("Format und Länge der Kundenkennung prüfen", WebsiteCases, "test_customer_code_boundary"),
    "health-freshness": ("Healthchecks nach 24 Stunden und bei Zukunftsdatum veralten", WebsiteCases, "test_health_freshness"),
    "health-version": ("Healthcheck an Website-Version und Zieladresse binden", WebsiteCases, "test_health_version_and_destination"),
    "retirement-scope": ("Vorschau-Löschung auf gültigen Slug und konkrete Version begrenzen", WebsiteCases, "test_retirement_payload_scope"),
}


def unit_catalog():
    return [{"id": identifier, "name": entry[0]} for identifier, entry in unit_tests.items()]
