from types import SimpleNamespace

from app.database import database
from app.interactive_inventory import interactive_customer_view, interactive_view_evidence
from app.mail_prepare import prepare_delivery
from app.mail_state import assign_sent
from app.models import PortalAcceptance
from app.test_cases.customer_orders import buyer_profile
from integration.order_fixtures import FormInputs, order_configuration
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class InteractiveManualObservationCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)
        order_configuration()
        customer = self.preview.customer
        self.case = SimpleNamespace(customer_id=customer.id, slug=customer.slug, run_id="own-observation-run", stage="INITIAL_MAIL")
        delivery = prepare_delivery(
            {"template": "PREVIEW", "customer_id": customer.id}, "preview:" + customer.id, customer, SimpleNamespace(email="own@example.invalid")
        )
        delivery.context = {**delivery.context, "interactive_test": {"run_id": self.case.run_id, "external_delivery": "SIMULATED"}}
        assign_sent(delivery, "own-simulated-preview")
        database.session.commit()
        self.report = {"initial": {"build_id": self.preview.build.id, "publication": self.preview.publication}}

    def accept(self):
        response = self.client.post(
            "/portal/accept", data={"confirmation_token": self.preview.token, "confirmed": "true", "csrf_token": self.preview.csrf}
        )
        self.assertEqual(response.status_code, 200, response.json)

    def order(self):
        route = "/customer/" + self.preview.customer.access_code
        token = FormInputs(self.client.get(route).get_data(as_text=True)).values["confirmation_token"]
        response = self.client.post(route + "/orders", data={**buyer_profile(), "confirmation_token": token, "confirmed": "yes"})
        self.assertEqual(response.status_code, 303)

    def test_actual_customer_acceptance_before_mail_observation_does_not_fail_valid_closed_preview(self):
        self.accept()
        evidence = interactive_view_evidence(self.case, "INITIAL_ACCEPT", self.report)
        self.assertEqual(evidence["customer"]["category"], "MAIL_SENT")
        self.assertFalse(evidence["website"]["preview_available"])
        self.assertTrue(evidence["accepted_before_observation"])

    def test_actual_order_before_worker_observation_preserves_actual_invoice_requested_category(self):
        self.accept()
        self.order()
        for stage in ["INITIAL_ACCEPT", "ORDER"]:
            self.assertEqual(interactive_customer_view(self.case, stage)["category"], "INVOICE_REQUESTED")
        evidence = interactive_view_evidence(self.case, "INITIAL_ACCEPT", self.report)
        self.assertEqual(evidence["customer"]["category"], "INVOICE_REQUESTED")
        self.assertTrue(evidence["accepted_before_observation"])

    def test_tampered_acceptance_cannot_justify_unavailable_preview(self):
        self.accept()
        database.session.query(PortalAcceptance).one().content_sha256 = "0" * 64
        database.session.commit()
        with self.assertRaises(ValueError):
            interactive_view_evidence(self.case, "INITIAL_ACCEPT", self.report)
