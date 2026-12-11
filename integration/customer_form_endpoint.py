import smtplib
from unittest.mock import patch
from urllib.parse import urlsplit

from app.customer_form_materials import build_customer_form
from app.customer_form_submission import customer_form_contract
from app.database import database
from app.models import Target, WebsiteBuild
from app.website_project_agents import phase_rule_documents
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class CustomerFormEndpointCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.recipient = "studio@example.invalid"
        action = urlsplit(customer_form_contract(self.recipient)["action"])
        self.path = action.path + "?" + action.query
        self.headers = {"Origin": "https://studio.example.invalid"}
        self.payload = {
            "recipient": self.recipient,
            "fields": [{"label": "Name", "value": "Mia"}, {"label": "Telefon", "value": "0123 456"}, {"label": "Wunschtermin", "value": "Freitag"}],
        }
        self.application.config.update(WEBSITE_FORM_SMTP_PASSWORD="test-local-only", WEBSITE_FORM_SMTP_PASSWORD_FILE=None)
        patcher = patch("app.customer_form_smtp.smtplib.SMTP", autospec=True)
        self.connect = patcher.start()
        self.addCleanup(patcher.stop)

    def submit(self, **changes):
        return self.client.post(self.path, json={**self.payload, **changes}, headers=self.headers)

    def test_form_forwards_ordered_fields_and_optional_reply_to(self):
        response = self.client.options(self.path, headers={**self.headers, "Access-Control-Request-Method": "POST"})
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], "*")
        self.assertIn("Content-Type", response.headers["Access-Control-Allow-Headers"])
        self.connect.assert_not_called()
        for changes in ({}, {"reply_to": "visitor@example.invalid"}, {"reply_to": ""}):
            with self.subTest(changes=changes):
                result = self.submit(**changes)
                self.assertEqual(result.status_code, 204, result.data)
                self.assertEqual(result.headers["Access-Control-Allow-Origin"], "*")
                client = self.connect.return_value
                client.starttls.assert_called()
                client.login.assert_called_with("formulare@bievjucs-websites.de", "test-local-only")
                message = client.send_message.call_args.args[0]
                self.assertEqual(message["Reply-To"], changes.get("reply_to") or None)
                self.assertEqual(message["From"], "formulare@bievjucs-websites.de")
                self.assertEqual(message["To"], self.recipient)
                self.assertEqual(message.get_content().strip(), "Name: Mia\n\nTelefon: 0123 456\n\nWunschtermin: Freitag")
                self.assertEqual(client.send_message.call_args.kwargs["to_addrs"], [self.recipient])

    def test_invalid_key_recipient_headers_or_fields_never_reach_smtp(self):
        self.assertEqual(self.submit(recipient="other@example.invalid").status_code, 403)
        self.assertEqual(self.client.post("/api/website/contact", json=self.payload).status_code, 403)
        for changes in (
            {"reply_to": "x@example.invalid\r\nBcc: other@example.invalid"},
            {"fields": []},
            {"fields": [{"label": "Name", "value": ""}]},
            {"fields": [{"label": "Name", "value": True}]},
            {"bcc": "other@example.invalid"},
        ):
            self.assertEqual(self.submit(**changes).status_code, 400)
        self.assertEqual(self.submit(fields=[{"label": "Test", "value": "x" * 65536}]).status_code, 413)
        self.assertEqual(self.client.post(self.path, data="invalid", headers=self.headers).status_code, 415)
        self.connect.assert_not_called()

    def test_missing_configuration_and_provider_failure_do_not_confirm_submission(self):
        self.application.config["WEBSITE_FORM_SMTP_PASSWORD"] = None
        self.assertEqual(self.submit().status_code, 503)
        self.connect.assert_not_called()
        self.application.config["WEBSITE_FORM_SMTP_PASSWORD"] = "test-local-only"
        self.connect.return_value.send_message.side_effect = smtplib.SMTPDataError(451, b"temporarily unavailable")
        self.assertEqual(self.submit().status_code, 502)
        self.connect.return_value.close.assert_called_once()

    def test_repeated_submissions_are_limited_per_visitor_and_recipient(self):
        for _ in range(5):
            self.assertEqual(self.submit().status_code, 204)
        self.assertEqual(self.submit().status_code, 429)
        self.assertEqual(self.connect.call_count, 5)

    def test_build_hands_its_recipient_to_the_shared_phase_contract(self):
        first = approved_customer(980)
        second = approved_customer(981)
        database.session.get(Target, second.target_id).email = "broken"
        database.session.commit()
        first_build = database.session.query(WebsiteBuild.id).filter_by(customer_id=first.id).scalar()
        second_build = database.session.query(WebsiteBuild.id).filter_by(customer_id=second.id).scalar()
        contract = build_customer_form(first_build)
        self.assertEqual(contract["recipient"], "own@example.invalid")
        self.assertEqual(contract, customer_form_contract(contract["recipient"]))
        self.assertIsNone(build_customer_form(second_build))
        for phase in ("mapping", "umsetzung"):
            self.assertIn("regeln/gemeinsame/kontaktformulare.md", {rule["path"] for rule in phase_rule_documents(phase)})
