from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from app.database import database
from app.mail_errors import MailContextUnavailable, MailProviderError
from app.models import WebsiteFormMessage
from app.website_form_delivery import deliver_form_message
from integration.mail_provider import ControlledGmailProvider
from integration.website_form_fixtures import WebsiteFormCase


class WebsiteFormDeliveryCases(WebsiteFormCase):
    def test_uncertain_accepted_send_is_reconciled_without_duplicate_and_visitor_cannot_change_recipient(self):
        self.challenge()
        self.assertEqual(self.submit().status_code, 303)
        message = database.session.query(WebsiteFormMessage).one()
        provider = ControlledGmailProvider()
        original_send = provider.send_draft

        def accepted_timeout(identifier):
            original_send(identifier)
            raise MailProviderError(503)

        with patch("app.website_form_delivery.GmailClient", return_value=provider):
            with patch.object(provider, "send_draft", side_effect=accepted_timeout), self.assertRaises(MailProviderError):
                deliver_form_message({"message_id": message.id})
            self.assertEqual(message.status, "UNCERTAIN")
            deliver_form_message({"message_id": message.id})
            deliver_form_message({"message_id": message.id})
        self.assertEqual(message.status, "SENT")
        self.assertEqual(len(provider.sent_attempts), 1)
        content = BytesParser(policy=policy.default).parsebytes(message.content)
        self.assertEqual(str(content["To"]), self.backend.preview_recipient)
        self.assertIsNone(content["Bcc"])
        self.assertIn("Own message äöü <safe>", content.get_body(preferencelist=("plain",)).get_content())

    def test_changed_preview_recipient_blocks_delivery_before_creating_any_draft(self):
        self.challenge()
        self.assertEqual(self.submit().status_code, 303)
        message = database.session.query(WebsiteFormMessage).one()
        self.backend.preview_recipient = "changed@example.invalid"
        database.session.commit()
        provider = ControlledGmailProvider()
        with patch("app.website_form_delivery.GmailClient", return_value=provider), self.assertRaises(MailContextUnavailable):
            deliver_form_message({"message_id": message.id})
        self.assertEqual(provider.created, [])
