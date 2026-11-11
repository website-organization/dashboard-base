import hashlib
from email import policy
from email.parser import BytesParser
from unittest.mock import patch

from app.database import database
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.models import AuditLog
from integration.system_mail_fixtures import SystemMailCase


class ActualSystemMailDeliveryCases(SystemMailCase):
    def test_actual_warning_mime_send_and_repeated_job_do_not_duplicate_delivery(self):
        self.deliver()
        delivery = self.delivery
        message = BytesParser(policy=policy.default).parsebytes(delivery.content)
        self.assertEqual((message["From"].addresses[0].addr_spec, message["To"].addresses[0].addr_spec), (self.provider.email, delivery.recipient))
        self.assertEqual(str(message["X-Website-Outbox-ID"]), delivery.message_id)
        self.assertIn("keine festen Grenzen", message.get_body(preferencelist=("plain",)).get_content())
        self.assertEqual(delivery.content_sha256, hashlib.sha256(delivery.content).hexdigest())
        self.assertEqual(delivery.status, "SENT")
        self.assertIsNotNone(delivery.sent_at)
        self.assertIsNotNone(delivery.attempted_at)
        self.deliver()
        self.assertEqual((len(self.provider.created), len(self.provider.sent_attempts)), (1, 1))
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 1)

    def test_actual_uncertain_provider_failure_never_blindly_retries_same_warning(self):
        with patch.object(self.provider, "send_draft", side_effect=MailProviderError(503)), self.assertRaises(MailProviderError):
            self.deliver()
        self.assertEqual(self.delivery.status, "UNCERTAIN")
        original = (self.delivery.message_id, self.delivery.provider_draft_id, self.delivery.content)
        with self.assertRaises(MailDeliveryUncertain):
            self.deliver()
        self.assertEqual((self.delivery.message_id, self.delivery.provider_draft_id, self.delivery.content), original)
        self.assertEqual(len(self.provider.created), 1)
        self.assertEqual(self.provider.sent_attempts, [])

    def test_actual_lost_send_acknowledgement_is_reconciled_without_second_send(self):
        send = self.provider.send_draft

        def lost_acknowledgement(identifier):
            send(identifier)
            raise MailProviderError(503)

        with patch.object(self.provider, "send_draft", side_effect=lost_acknowledgement), self.assertRaises(MailProviderError):
            self.deliver()
        self.assertEqual(self.delivery.status, "UNCERTAIN")
        self.deliver()
        self.assertEqual(self.delivery.status, "SENT")
        self.assertEqual((len(self.provider.created), len(self.provider.sent_attempts)), (1, 1))

    def test_actual_explicit_provider_rejection_can_retry_original_unchanged_draft(self):
        with patch.object(self.provider, "send_draft", side_effect=MailProviderError(429)), self.assertRaises(MailProviderError):
            self.deliver()
        self.assertEqual(self.delivery.status, "PREPARED")
        draft, content = self.delivery.provider_draft_id, self.delivery.content
        self.deliver()
        self.assertEqual(self.delivery.status, "SENT")
        self.assertEqual(self.provider.sent_attempts, [draft])
        self.assertEqual((len(self.provider.created), self.delivery.content), (1, content))

    def test_actual_missing_prepared_draft_is_uncertain_and_never_recreated_or_sent(self):
        self.prepare()
        del self.provider.draft_rows[self.delivery.provider_draft_id]
        with self.assertRaises(MailDeliveryUncertain):
            self.deliver()
        self.assertEqual(self.delivery.status, "UNCERTAIN")
        self.assertEqual((len(self.provider.created), self.provider.sent_attempts), (1, []))

    def test_actual_changed_provider_draft_or_mailbox_never_sends_stored_warning(self):
        self.prepare()
        original = self.provider.draft_rows[self.delivery.provider_draft_id]
        self.provider.draft_rows[self.delivery.provider_draft_id] = original.replace(b"Subject:", b"Subject: Changed ", 1)
        with self.assertRaises(MailContextUnavailable):
            self.deliver()
        self.provider.draft_rows[self.delivery.provider_draft_id] = original
        self.provider.email = "other-own@example.invalid"
        with self.assertRaises(MailContextUnavailable):
            self.deliver()
        self.assertEqual(self.provider.sent_attempts, [])
