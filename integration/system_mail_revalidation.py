from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.build_progress import JobLeaseLost
from app.database import database
from app.job_deferred import JobDeferred
from app.mail_errors import MailContextUnavailable
from app.models import HostingAlert, Job
from app.system_mail import deliver_system_mail
from integration.system_mail_fixtures import SystemMailCase


class ActualSystemMailRevalidationCases(SystemMailCase):
    def test_actual_superseded_episode_cancels_before_opening_mailbox(self):
        alert = database.session.get(HostingAlert, 1)
        alert.episode += 1
        database.session.commit()
        self.deliver()
        self.assertEqual(self.delivery.status, "CANCELLED")
        self.factory.assert_not_called()
        self.assertIsNone(self.delivery.content)
        self.deliver()
        self.factory.assert_not_called()

    def test_actual_inactive_episode_cancels_without_creating_provider_draft(self):
        database.session.get(HostingAlert, 1).active = False
        database.session.commit()
        self.deliver()
        self.assertEqual(self.delivery.status, "CANCELLED")
        self.factory.assert_not_called()
        self.assertIsNone(self.delivery.content)

    def test_actual_unreliable_measurement_defers_warning_without_preparing_mail(self):
        self.server.last_error = "MEASUREMENT_UNAVAILABLE"
        database.session.commit()
        with self.assertRaises(JobDeferred) as failure:
            self.deliver()
        self.assertEqual((failure.exception.reason, failure.exception.delay), ("HOSTING_MEASUREMENT_PENDING", 30))
        self.assertEqual(self.delivery.status, "QUEUED")
        self.factory.assert_not_called()
        self.assertIsNone(self.delivery.content)

    def test_actual_recovered_context_after_draft_read_prevents_send(self):
        read = self.provider.draft_content

        def recovered_during_read(identifier):
            content = read(identifier)
            database.session.get(HostingAlert, 1).active = False
            database.session.commit()
            return content

        with patch.object(self.provider, "draft_content", side_effect=recovered_during_read):
            self.deliver()
        self.assertEqual(self.delivery.status, "CANCELLED")
        self.assertEqual((len(self.provider.created), self.provider.sent_attempts), (1, []))

    def test_actual_expired_worker_lease_cannot_prepare_or_send_warning(self):
        database.session.get(Job, self.envelope["id"]).lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            self.deliver()
        self.factory.assert_not_called()
        self.assertEqual(self.delivery.status, "QUEUED")
        self.assertIsNone(self.delivery.content)

    def test_actual_invalid_notification_context_never_selects_or_sends_existing_mail(self):
        for payload in [None, [], {}, {"notification_id": True}, {"notification_id": "1"}, {"notification_id": -1}, {**self.payload, "extra": 1}]:
            with self.subTest(payload=payload), self.assertRaises(MailContextUnavailable):
                deliver_system_mail(payload)
        self.factory.assert_not_called()
        self.assertEqual(self.delivery.status, "QUEUED")
