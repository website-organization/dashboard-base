from unittest.mock import patch

from app.database import database
from app.mail_delivery import deliver_mail
from app.mail_errors import MailContextUnavailable, MailDeliveryUncertain, MailProviderError
from app.mail_prepare import prepare_draft
from app.models import AuditLog
from integration.mail_fixtures import prepared_mail
from integration.support import IntegrationCase


class ActualMailDraftCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = prepared_mail(self)

    def test_lost_create_response_reuses_actual_matching_draft_without_duplicate(self):
        selected = self.selected
        create = selected.provider.create_draft

        def lost_response(content):
            create(content)
            raise MailProviderError(503)

        with patch.object(selected.provider, "create_draft", side_effect=lost_response), self.assertRaises(MailProviderError):
            deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertIsNone(selected.delivery.provider_draft_id)
        self.assertIsNone(selected.delivery.attempted_at)
        deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "SENT")
        self.assertEqual((len(selected.provider.created), len(selected.provider.sent_attempts)), (1, 1))

    def test_uncertain_creation_without_proof_never_creates_another_draft(self):
        selected = self.selected
        with patch.object(selected.provider, "create_draft", side_effect=MailProviderError(503)) as create:
            with self.assertRaises(MailProviderError):
                deliver_mail(selected.payload)
            with self.assertRaises(MailDeliveryUncertain):
                deliver_mail(selected.payload)
            self.assertEqual(create.call_count, 1)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertEqual(selected.provider.sent_attempts, [])

    def test_changed_existing_draft_cannot_be_sent_deleted_or_replaced(self):
        selected = self.selected
        prepare_draft(selected.provider, selected.delivery)
        draft = selected.delivery.provider_draft_id
        selected.provider.draft_rows[draft] = selected.delivery.content.replace(b"To: own@example.invalid", b"To: other@example.invalid")
        self.assertNotEqual(selected.provider.draft_rows[draft], selected.delivery.content)
        with self.assertRaises(MailContextUnavailable):
            deliver_mail(selected.payload)
        self.assertEqual(selected.provider.sent_attempts, [])
        self.assertEqual(selected.provider.deleted, [])
        self.assertEqual(selected.provider.created, [draft])

    def test_missing_saved_draft_becomes_uncertain_and_does_not_trigger_new_draft(self):
        selected = self.selected
        prepare_draft(selected.provider, selected.delivery)
        selected.provider.draft_rows.clear()
        with self.assertRaises(MailDeliveryUncertain):
            deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        with self.assertRaises(MailDeliveryUncertain):
            deliver_mail(selected.payload)
        self.assertEqual(len(selected.provider.created), 1)
        self.assertEqual(selected.provider.sent_attempts, [])

    def test_duplicate_drafts_or_forged_sent_receipt_remain_uncertain(self):
        selected = self.selected
        first = selected.provider.create_draft(selected.delivery.content)
        second = selected.provider.create_draft(selected.delivery.content)
        with self.assertRaises(MailDeliveryUncertain):
            deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        del selected.provider.draft_rows[second]
        selected.provider.sent_rows["own-forged-sent"] = selected.delivery.content.replace(b"To: own@example.invalid", b"To: other@example.invalid")
        with self.assertRaises(MailDeliveryUncertain):
            deliver_mail(selected.payload)
        self.assertEqual(selected.delivery.status, "UNCERTAIN")
        self.assertIsNone(selected.delivery.sent_at)
        self.assertIn(first, selected.provider.draft_rows)
        self.assertEqual(selected.provider.sent_attempts, [])
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_SENT").count(), 0)
