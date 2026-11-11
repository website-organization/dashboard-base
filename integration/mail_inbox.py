import hashlib

from app.database import database
from app.mail_errors import MailProviderError
from app.mail_receive import receive_mail
from app.models import AuditLog, Job, MailReceipt, UpdateRequest
from integration.mail_inbox_fixtures import ControlledInboxCase


class ActualMailInboxCases(ControlledInboxCase):
    def test_legitimate_customer_email_is_recorded_but_never_creates_portal_update(self):
        self.provider.request.return_value = self.incoming()
        payload = {"account": self.account, "message_id": "own-message-1"}
        receive_mail(payload)
        receipt = database.session.query(MailReceipt).one()
        self.assertEqual((receipt.status, receipt.reason), ("IGNORED", "UPDATES_MOVED_TO_PORTAL"))
        self.assertEqual(receipt.content_sha256, hashlib.sha256(self.raw).hexdigest())
        self.assertIsNone(receipt.content)
        self.assertIsNone(receipt.update_request_id)
        receive_mail(payload)
        self.assertEqual(self.provider.request.call_count, 1)
        self.assertEqual(database.session.query(MailReceipt).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_RECEIVED").count(), 1)
        self.assertEqual(database.session.query(UpdateRequest).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="UPDATE").count(), 0)

    def test_old_excluded_and_missing_messages_are_distinct_without_update_jobs(self):
        for index, changes, expected in [
            (1, {"internalDate": "1767225599000"}, "BEFORE_ACTIVATION"),
            (2, {"labelIds": ["SENT"]}, "OUTGOING_OR_EXCLUDED"),
            (3, {"labelIds": ["DRAFT"]}, "OUTGOING_OR_EXCLUDED"),
            (4, {"labelIds": ["SPAM"]}, "OUTGOING_OR_EXCLUDED"),
            (5, {"labelIds": ["TRASH"]}, "OUTGOING_OR_EXCLUDED"),
        ]:
            identifier = "own-message-" + str(index)
            self.provider.request.return_value = self.incoming(identifier, **changes)
            with self.subTest(reason=expected):
                receive_mail({"account": self.account, "message_id": identifier})
                self.assertEqual(database.session.query(MailReceipt).filter_by(provider_id=identifier).one().reason, expected)
        self.provider.request.side_effect = MailProviderError(404)
        receive_mail({"account": self.account, "message_id": "own-gone-message"})
        receipt = database.session.query(MailReceipt).filter_by(provider_id="own-gone-message").one()
        self.assertEqual((receipt.status, receipt.reason), ("GONE", "PROVIDER_MESSAGE_NOT_FOUND"))
        self.assertEqual(database.session.query(UpdateRequest).count(), 0)

    def test_provider_failures_and_malformed_metadata_do_not_persist_success(self):
        payload = {"account": self.account, "message_id": "own-message-1"}
        self.provider.request.side_effect = MailProviderError(503)
        with self.assertRaises(MailProviderError):
            receive_mail(payload)
        self.provider.request.side_effect = None
        for changes in [{"id": "foreign"}, {"internalDate": "bad"}, {"internalDate": "9" * 17}, {"raw": "%%%"}, {"labelIds": [1]}]:
            self.provider.request.return_value = self.incoming(**changes)
            with self.subTest(changes=changes), self.assertRaises(MailProviderError):
                receive_mail(payload)
            self.assertEqual(database.session.query(MailReceipt).count(), 0)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="MAIL_RECEIVED").count(), 0)
