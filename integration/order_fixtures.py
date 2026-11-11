import subprocess
from html.parser import HTMLParser
from types import SimpleNamespace

from app.database import database
from app.models import BillingSettings, OfferSettings
from app.test_cases.billing import profile
from app.test_cases.customer_orders import buyer_profile
from integration.preview_fixtures import ready_preview


class FormInputs(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.values = {}
        self.feed(content)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "input" and values.get("name"):
            self.values[values["name"]] = values.get("value", "")


def order_configuration():
    seller = {**profile(), "iban": "OWN-TEST-ACCOUNT", "bic": "OWNTESTBIC", "tax_id": "OWN-TEST-TAX", "tax_rate": "19.00"}
    seller.pop("version")
    billing = BillingSettings(id=1, version=1, profile=seller)
    offer = OfferSettings(
        id=1,
        version=1,
        setup_amount=100,
        annual_amount=50,
        service_scope="Own agreed website scope",
        duration="Own annual term",
        payment_terms="Own agreed payment terms",
        cancellation="Own agreed cancellation terms",
    )
    database.session.add_all([billing, offer])
    database.session.commit()
    return billing, offer


def order_fixture(case):
    preview = ready_preview(case)
    response = case.client.post("/portal/accept", data={"confirmation_token": preview.token, "confirmed": "true", "csrf_token": preview.csrf})
    case.assertEqual(response.status_code, 200)
    billing, offer = order_configuration()
    route = "/customer/" + preview.customer.access_code
    page = case.client.get(route)
    case.assertEqual(page.status_code, 200)
    token = FormInputs(page.get_data(as_text=True)).values.get("confirmation_token")
    case.assertIsInstance(token, str)
    case.assertTrue(token)
    body = {**buyer_profile(), "confirmation_token": token, "confirmed": "yes"}
    return SimpleNamespace(preview=preview, billing=billing, offer=offer, route=route, body=body)


def submit_order(case, selected, **changes):
    return case.client.post(selected.route + "/orders", data={**selected.body, **changes})


def invoice_text(document):
    result = subprocess.run(
        ["pdftotext", "-", "-"],
        input=document,
        capture_output=True,
        timeout=10,
        check=True,
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"},
    )
    return result.stdout.decode()
