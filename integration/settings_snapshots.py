from copy import deepcopy

from app.database import database
from app.models import AuditLog, CustomerOrder
from app.offer_terms import settings_values
from integration.order_fixtures import FormInputs, order_fixture, submit_order
from integration.support import IntegrationCase


class ActualSettingsSnapshotCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = order_fixture(self)
        self.headers = {"X-CSRF-Token": self.selected.preview.admin_csrf}

    def test_billing_noop_change_and_stale_update_preserve_version_and_history(self):
        client = self.selected.preview.admin_client
        body = {**self.selected.billing.profile, "version": 1}
        self.assertEqual(client.put("/api/billing-settings", json=body, headers=self.headers).json["version"], 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="BILLING_SETTINGS_UPDATED").count(), 0)
        response = client.put("/api/billing-settings", json={**body, "tax_rate": "7.00"}, headers=self.headers)
        self.assertEqual((response.status_code, response.json["version"]), (200, 2))
        self.assertEqual(client.put("/api/billing-settings", json=body, headers=self.headers).status_code, 409)
        self.assertEqual(client.get("/api/billing-settings").json["tax_rate"], "7.00")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="BILLING_SETTINGS_UPDATED").count(), 1)
        self.assertEqual(submit_order(self, self.selected).status_code, 409)
        self.assertEqual(database.session.query(CustomerOrder).count(), 0)
        page = self.client.get(self.selected.route)
        token = FormInputs(page.get_data(as_text=True)).values["confirmation_token"]
        self.assertEqual(submit_order(self, self.selected, confirmation_token=token).status_code, 303)
        order = database.session.query(CustomerOrder).one()
        self.assertEqual((str(order.invoice_amount), order.offer_settings["tax_rate"], order.terms_version), ("160.50", "7.00", "offer-1-2"))

    def test_offer_noop_change_and_stale_update_create_only_actual_change_audit(self):
        client = self.selected.preview.admin_client
        body = {**settings_values(self.selected.offer), "version": 1}
        self.assertEqual(client.put("/api/offer-settings", json=body, headers=self.headers).json["version"], 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="OFFER_SETTINGS_UPDATED").count(), 0)
        response = client.put("/api/offer-settings", json={**body, "duration": "Own changed annual term"}, headers=self.headers)
        self.assertEqual((response.status_code, response.json["version"]), (200, 2))
        self.assertEqual(client.put("/api/offer-settings", json=body, headers=self.headers).status_code, 409)
        self.assertEqual(client.get("/api/offer-settings").json["duration"], "Own changed annual term")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="OFFER_SETTINGS_UPDATED").count(), 1)

    def test_invalid_offer_fields_cannot_mutate_settings_or_audit(self):
        body = {**settings_values(self.selected.offer), "version": 1}
        before = deepcopy(body)
        for changes in [
            {"version": True},
            {"setup_amount": "-0.01"},
            {"setup_amount": "100.001"},
            {"setup_amount": "10000000"},
            {"setup_amount": 100},
            {"setup_amount": "0", "annual_amount": "0"},
            {"service_scope": ""},
            {"service_scope": "own\x00terms"},
            {"service_scope": "own\x7fterms"},
            {"duration": "x" * 4001},
        ]:
            with self.subTest(changes=changes):
                response = self.selected.preview.admin_client.put("/api/offer-settings", json={**body, **changes}, headers=self.headers)
                self.assertEqual(response.status_code, 400)
                self.assertEqual({**settings_values(self.selected.offer), "version": self.selected.offer.version}, before)
                self.assertEqual(database.session.query(AuditLog).filter_by(action="OFFER_SETTINGS_UPDATED").count(), 0)
