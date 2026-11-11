from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from threading import Barrier

from app.database import database
from app.models import AuditLog, CustomerOrder, Job, PortalAcceptance, Target
from integration.order_fixtures import FormInputs, order_fixture, submit_order
from integration.support import IntegrationCase


class ActualCustomerOrderCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = order_fixture(self)

    def test_actual_order_and_repeated_form_preserve_one_original_contract(self):
        selected = self.selected
        self.assertEqual(submit_order(self, selected).status_code, 303)
        order = database.session.query(CustomerOrder).one()
        original = (deepcopy(order.billing), order.terms_version, order.terms_text, deepcopy(order.offer_settings), order.confirmed_at)
        self.assertEqual((order.setup_amount, order.annual_amount, order.invoice_amount), (Decimal("119.00"), Decimal("59.50"), Decimal("178.50")))
        self.assertEqual(order.offer_settings["net_amount"], "150.00")
        self.assertEqual(order.offer_settings["tax_amount"], "28.50")
        self.assertIn("Own agreed website scope", order.terms_text)
        self.assertEqual(submit_order(self, selected, company_name="Own later changed buyer").status_code, 303)
        database.session.refresh(order)
        self.assertEqual((order.billing, order.terms_version, order.terms_text, order.offer_settings, order.confirmed_at), original)
        self.assertEqual(database.session.query(CustomerOrder).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="INVOICE").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_ORDER_CONFIRMED").count(), 1)
        self.assertEqual(selected.preview.customer.order_confirmed_at, order.confirmed_at)

    def test_actual_order_requires_previously_accepted_unchanged_preview(self):
        database.session.delete(database.session.query(PortalAcceptance).one())
        database.session.commit()
        self.assertEqual(submit_order(self, self.selected).status_code, 409)
        self.assertEqual(database.session.query(CustomerOrder).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="INVOICE").count(), 0)

    def test_invalid_confirmation_and_buyer_details_cannot_create_partial_order(self):
        for changes, expected in [
            ({"confirmed": ""}, 400),
            ({"confirmed": "true"}, 400),
            ({"confirmation_token": "bad"}, 403),
            ({"company_name": ""}, 400),
            ({"company_name": "own\x00buyer"}, 400),
            ({"company_name": "own\x7fbuyer"}, 400),
            ({"email": "bad-email"}, 400),
            ({"country_code": "de"}, 400),
        ]:
            with self.subTest(changes=changes):
                response = submit_order(self, self.selected, **changes)
                self.assertEqual(response.status_code, expected)
                self.assertEqual(database.session.query(CustomerOrder).count(), 0)
                self.assertEqual(database.session.query(Job).filter_by(kind="INVOICE").count(), 0)
        self.assertIsNone(self.selected.preview.customer.order_confirmed_at)

    def test_confirmation_from_other_browser_session_cannot_order(self):
        foreign = self.application.test_client()
        response = foreign.post(self.selected.route + "/orders", data=self.selected.body)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(database.session.query(CustomerOrder).count(), 0)

    def test_changed_offer_requires_new_signed_confirmation_from_actual_page(self):
        selected = self.selected
        value = {key: getattr(selected.offer, key) for key in ["service_scope", "duration", "payment_terms", "cancellation"]}
        response = selected.preview.admin_client.put(
            "/api/offer-settings",
            json={**value, "version": 1, "setup_amount": "200.00", "annual_amount": "50.00"},
            headers={"X-CSRF-Token": selected.preview.admin_csrf},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(submit_order(self, selected).status_code, 409)
        self.assertEqual(database.session.query(CustomerOrder).count(), 0)
        page = self.client.get(selected.route)
        token = FormInputs(page.get_data(as_text=True)).values["confirmation_token"]
        self.assertEqual(submit_order(self, selected, confirmation_token=token).status_code, 303)
        self.assertEqual(database.session.query(CustomerOrder).one().invoice_amount, Decimal("297.50"))

    def test_revoked_consent_prevents_order_without_partial_state(self):
        target = database.session.get(Target, self.selected.preview.customer.target_id)
        target.email_approved = False
        database.session.commit()
        self.assertEqual(submit_order(self, self.selected).status_code, 404)
        self.assertEqual(database.session.query(CustomerOrder).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="INVOICE").count(), 0)

    def test_two_actual_parallel_confirmations_create_one_order_and_invoice_job(self):
        selected = self.selected
        clients = [self.application.test_client(), self.application.test_client()]
        forms = []
        for client in clients:
            page = client.get(selected.route)
            token = FormInputs(page.get_data(as_text=True)).values["confirmation_token"]
            forms.append({**selected.body, "confirmation_token": token})
        database.session.rollback()
        barrier = Barrier(2)

        def submit(index):
            barrier.wait(timeout=10)
            return clients[index].post(selected.route + "/orders", data=forms[index]).status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(submit, range(2)))
        self.assertEqual(statuses, [303, 303])
        self.assertEqual(database.session.query(CustomerOrder).count(), 1)
        self.assertEqual(database.session.query(Job).filter_by(kind="INVOICE").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_ORDER_CONFIRMED").count(), 1)
