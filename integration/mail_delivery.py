from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import g

from app.build_progress import JobLeaseLost
from app.database import database
from app.mail_delivery import deliver_mail, mail_lock
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_prepare import prepare_draft
from app.models import AuditLog, MailDelivery, Target
from app.queue import claim
from integration.mail_fixtures import prepared_mail
from integration.support import IntegrationCase


class ActualMailDeliveryCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = prepared_mail(self)

    def test_success_and_repeated_delivery_preserve_one_message_draft_and_audit(self):
        selected = self.selected
        deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "SENT")
        before = (selected.delivery.id, selected.delivery.message_id, selected.delivery.content, selected.delivery.sent_at)
        deliver_mail(selected.payload)
        self.assertEqual((selected.delivery.id, selected.delivery.message_id, selected.delivery.content, selected.delivery.sent_at), before)
        self.assertEqual((len(selected.provider.created), len(selected.provider.sent_attempts), len(selected.provider.sent_rows)), (1, 1, 1))
        self.assertEqual(database.session.query(MailDelivery).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 1)

    def test_revoked_consent_and_changed_stored_bytes_prevent_any_send(self):
        selected = self.selected
        target = database.session.get(Target, selected.customer.target_id)
        target.email_approved = False
        database.session.commit()
        with self.assertRaises(MailContextUnavailable):
            deliver_mail(selected.payload)
        self.assertEqual(selected.provider.created, [])
        target.email_approved = True
        selected.delivery.content += b"Own untrusted modification"
        database.session.commit()
        with self.assertRaises(MailContextUnavailable):
            deliver_mail(selected.payload)
        self.assertEqual(selected.provider.sent_attempts, [])
        self.assertEqual(selected.provider.created, [])

    def test_changed_terms_replace_only_unchanged_own_draft_and_refresh_context(self):
        selected = self.selected
        prepare_draft(selected.provider, selected.delivery)
        old_draft, old_marker = selected.delivery.provider_draft_id, selected.delivery.message_id
        selected.offer.duration, selected.offer.version = "Own changed annual term", 2
        database.session.commit()
        deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "SENT")
        self.assertEqual(selected.delivery.context["terms_version"], "offer-2-1")
        self.assertNotEqual(selected.delivery.message_id, old_marker)
        self.assertEqual(selected.provider.deleted, [old_draft])
        self.assertEqual(len(selected.provider.created), 2)
        self.assertNotIn(old_draft, selected.provider.sent_attempts)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_REPREPARED").count(), 1)

    def test_lost_send_response_is_reconciled_without_a_second_send(self):
        selected = self.selected
        send = selected.provider.send_draft

        def lost_response(identifier):
            send(identifier)
            raise MailProviderError(503)

        with patch.object(selected.provider, "send_draft", side_effect=lost_response), self.assertRaises(MailProviderError):
            deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertIsNotNone(selected.delivery.attempted_at)
        deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "SENT")
        self.assertEqual(len(selected.provider.sent_attempts), 1)
        self.assertEqual(len(selected.provider.sent_rows), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 1)

    def test_unknown_send_outcome_never_blindly_resends_existing_draft(self):
        selected = self.selected
        with patch.object(selected.provider, "send_draft", side_effect=MailProviderError(503)) as send:
            with self.assertRaises(MailProviderError):
                deliver_mail(selected.payload)
            with self.assertRaises(MailDeliveryUncertain):
                deliver_mail(selected.payload)
            self.assertEqual(send.call_count, 1)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertEqual(len(selected.provider.draft_rows), 1)

    def test_known_http_rejections_preserve_prepared_draft_for_safe_retry(self):
        selected = self.selected
        for status in [400, 401, 403, 429]:
            with self.subTest(status=status), patch.object(selected.provider, "send_draft", side_effect=MailProviderError(status)):
                with self.assertRaises(MailProviderError):
                    deliver_mail(selected.payload)
                self.assertEqual(selected.delivery.status, "PREPARED")
                self.assertEqual(len(selected.provider.created), 1)
        deliver_mail(selected.payload)
        self.assertEqual((selected.delivery.status, len(selected.provider.sent_attempts)), ("SENT", 1))

    def test_actual_mail_lock_and_expired_worker_lease_prevent_dispatch(self):
        selected = self.selected
        with mail_lock(selected.key), self.assertRaises(MailContextUnavailable):
            deliver_mail(selected.payload)
        envelope = claim()
        self.assertEqual((envelope["kind"], envelope["id"]), ("MAIL", selected.job.id))
        selected.job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        g.job_envelope = envelope
        try:
            with self.assertRaises(JobLeaseLost):
                deliver_mail(selected.payload)
        finally:
            g.pop("job_envelope", None)
        self.assertEqual(selected.provider.created, [])
        self.assertEqual(selected.delivery.status, "PREPARED")
